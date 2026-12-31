"""QP-05: bounded offline quote/trade clocks, books and native projections."""

from __future__ import annotations

import hashlib
import heapq
import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Iterator

import numpy as np

from gambit.tick_backtest import BOOK_DTYPE, QUEUE_DTYPE, TopOfBookBacktester

I64 = 2**63-1
U64 = 2**64-1
FORMAT = "gambit.quote-trade-corpus"
VERSION = 1


class QuoteTradeReplayError(ValueError):
    """Invalid, incomplete or explicitly unsupported replay input/semantics."""


def _json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _int(value: Any, low: int, high: int, name: str) -> None:
    if type(value) is not int or not low <= value <= high:
        raise QuoteTradeReplayError(f"{name} must be an integer in [{low},{high}]")


def _text(value: Any, name: str, maximum: int = 512) -> None:
    if not isinstance(value, str) or not 0 < len(value) <= maximum:
        raise QuoteTradeReplayError(f"{name} must be bounded nonempty text")


def _source_name(value: Any) -> None:
    if not isinstance(value, str) or re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,63}", value) is None:
        raise QuoteTradeReplayError("source ID must be a portable identifier")


@dataclass(frozen=True)
class QuoteTradeLimits:
    max_sources: int = 16
    max_instruments: int = 64
    max_levels: int = 32
    batch_rows: int = 1024
    max_record_bytes: int = 65536
    max_source_bytes: int = 64*1024**2
    max_total_bytes: int = 256*1024**2
    max_records: int = 1000000
    max_native_audit: int = 100000
    maximum_feed_age_ns: int = 1000000000

    def __post_init__(self) -> None:
        caps = dict(max_sources=16, max_instruments=64, max_levels=256, batch_rows=4096,
                    max_record_bytes=65536, max_source_bytes=64*1024**2, max_total_bytes=256*1024**2,
                    max_records=1000000, max_native_audit=100000, maximum_feed_age_ns=I64)
        for name, high in caps.items():
            _int(getattr(self, name), 0 if name == "maximum_feed_age_ns" else 1, high, name)


@dataclass(frozen=True)
class QuoteTradeLatency:
    """Modeled paths, separate from observed client-receive timestamps."""

    order_entry_ns: int = 0
    cancel_ns: int = 0
    response_ns: int = 0
    private_event_ns: int = 0

    def __post_init__(self) -> None:
        for name in self.__dataclass_fields__:
            _int(getattr(self, name), 0, I64, name)

    def require_native_support(self) -> None:
        if self.cancel_ns or self.response_ns or self.private_event_ns:
            raise QuoteTradeReplayError("native execution supports order-entry latency only; cancel/response/private paths are unsupported")


@dataclass(frozen=True)
class QuoteTradeInstrument:
    instrument_id: int
    symbol: str
    quote_currency: str
    price_scale: int
    quantity_scale: int
    sequence_domain: str

    def __post_init__(self) -> None:
        _int(self.instrument_id, 0, 63, "instrument_id")
        for name in ("symbol", "quote_currency", "sequence_domain"):
            _text(getattr(self, name), name, 128)
        for name in ("price_scale", "quantity_scale"):
            _int(getattr(self, name), 1, 10**18, name)


@dataclass(frozen=True)
class QuoteTradeSource:
    source_id: str
    priority: int
    file: str
    rows: int
    bytes: int
    sha256: str

    def __post_init__(self) -> None:
        _source_name(self.source_id)
        if self.file != self.source_id+".jsonl":
            raise QuoteTradeReplayError("source filename must be the declared portable source ID plus .jsonl")
        _int(self.priority, 0, 15, "source priority")
        _int(self.rows, 0, 1000000, "source rows")
        _int(self.bytes, 0, 64*1024**2, "source bytes")
        if not isinstance(self.sha256, str) or re.fullmatch(r"[0-9a-f]{64}", self.sha256) is None:
            raise QuoteTradeReplayError("source checksum must be SHA-256")


