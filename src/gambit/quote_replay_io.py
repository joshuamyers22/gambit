"""Strict bounded JSONL storage for offline quote/trade replay."""

from __future__ import annotations

import hashlib
import json
import os
import stat
from dataclasses import asdict, fields
from pathlib import Path
from typing import Any, Iterable, Mapping

from gambit.quote_replay import (
    FORMAT,
    VERSION,
    QuoteTradeCorpus,
    QuoteTradeInstrument,
    QuoteTradeLatency,
    QuoteTradeLimits,
    QuoteTradeManifest,
    QuoteTradeRecord,
    QuoteTradeReplayError,
    QuoteTradeSource,
    _json,
    _sha,
)


def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise QuoteTradeReplayError("duplicate JSON key")
        result[key] = value
    return result


def _invalid_constant(value: str) -> None:
    raise QuoteTradeReplayError(f"nonfinite JSON constant: {value}")


def _decode(raw: bytes) -> Any:
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_invalid_constant)
    except (ValueError, UnicodeError, RecursionError) as error:
        raise QuoteTradeReplayError("invalid strict UTF-8 JSON") from error


def _object(value: Any, names: set[str]) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != names:
        raise QuoteTradeReplayError("missing/unknown schema fields")
    return value


def _construct(cls: Any, value: Any) -> Any:
    try:
        return cls(**_object(value, {f.name for f in fields(cls)}))
    except (TypeError, KeyError) as error:
        raise QuoteTradeReplayError("invalid typed schema") from error


def _open_regular(path: Path, maximum: int) -> Any:
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > maximum:
                raise QuoteTradeReplayError("input must be a bounded regular file")
            return os.fdopen(fd, "rb")
        except BaseException:
            os.close(fd)
            raise
    except OSError as error:
        raise QuoteTradeReplayError("cannot open regular corpus input") from error


def load_quote_trade_corpus(root: str | Path) -> QuoteTradeCorpus:
    root = Path(root).resolve()
    with _open_regular(root / "manifest.json", 1024**2) as stream:
        raw = stream.read(1024**2 + 1)
    envelope = _object(_decode(raw), {"format", "version", "payload", "payload_sha256"})
    if envelope["format"] != FORMAT or type(envelope["version"]) is not int or envelope["version"] != VERSION:
        raise QuoteTradeReplayError("unsupported corpus format/version")
    payload = envelope["payload"]
    names = {f.name for f in fields(QuoteTradeManifest)} | {"record_schema", "clock", "merge_order", "quality_policy", "compression"}
    _object(payload, names)
    if _sha(_json(payload)) != envelope["payload_sha256"]:
        raise QuoteTradeReplayError("manifest payload checksum mismatch")
    if not isinstance(payload["sources"], list) or not isinstance(payload["instruments"], list):
        raise QuoteTradeReplayError("invalid manifest inventories")
    values = {f.name: payload[f.name] for f in fields(QuoteTradeManifest)}
    values["sources"] = tuple(_construct(QuoteTradeSource, s) for s in payload["sources"])
    values["instruments"] = tuple(_construct(QuoteTradeInstrument, i) for i in payload["instruments"])
    values["limits"] = _construct(QuoteTradeLimits, payload["limits"])
    values["latency"] = _construct(QuoteTradeLatency, payload["latency"])
    manifest = QuoteTradeManifest(**values)
    if raw != manifest.encoded:
        raise QuoteTradeReplayError("manifest must use canonical schema/encoding")
    return QuoteTradeCorpus(root, manifest)


def _signature(stream: Any) -> tuple[int, int, int, int, int]:
    s = os.fstat(stream.fileno())
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns


