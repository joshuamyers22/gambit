"""Bounded, atomic, non-executable regression diagnostic evidence."""

from __future__ import annotations

import io
import json
import os
import tempfile
import zipfile
from dataclasses import asdict
from pathlib import Path
from typing import Any

import polars as pl

from gambit.configuration import fingerprint_polars_frame
from gambit.regression_diagnostics import (
    MAX_ROWS,
    MAX_TABLE_BYTES,
    TABLE_NAMES,
    RegressionDiagnosticConfig,
    RegressionDiagnosticData,
    RegressionDiagnosticResult,
    RegressionDiagnosticSchema,
    _json,
    _sha,
)

FORMAT = "gambit.regression-diagnostic"
VERSION = 1
MAX_MANIFEST_BYTES = 4*1024**2
MAX_BUNDLE_BYTES = 128*1024**2


class RegressionDiagnosticResultError(ValueError):
    """Regression evidence is malformed, incomplete or inconsistent."""


def _fields(value: Any, expected: set[str]) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != expected:
        raise RegressionDiagnosticResultError("missing or unexpected evidence fields")
    return value


def _unique(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise RegressionDiagnosticResultError("duplicate JSON field")
        result[name] = value
    return result


def _constant(value):
    raise RegressionDiagnosticResultError("nonfinite JSON constant")


def save_regression_diagnostic(result: RegressionDiagnosticResult, destination: str | Path) -> Path:
    if not isinstance(result, RegressionDiagnosticResult):
        raise TypeError("result must be RegressionDiagnosticResult")
    result.validate()
    destination = Path(destination)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    frames = {"input": result.data.diagnostic_frame(), **dict(result._tables)}
    payloads, metadata = {}, {}
    for name, frame in frames.items():
        stream = io.BytesIO()
        frame.write_ipc(stream, compression="uncompressed")
        content = stream.getvalue()
        if len(content) > MAX_TABLE_BYTES:
            raise RegressionDiagnosticResultError("table file byte budget exceeded")
        payloads[name+".arrow"] = content
        metadata[name] = {"bytes": len(content), "sha256": _sha(content), "rows": frame.height,
                          "schema": [(n, str(dtype)) for n, dtype in frame.schema.items()],
                          "fingerprint": fingerprint_polars_frame(frame)}
    payload = {"source_id": result.data.source_id, "label_id": result.data.label_id,
               "schema": asdict(result.data.schema), "config": asdict(result.config), "input_sha256": result.data.input_sha256,
               "report": result.report, "environment": json.loads(result.environment_json), "tables": metadata,
               "configuration_sha256": result.configuration_sha256, "execution_sha256": result.execution_sha256,
               "results_sha256": result.results_sha256}
    manifest = _json({"format": FORMAT, "version": VERSION, "payload": payload, "payload_sha256": _sha(_json(payload))})
    if len(manifest) > MAX_MANIFEST_BYTES:
        raise RegressionDiagnosticResultError("regression manifest byte budget exceeded")
    descriptor, temporary = tempfile.mkstemp(prefix=f".{destination.name}.", dir=destination.parent)
    try:
        with os.fdopen(descriptor, "w+b") as target:
            with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
                for name, content in {"manifest.json": manifest, **payloads}.items():
                    archive.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), content)
            if target.tell() > MAX_BUNDLE_BYTES:
                raise RegressionDiagnosticResultError("regression bundle byte budget exceeded")
            target.flush()
            os.fsync(target.fileno())
        os.link(temporary, destination)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return destination