@dataclass(frozen=True)
class QuoteTradeManifest:
    sources: tuple[QuoteTradeSource, ...]
    instruments: tuple[QuoteTradeInstrument, ...]
    data_origin: str
    clock_provenance: str
    rights_owner: str
    license_id: str
    retention_policy: str
    limits: QuoteTradeLimits = field(default_factory=QuoteTradeLimits)
    latency: QuoteTradeLatency = field(default_factory=QuoteTradeLatency)

    def __post_init__(self) -> None:
        if not isinstance(self.limits, QuoteTradeLimits) or not isinstance(self.latency, QuoteTradeLatency):
            raise QuoteTradeReplayError("manifest requires explicit limits/latency values")
        if (not isinstance(self.sources, tuple) or not 1 <= len(self.sources) <= self.limits.max_sources
                or any(not isinstance(s, QuoteTradeSource) for s in self.sources)):
            raise QuoteTradeReplayError("manifest source inventory exceeds its contract")
        if len({s.source_id for s in self.sources}) != len(self.sources) or [s.priority for s in self.sources] != list(range(len(self.sources))):
            raise QuoteTradeReplayError("sources require unique IDs and explicit contiguous priority order")
        if (not isinstance(self.instruments, tuple) or not 1 <= len(self.instruments) <= self.limits.max_instruments
                or any(not isinstance(i, QuoteTradeInstrument) for i in self.instruments)
                or [i.instrument_id for i in self.instruments] != list(range(len(self.instruments)))
                or len({i.symbol for i in self.instruments}) != len(self.instruments)):
            raise QuoteTradeReplayError("instruments require unique symbols and contiguous IDs")
        if (sum(s.rows for s in self.sources) > self.limits.max_records
                or sum(s.bytes for s in self.sources) > self.limits.max_total_bytes
                or any(s.bytes > self.limits.max_source_bytes for s in self.sources)):
            raise QuoteTradeReplayError("manifest source count/byte budget exceeded")
        if self.data_origin not in ("synthetic", "observed"):
            raise QuoteTradeReplayError("data_origin must explicitly be synthetic or observed")
        for name in ("clock_provenance", "rights_owner", "license_id", "retention_policy"):
            _text(getattr(self, name), name, 1024)

    @property
    def payload(self) -> dict[str, Any]:
        return {**asdict(self), "record_schema": "atomic-quote-or-trade-post-book-v1", "clock": "comparable-UTC-int64-nanoseconds",
                "merge_order": ["receive_time_ns", "source_priority", "source_ordinal"],
                "quality_policy": "reject-any-nonzero-quality-flags", "compression": "unsupported"}

    @property
    def encoded(self) -> bytes:
        payload = self.payload
        return _json({"format": FORMAT, "version": VERSION, "payload": payload, "payload_sha256": _sha(_json(payload))})+b"\n"

    @property
    def manifest_sha256(self) -> str:
        return _sha(self.encoded)

    def native_settings(self) -> dict[str, int]:
        self.latency.require_native_support()
        units = {(i.quote_currency, i.price_scale*i.quantity_scale) for i in self.instruments}
        if len(units) != 1:
            raise QuoteTradeReplayError("native instruments must share quote currency and monetary unit; FX/unit conversion is unsupported")
        return {"instruments": len(self.instruments), "latency_ns": self.latency.order_entry_ns,
                "maximum_feed_age_ns": self.limits.maximum_feed_age_ns}