class _SourceReader:
    def __init__(self, root: Path, source: QuoteTradeSource, limits: QuoteTradeLimits) -> None:
        self.source, self.limits = source, limits
        self.stream = _open_regular(root / source.file, limits.max_source_bytes)
        self.count, self.last_receive = 0, -1
        self.digest = hashlib.sha256()
        self.done = False
        try:
            self.signature = _signature(self.stream)
            digest = hashlib.sha256()
            verified_bytes = 0
            while True:
                block = self.stream.read(65536)
                if not block:
                    break
                verified_bytes += len(block)
                if verified_bytes > source.bytes:
                    raise QuoteTradeReplayError("source grew during checksum verification")
                digest.update(block)
            if (self.signature[2] != source.bytes or digest.hexdigest() != source.sha256
                    or _signature(self.stream) != self.signature):
                raise QuoteTradeReplayError("source size/checksum/change detected before replay")
            self.stream.seek(0)
        except BaseException:
            self.close()
            raise

    def read_record(self) -> QuoteTradeRecord | None:
        if self.done:
            return None
        raw = self.stream.readline(self.limits.max_record_bytes + 1)
        if not raw:
            if (self.count != self.source.rows or self.digest.hexdigest() != self.source.sha256
                    or _signature(self.stream) != self.signature):
                raise QuoteTradeReplayError("source count/checksum/change detected at EOF")
            self.done = True
            return None
        if len(raw) > self.limits.max_record_bytes or not raw.endswith(b"\n") or self.count >= self.source.rows:
            raise QuoteTradeReplayError("source record size/count/framing exceeded")
        value = _object(_decode(raw), {f.name for f in fields(QuoteTradeRecord)})
        for side in ("bids", "asks"):
            if not isinstance(value[side], list) or any(not isinstance(p, list) or len(p) != 2 for p in value[side]):
                raise QuoteTradeReplayError("invalid price-level schema")
            value[side] = tuple(tuple(p) for p in value[side])
        record = _construct(QuoteTradeRecord, value)
        if (record.source_id != self.source.source_id or record.source_ordinal != self.count
                or record.receive_time_ns < self.last_receive):
            raise QuoteTradeReplayError("source identity/ordinal/receive order mismatch")
        self.count += 1
        self.last_receive = record.receive_time_ns
        self.digest.update(raw)
        return record

    def close(self) -> None:
        self.stream.close()


def open_quote_trade_sources(corpus: QuoteTradeCorpus) -> list[_SourceReader]:
    readers: list[_SourceReader] = []
    try:
        for source in corpus.manifest.sources:
            readers.append(_SourceReader(corpus.root, source, corpus.manifest.limits))
        return readers
    except BaseException:
        for reader in readers:
            reader.close()
        raise


def write_quote_trade_corpus(destination: str | Path, *, instruments: tuple[QuoteTradeInstrument, ...],
                             sources: Mapping[str, Iterable[QuoteTradeRecord]], source_order: tuple[str, ...],
                             data_origin: str, clock_provenance: str, rights_owner: str, license_id: str,
                             retention_policy: str, limits: QuoteTradeLimits | None = None,
                             latency: QuoteTradeLatency | None = None) -> QuoteTradeCorpus:
    """Publish a new corpus exclusively; continuity qualification occurs on replay.

    Manifest is published last. Never overwrites an existing directory; removes
    only files created by this call on failure. Iterables are consumed once.
    """
    limits, latency = limits or QuoteTradeLimits(), latency or QuoteTradeLatency()
    if (not isinstance(source_order, tuple) or not 1 <= len(source_order) <= limits.max_sources
            or len(set(source_order)) != len(source_order) or set(source_order) != set(sources)):
        raise QuoteTradeReplayError("source order must declare each source once")
    # Validate names before constructing paths or creating the directory.
    for priority, name in enumerate(source_order):
        QuoteTradeSource(name, priority, name + ".jsonl", 0, 0, _sha(b""))
    root = Path(destination)
    root.mkdir()
    created: list[Path] = []
    inventory = []
    total_bytes = total_rows = 0
    try:
        for priority, name in enumerate(source_order):
            path = root / (name + ".jsonl")
            with path.open("xb") as stream:
                created.append(path)
                digest = hashlib.sha256()
                size = count = 0
                last_receive = -1
                for record in sources[name]:
                    if (not isinstance(record, QuoteTradeRecord) or record.source_id != name
                            or record.source_ordinal != count or record.receive_time_ns < last_receive):
                        raise QuoteTradeReplayError("writer source identity/ordinal/receive order mismatch")
                    raw = _json(asdict(record)) + b"\n"
                    size += len(raw)
                    total_bytes += len(raw)
                    total_rows += 1
                    if (len(raw) > limits.max_record_bytes or size > limits.max_source_bytes
                            or total_bytes > limits.max_total_bytes or total_rows > limits.max_records):
                        raise QuoteTradeReplayError("writer byte/record budget exceeded")
                    stream.write(raw)
                    digest.update(raw)
                    count += 1
                    last_receive = record.receive_time_ns
                stream.flush()
                os.fsync(stream.fileno())
            inventory.append(QuoteTradeSource(name, priority, path.name, count, size, digest.hexdigest()))
        manifest = QuoteTradeManifest(tuple(inventory), instruments, data_origin, clock_provenance,
                                      rights_owner, license_id, retention_policy, limits, latency)
        temporary = root / "manifest.pending"
        with temporary.open("xb") as stream:
            created.append(temporary)
            stream.write(manifest.encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, root / "manifest.json")
        created.append(root / "manifest.json")
        temporary.unlink()
        created.remove(temporary)
        directory = os.open(root, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
        return QuoteTradeCorpus(root.resolve(), manifest)
    except BaseException:
        for path in reversed(created):
            path.unlink(missing_ok=True)
        root.rmdir()
        raise