def load_regression_diagnostic(source: str | Path) -> RegressionDiagnosticResult:
    try:
        source = Path(source)
        if source.is_symlink():
            raise RegressionDiagnosticResultError("regression bundle must not be a symlink")
        with source.open("rb") as file:
            raw = file.read(MAX_BUNDLE_BYTES+1)
        if len(raw) > MAX_BUNDLE_BYTES:
            raise RegressionDiagnosticResultError("regression bundle byte budget exceeded")
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            required = {"manifest.json", "input.arrow", *(name+".arrow" for name in TABLE_NAMES)}
            members = archive.infolist()
            if (len(members) != len(required) or {m.filename for m in members} != required
                    or any(m.compress_type != zipfile.ZIP_STORED or m.flag_bits & 1 for m in members)):
                raise RegressionDiagnosticResultError("unknown/duplicate/compressed regression members")
            if archive.getinfo("manifest.json").file_size > MAX_MANIFEST_BYTES:
                raise RegressionDiagnosticResultError("regression manifest byte budget exceeded")
            envelope = _fields(json.loads(archive.read("manifest.json"), object_pairs_hook=_unique, parse_constant=_constant),
                               {"format", "version", "payload", "payload_sha256"})
            if envelope["format"] != FORMAT or type(envelope["version"]) is not int or envelope["version"] != VERSION:
                raise RegressionDiagnosticResultError("unsupported regression format/version")
            payload = _fields(envelope["payload"], {"source_id", "label_id", "schema", "config", "input_sha256", "report",
                                                   "environment", "tables", "configuration_sha256", "execution_sha256", "results_sha256"})
            if _sha(_json(payload)) != envelope["payload_sha256"]:
                raise RegressionDiagnosticResultError("regression payload checksum mismatch")
            _fields(payload["tables"], {"input", *TABLE_NAMES})
            frames = {}
            for name, meta in payload["tables"].items():
                _fields(meta, {"bytes", "sha256", "rows", "schema", "fingerprint"})
                if type(meta["bytes"]) is not int or not 0 < meta["bytes"] <= MAX_TABLE_BYTES:
                    raise RegressionDiagnosticResultError("regression table byte budget exceeded")
                if type(meta["rows"]) is not int or not 0 <= meta["rows"] <= MAX_ROWS:
                    raise RegressionDiagnosticResultError("regression table row budget exceeded")
                if archive.getinfo(name+".arrow").file_size != meta["bytes"]:
                    raise RegressionDiagnosticResultError("regression table file size mismatch")
                content = archive.read(name+".arrow")
                if _sha(content) != meta["sha256"]:
                    raise RegressionDiagnosticResultError("regression table checksum mismatch")
                if not isinstance(meta["schema"], list) or not 1 <= len(meta["schema"]) <= 80:
                    raise RegressionDiagnosticResultError("regression table column budget exceeded")
                actual_schema = pl.read_ipc_schema(io.BytesIO(content))
                allowed = {pl.String, pl.Boolean, pl.Int32, pl.UInt32, pl.Float64, pl.Datetime("ns")}
                if len(actual_schema) > 80 or any(dtype not in allowed for dtype in actual_schema.values()):
                    raise RegressionDiagnosticResultError("regression table must contain bounded primitive columns")
                frame = pl.read_ipc(io.BytesIO(content), memory_map=False, n_rows=meta["rows"]+1)
                if (frame.height != meta["rows"] or frame.estimated_size() > MAX_TABLE_BYTES
                        or _json([(n, str(t)) for n, t in frame.schema.items()]) != _json(meta["schema"])
                        or fingerprint_polars_frame(frame) != meta["fingerprint"]):
                    raise RegressionDiagnosticResultError("regression table schema/fingerprint mismatch")
                frames[name] = frame
        schema_payload = _fields(payload["schema"], set(RegressionDiagnosticSchema.__dataclass_fields__))
        if any(not isinstance(schema_payload[n], list) for n in ("features", "feature_available_at", "feature_units")):
            raise RegressionDiagnosticResultError("feature schema must contain explicit lists")
        schema = RegressionDiagnosticSchema(**{**schema_payload, "features": tuple(schema_payload["features"]),
                                                "feature_available_at": tuple(schema_payload["feature_available_at"]),
                                                "feature_units": tuple(schema_payload["feature_units"])})
        config = RegressionDiagnosticConfig(**_fields(payload["config"], set(RegressionDiagnosticConfig.__dataclass_fields__)))
        original = frames.pop("input")
        data = RegressionDiagnosticData(original, schema, source_id=payload["source_id"], label_id=payload["label_id"])
        if original.columns != list(schema.columns) or not original.equals(data.diagnostic_frame()):
            raise RegressionDiagnosticResultError("regression input snapshot must be canonical")
        if data.input_sha256 != payload["input_sha256"]:
            raise RegressionDiagnosticResultError("regression input identity mismatch")
        result = RegressionDiagnosticResult(data, config, _json(payload["report"]).decode(), _json(payload["environment"]).decode(), frames)
        expected = {"results_sha256": result.results_sha256, "configuration_sha256": result.configuration_sha256,
                    "execution_sha256": result.execution_sha256}
        if any(payload[name] != value for name, value in expected.items()):
            raise RegressionDiagnosticResultError("regression result identity mismatch")
        return result
    except RegressionDiagnosticResultError:
        raise
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError, OSError, RecursionError, EOFError,
            zipfile.BadZipFile, pl.exceptions.PolarsError) as error:
        raise RegressionDiagnosticResultError(f"invalid regression evidence: {error}") from error