@dataclass(frozen=True)
class QuoteTradeRecord:
    source_id: str
    source_ordinal: int
    instrument_id: int
    kind: str
    event_time_ns: int
    receive_time_ns: int
    book_sequence: int
    previous_book_sequence: int | None
    bids: tuple[tuple[int, int], ...]
    asks: tuple[tuple[int, int], ...]
    trade_price_ticks: int = 0
    trade_quantity_lots: int = 0
    aggressor: int = 0
    quality_flags: int = 0

    def __post_init__(self) -> None:
        _source_name(self.source_id)
        _int(self.source_ordinal, 0, U64, "source_ordinal")
        _int(self.instrument_id, 0, 63, "instrument_id")
        _int(self.event_time_ns, 0, I64, "event_time_ns")
        _int(self.receive_time_ns, self.event_time_ns, I64, "receive_time_ns")
        _int(self.book_sequence, 0, U64, "book_sequence")
        _int(self.quality_flags, 0, 2**32-1, "quality_flags")
        if self.previous_book_sequence is not None:
            _int(self.previous_book_sequence, 0, U64, "previous_book_sequence")
        if self.kind not in ("snapshot", "delta", "trade_snapshot"):
            raise QuoteTradeReplayError("unsupported record kind; unpaired trades are not post-trade books")
        if self.kind != "snapshot" and self.previous_book_sequence is None:
            raise QuoteTradeReplayError("delta/trade_snapshot requires an explicit previous book sequence")
        for name in ("bids", "asks"):
            levels = getattr(self, name)
            if not isinstance(levels, tuple) or len(levels) > 256:
                raise QuoteTradeReplayError("price levels must be bounded tuples")
            for item in levels:
                if not isinstance(item, tuple) or len(item) != 2:
                    raise QuoteTradeReplayError("each price level requires integer price/quantity")
                _int(item[0], 1, I64, "price_ticks")
                _int(item[1], 0 if self.kind == "delta" else 1, I64, "quantity_lots")
            prices = [p for p, _ in levels]
            if len(set(prices)) != len(prices):
                raise QuoteTradeReplayError("duplicate price level in atomic update")
            if self.kind != "delta" and (not prices or prices != sorted(prices, reverse=name == "bids")):
                raise QuoteTradeReplayError("snapshots require nonempty sorted unique sides")
        if self.kind == "delta" and not self.bids and not self.asks:
            raise QuoteTradeReplayError("empty delta is unsupported")
        if self.kind == "trade_snapshot":
            _int(self.trade_price_ticks, 1, I64, "trade_price_ticks")
            _int(self.trade_quantity_lots, 1, I64, "trade_quantity_lots")
            if type(self.aggressor) is not int or self.aggressor not in (-1, 1):
                raise QuoteTradeReplayError("paired trade requires explicit sell(-1)/buy(+1) aggressor")
        elif any(type(v) is not int or v != 0 for v in (self.trade_price_ticks, self.trade_quantity_lots, self.aggressor)):
            raise QuoteTradeReplayError("quote-only records cannot carry implicit trade fields")


@dataclass(frozen=True)
class QuoteTradeClock:
    native_sequence: int
    source_id: str
    source_priority: int
    source_ordinal: int
    instrument_id: int
    event_time_ns: int
    receive_time_ns: int
    exchange_watermark_ns: int
    book_sequence: int


@dataclass(frozen=True)
class QuoteTradeBatch:
    _records: np.ndarray = field(repr=False)
    origins: tuple[QuoteTradeClock, ...]

    def __post_init__(self) -> None:
        if self._records.ndim != 1 or self._records.dtype not in (BOOK_DTYPE, QUEUE_DTYPE) or not 1 <= len(self._records) <= 4096:
            raise QuoteTradeReplayError("native projection batch has invalid schema/size")
        if not isinstance(self.origins, tuple) or len(self.origins) != len(self._records):
            raise QuoteTradeReplayError("native projection must retain every source origin")
        owned = np.array(self._records, copy=True, order="C")
        owned.flags.writeable = False
        object.__setattr__(self, "_records", owned)

    @property
    def records(self) -> np.ndarray:
        owned = self._records.copy()
        owned.flags.writeable = False
        return owned


@dataclass(frozen=True)
class QuoteTradeCorpus:
    root: Path
    manifest: QuoteTradeManifest

    @classmethod
    def load(cls, root: str | Path) -> QuoteTradeCorpus:
        from gambit.quote_replay_io import load_quote_trade_corpus
        return load_quote_trade_corpus(root)


@dataclass(frozen=True)
class _Book:
    bids: dict[int, int]
    asks: dict[int, int]
    sequence: int
    exchange_time_ns: int


class QuoteTradeReplay:
    """Single-use verified merge and bounded native projection.

    Inputs are preverified on retained descriptors. A complete receipt requires
    exhausting the iterator, including EOF count/hash/stat checks. Early close or
    any error invalidates qualification. No output/source history is retained.
    """

    def __init__(self, corpus: QuoteTradeCorpus, *, projection: str = "queue") -> None:
        if not isinstance(corpus, QuoteTradeCorpus) or not isinstance(corpus.manifest, QuoteTradeManifest):
            raise TypeError("corpus must be QuoteTradeCorpus")
        if projection not in ("book", "queue") or sys.byteorder != "little":
            raise QuoteTradeReplayError("projection requires book/queue on a little-endian native host")
        corpus.manifest.native_settings()
        self._corpus, self._projection = corpus, projection
        self._readers: list[Any] = []
        self._heap: list[tuple[int, int, int, QuoteTradeRecord]] = []
        self._books: dict[int, _Book] = {}
        self._processed = 0
        self._clock: QuoteTradeClock | None = None
        self._status = "open"
        self._error: dict[str, str] | None = None
        self._started = False
        self._projection_hash, self._origin_hash = hashlib.sha256(), hashlib.sha256()
        self._heap_high = self._batch_high = self._levels_high = 0
        try:
            from gambit.quote_replay_io import open_quote_trade_sources
            self._readers = open_quote_trade_sources(corpus)
            for priority, reader in enumerate(self._readers):
                record = reader.read_record()
                if record is not None:
                    heapq.heappush(self._heap, (record.receive_time_ns, priority, record.source_ordinal, record))
            self._heap_high = len(self._heap)
        except BaseException as error:
            self._invalidate(error)
            raise

    def _invalidate(self, error: BaseException) -> None:
        self._status = "cancelled" if isinstance(error, (KeyboardInterrupt, GeneratorExit)) else "failed"
        self._error = {"type": type(error).__name__[:128], "message": str(error)[:512]}
        self._close_readers()

    def _close_readers(self) -> None:
        for reader in self._readers:
            reader.close()
        self._heap.clear()

    def _apply(self, record: QuoteTradeRecord) -> _Book:
        manifest, limits = self._corpus.manifest, self._corpus.manifest.limits
        if record.instrument_id >= len(manifest.instruments) or record.quality_flags:
            raise QuoteTradeReplayError("unknown instrument or nonzero source quality flags")
        if record.receive_time_ns-record.event_time_ns > limits.maximum_feed_age_ns:
            raise QuoteTradeReplayError("source observation exceeds explicit maximum feed age")
        previous = self._books.get(record.instrument_id)
        if previous is None:
            if record.kind != "snapshot" or record.previous_book_sequence is not None:
                raise QuoteTradeReplayError("book must begin with an explicit snapshot")
        elif (record.previous_book_sequence != previous.sequence or record.book_sequence != previous.sequence+1
              or record.event_time_ns < previous.exchange_time_ns):
            raise QuoteTradeReplayError("gapped/duplicate/backward book sequence or exchange time")
        if record.kind == "delta":
            if previous is None:
                raise QuoteTradeReplayError("delta lacks an initialized book")
            bids, asks = previous.bids.copy(), previous.asks.copy()
            for target, updates in ((bids, record.bids), (asks, record.asks)):
                for price, quantity in updates:
                    if quantity:
                        target[price] = quantity
                    elif price not in target:
                        raise QuoteTradeReplayError("delta deletes an unknown observed level")
                    else:
                        del target[price]
        else:
            bids, asks = dict(record.bids), dict(record.asks)
        if not bids or not asks or max(bids) > min(asks):
            raise QuoteTradeReplayError("empty or crossed post-update book")
        if len(bids) > limits.max_levels or len(asks) > limits.max_levels:
            raise QuoteTradeReplayError("book depth budget exceeded; silent truncation is unsupported")
        book = _Book(bids, asks, record.book_sequence, record.event_time_ns)
        self._books[record.instrument_id] = book
        self._levels_high = max(self._levels_high, len(bids), len(asks))
        return book

    def iter_batches(self) -> Iterator[QuoteTradeBatch]:
        if self._started or self._status != "open":
            raise QuoteTradeReplayError("replay is single-use and must be open")
        self._started = True
        try:
            while self._heap:
                records = np.zeros(self._corpus.manifest.limits.batch_rows, dtype=QUEUE_DTYPE if self._projection == "queue" else BOOK_DTYPE)
                origins: list[QuoteTradeClock] = []
                while self._heap and len(origins) < len(records):
                    _, priority, _, record = heapq.heappop(self._heap)
                    book = self._apply(record)
                    if self._clock is not None and record.receive_time_ns < self._clock.receive_time_ns:
                        raise QuoteTradeReplayError("receive clock cannot go backward")
                    watermark = max(record.event_time_ns, self._clock.exchange_watermark_ns if self._clock else 0)
                    clock = QuoteTradeClock(self._processed, record.source_id, priority, record.source_ordinal,
                                             record.instrument_id, record.event_time_ns, record.receive_time_ns,
                                             watermark, record.book_sequence)
                    row = records[len(origins)]
                    target = row["book"] if self._projection == "queue" else row
                    bid, ask = max(book.bids), min(book.asks)
                    target["sequence"], target["event_time_ns"], target["receive_time_ns"] = self._processed, record.event_time_ns, record.receive_time_ns
                    target["bid"], target["ask"] = bid, ask
                    target["bid_size"], target["ask_size"], target["instrument_id"] = book.bids[bid], book.asks[ask], record.instrument_id
                    if self._projection == "queue":
                        row["trade_price"], row["trade_size"], row["aggressor"] = record.trade_price_ticks, record.trade_quantity_lots, record.aggressor
                    origins.append(clock)
                    self._clock = clock
                    self._processed += 1
                    self._origin_hash.update(_json(asdict(clock))+b"\n")
                    next_record = self._readers[priority].read_record()
                    if next_record is not None:
                        heapq.heappush(self._heap, (next_record.receive_time_ns, priority, next_record.source_ordinal, next_record))
                    self._heap_high = max(self._heap_high, len(self._heap))
                self._projection_hash.update(records[:len(origins)].tobytes())
                self._batch_high = max(self._batch_high, len(origins))
                yield QuoteTradeBatch(records[:len(origins)], tuple(origins))
                if self._status != "open":
                    raise QuoteTradeReplayError("replay was closed before complete consumption")
            if self._processed != sum(s.rows for s in self._corpus.manifest.sources):
                raise QuoteTradeReplayError("merged record inventory mismatch")
            self._status = "complete"
        except BaseException as error:
            self._invalidate(error)
            raise
        finally:
            self._close_readers()

    @property
    def clock(self) -> QuoteTradeClock | None:
        return self._clock

    @property
    def receipt(self) -> dict[str, Any]:
        complete = self._status == "complete"
        return {"format": "gambit.quote-trade-replay", "version": 1, "status": self._status,
                "manifest_sha256": self._corpus.manifest.manifest_sha256, "data_origin": self._corpus.manifest.data_origin,
                "projection": self._projection, "processed": self._processed, "expected_records": sum(s.rows for s in self._corpus.manifest.sources),
                "projection_sha256": self._projection_hash.hexdigest() if complete else None,
                "origins_sha256": self._origin_hash.hexdigest() if complete else None,
                "clock": asdict(self._clock) if self._clock else None, "heap_high_water": self._heap_high,
                "projection_high_water": self._batch_high, "book_states": len(self._books),
                "levels_per_side_high_water": self._levels_high, "error": self._error,
                "qualification": "schema/continuity experiment only; no venue/LAT-09/production approval"}

    def close(self) -> None:
        if self._status == "open":
            self._status = "cancelled"
            self._error = {"type": "EarlyClose", "message": "replay closed without complete consumption"}
        self._close_readers()

    def __enter__(self) -> QuoteTradeReplay:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def run_quote_trade_replay(corpus: QuoteTradeCorpus, *, projection: str = "queue", cash: int,
                          target_lots: int, rebalance_events: int, fee_ppm: int = 0, audit_capacity: int = 10000) -> dict[str, Any]:
    """Return native results only after complete verified replay; no engine escapes."""
    if TopOfBookBacktester is None:
        raise ImportError("native top-of-book extension is required for execution")
    for name, value, low, high in (("cash", cash, 0, I64), ("target_lots", target_lots, 1, I64),
                                   ("rebalance_events", rebalance_events, 1, U64), ("fee_ppm", fee_ppm, 0, 1000000),
                                   ("audit_capacity", audit_capacity, 1, corpus.manifest.limits.max_native_audit)):
        _int(value, low, high, name)
    settings = {**corpus.manifest.native_settings(), "cash": cash, "target_lots": target_lots,
                "rebalance_events": rebalance_events, "fee_ppm": fee_ppm, "audit_capacity": audit_capacity,
                "execution_model": "fifo" if projection == "queue" else "market"}
    engine = TopOfBookBacktester(**settings)
    with QuoteTradeReplay(corpus, projection=projection) as replay:
        for batch in replay.iter_batches():
            if projection == "queue":
                engine.process_queue_batch(batch.records)
            else:
                engine.process_batch(batch.records)
        if replay.receipt["status"] != "complete":
            raise QuoteTradeReplayError("cannot publish an incomplete native replay")
        result = engine.result()
        scalar = {name: int(result[name]) for name in ("processed", "cash", "equity", "net_pnl", "total_fees")}
        arrays = {name: _sha(value.tobytes()) for name, value in result.items() if isinstance(value, np.ndarray)}
        return {"native": result, "replay": replay.receipt, "engine_config": settings,
                "native_result_sha256": _sha(_json({"scalars": scalar, "arrays": arrays, "engine_config": settings}))}
