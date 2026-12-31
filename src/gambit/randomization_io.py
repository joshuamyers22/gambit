"""Versioned, bounded, non-executable QP-01 research evidence bundles."""

from __future__ import annotations

import io
import json
import os
import tempfile
import zipfile
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np

from gambit.randomization import (
    MAX_INPUT_BYTES,
    LaggedSignReturnStrategy,
    RandomizationConfig,
    RandomizationData,
    RandomizationResult,
    RandomizationTrial,
    _json,
    _sha,
)
from gambit.research_workers import ResearchExecutionLimits

FORMAT = "gambit.strategy-randomization"
VERSION = 1
MAX_MANIFEST_BYTES = 32 * 1024**2
MAX_BUNDLE_BYTES = 80 * 1024**2
ARRAY_NAMES = ("timestamps", "returns", "eligible", "return_available_at", "eligibility_available_at",
               "block_available_at", "block_codes")


class RandomizationResultError(ValueError):
    """A persisted randomization bundle is corrupt, incomplete or inconsistent."""


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for name, value in pairs:
        if name in result:
            raise RandomizationResultError(f"duplicate JSON field: {name}")
        result[name] = value
    return result


def _constant(value: str) -> None:
    raise RandomizationResultError(f"nonfinite JSON constant: {value}")


def _fields(value: Any, names: set[str], name: str) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != names:
        raise RandomizationResultError(f"{name} has missing or unexpected fields")
    return value


def save_randomization_result(result: RandomizationResult, destination: str | Path) -> Path:
    """Publish one ZIP_STORED evidence file by an exclusive atomic hard link."""
    if not isinstance(result, RandomizationResult):
        raise TypeError("result must be RandomizationResult")
    result.__post_init__()
    destination = Path(destination)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    arrays = {}
    payloads = {}
    for name in ARRAY_NAMES:
        array = result.data._arrays[name]
        stream = io.BytesIO()
        np.save(stream, array, allow_pickle=False)
        content = stream.getvalue()
        payloads[f"{name}.npy"] = content
        arrays[name] = {"dtype": array.dtype.str, "shape": list(array.shape),
                        "bytes": len(content), "sha256": _sha(content)}
    payload = {
        "input": {"symbols": result.data.symbols, "blocks": result.data.blocks,
                  "source_id": result.data.source_id, "sha256": result.data.input_sha256},
        "arrays": arrays, "strategy": result.strategy.identity, "config": asdict(result.config),
        "trials": [asdict(trial) for trial in result.trials], "environment": json.loads(result.environment_json),
        "summary": result.summary, "design": result.design, "design_sha256": result.design_sha256,
        "results_sha256": result.results_sha256, "configuration_sha256": result.configuration_sha256,
        "execution_sha256": result.execution_sha256,
    }
    manifest = _json({"format": FORMAT, "version": VERSION, "payload": payload, "payload_sha256": _sha(_json(payload))})
    if len(manifest) > MAX_MANIFEST_BYTES:
        raise RandomizationResultError("manifest exceeds byte limit")
    descriptor, temporary = tempfile.mkstemp(prefix=f".{destination.name}.", dir=destination.parent)
    try:
        with os.fdopen(descriptor, "w+b") as target:
            with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
                for name, content in {"manifest.json": manifest, **payloads}.items():
                    info = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
                    archive.writestr(info, content)
            if target.tell() > MAX_BUNDLE_BYTES:
                raise RandomizationResultError("bundle exceeds byte limit")
            target.flush()
            os.fsync(target.fileno())
        os.link(temporary, destination)  # atomic and refuses an existing destination
    finally:
        Path(temporary).unlink(missing_ok=True)
    return destination


def _read_array(content: bytes, expected: dict[str, Any], shape: tuple[int, ...], dtype: str) -> np.ndarray:
    _fields(expected, {"dtype", "shape", "bytes", "sha256"}, "array metadata")
    if (type(expected["bytes"]) is not int or not isinstance(expected["shape"], list)
            or any(type(n) is not int for n in expected["shape"])):
        raise RandomizationResultError("array sizes/shapes must be integers, not booleans")
    if expected["shape"] != list(shape) or expected["dtype"] != dtype or expected["bytes"] != len(content):
        raise RandomizationResultError("array metadata shape/dtype/size mismatch")
    if _sha(content) != expected["sha256"]:
        raise RandomizationResultError("array checksum mismatch")
    stream = io.BytesIO(content)
    version = np.lib.format.read_magic(stream)
    if version != (1, 0):
        raise RandomizationResultError("unsupported NPY version")
    if len(content) < 10 or int.from_bytes(content[8:10], "little") > 4096:
        raise RandomizationResultError("array header byte limit exceeded")
    actual_shape, fortran, actual_dtype = np.lib.format.read_array_header_1_0(stream)
    if actual_shape != shape or actual_dtype.str != dtype or fortran or actual_dtype.hasobject:
        raise RandomizationResultError("array header does not match bounded schema")
    size = math_product(shape) * actual_dtype.itemsize
    if size > MAX_INPUT_BYTES or len(content) != stream.tell() + size:
        raise RandomizationResultError("array data byte limit/length mismatch")
    return np.frombuffer(content, dtype=actual_dtype, offset=stream.tell()).reshape(shape).copy()


def math_product(shape: tuple[int, ...]) -> int:
    result = 1
    for value in shape:
        result *= value
    return result


def load_randomization_result(source: str | Path) -> RandomizationResult:
    """Validate all budgets, schemas, identities and summaries before returning."""
    source = Path(source)
    try:
        if source.is_symlink():
            raise RandomizationResultError("bundle must be a regular file, not a symlink")
        with source.open("rb") as file:
            raw = file.read(MAX_BUNDLE_BYTES + 1)
        if len(raw) > MAX_BUNDLE_BYTES:
            raise RandomizationResultError("bundle byte limit exceeded")
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            members = archive.infolist()
            names = [member.filename for member in members]
            required = {"manifest.json", *(f"{name}.npy" for name in ARRAY_NAMES)}
            if (len(names) != len(required) or set(names) != required
                    or any(m.compress_type != zipfile.ZIP_STORED or m.flag_bits & 1 for m in members)):
                raise RandomizationResultError("bundle has unexpected/duplicate/compressed members")
            if archive.getinfo("manifest.json").file_size > MAX_MANIFEST_BYTES:
                raise RandomizationResultError("manifest byte limit exceeded")
            envelope = json.loads(archive.read("manifest.json"), object_pairs_hook=_unique, parse_constant=_constant)
            _fields(envelope, {"format", "version", "payload", "payload_sha256"}, "manifest")
            if envelope["format"] != FORMAT or type(envelope["version"]) is not int or envelope["version"] != VERSION:
                raise RandomizationResultError("unsupported evidence format/version")
            payload = _fields(envelope["payload"], {"input", "arrays", "strategy", "config", "trials", "environment",
                                                    "summary", "design", "design_sha256", "results_sha256",
                                                    "configuration_sha256", "execution_sha256"}, "payload")
            if _sha(_json(payload)) != envelope["payload_sha256"]:
                raise RandomizationResultError("manifest payload checksum mismatch")
            input_meta = _fields(payload["input"], {"symbols", "blocks", "source_id", "sha256"}, "input")
            symbols, blocks = input_meta["symbols"], input_meta["blocks"]
            if (not isinstance(symbols, list) or not isinstance(blocks, list)
                    or not 1 <= len(symbols) <= 128 or not 1 <= len(blocks) <= 100000):
                raise RandomizationResultError("input rows/assets exceed schema limits")
            rows, assets = len(blocks), len(symbols)
            _fields(payload["arrays"], set(ARRAY_NAMES), "arrays")
            schema = {"timestamps": ((rows,), "<i8"), "returns": ((rows, assets), "<f8"),
                      "eligible": ((rows, assets), "|b1"), "return_available_at": ((rows, assets), "<i8"),
                      "eligibility_available_at": ((rows, assets), "<i8"), "block_available_at": ((rows,), "<i8"),
                      "block_codes": ((rows,), "<i4")}
            if sum(math_product(shape) * np.dtype(dtype).itemsize for shape, dtype in schema.values()) > MAX_INPUT_BYTES:
                raise RandomizationResultError("aggregate array byte limit exceeded")
            arrays = {}
            for name, (shape, dtype) in schema.items():
                if archive.getinfo(name+".npy").file_size > math_product(shape) * np.dtype(dtype).itemsize + 4096:
                    raise RandomizationResultError("array file exceeds expected byte budget")
                arrays[name] = _read_array(archive.read(name+".npy"), payload["arrays"][name], shape, dtype)
        data = RandomizationData(arrays["timestamps"].view("datetime64[ns]"), arrays["returns"],
                                 symbols=tuple(symbols), blocks=tuple(blocks), eligible=arrays["eligible"],
                                 return_available_at=arrays["return_available_at"].view("datetime64[ns]"),
                                 eligibility_available_at=arrays["eligibility_available_at"].view("datetime64[ns]"),
                                 block_available_at=arrays["block_available_at"].view("datetime64[ns]"),
                                 source_id=input_meta["source_id"])
        if not np.array_equal(data._arrays["block_codes"], arrays["block_codes"]) or data.input_sha256 != input_meta["sha256"]:
            raise RandomizationResultError("input identity/block code mismatch")
        strategy_payload = _fields(payload["strategy"], {"strategy", "cost_bps", "weights", "first_row", "terminal_liquidation"}, "strategy")
        strategy = LaggedSignReturnStrategy(strategy_payload["cost_bps"])
        if strategy.identity != strategy_payload:
            raise RandomizationResultError("unknown strategy definition")
        config_payload = _fields(payload["config"], {"trials", "seed", "workers", "max_trials", "limits"}, "config")
        _fields(config_payload["limits"], set(ResearchExecutionLimits.__dataclass_fields__), "limits")
        config = RandomizationConfig(**{**config_payload, "limits": ResearchExecutionLimits(**config_payload["limits"])})
        trial_payload = payload["trials"]
        if not isinstance(trial_payload, list) or len(trial_payload) > config.max_trials + 1:
            raise RandomizationResultError("trial inventory exceeds declared limit")
        trials = tuple(RandomizationTrial(**_fields(t, set(RandomizationTrial.__dataclass_fields__), "trial")) for t in trial_payload)
        result = RandomizationResult(data, strategy, config, trials, _json(payload["environment"]).decode())
        if (_json(result.summary) != _json(payload["summary"]) or _json(result.design) != _json(payload["design"])
                or result.design_sha256 != payload["design_sha256"] or result.results_sha256 != payload["results_sha256"]
                or result.configuration_sha256 != payload["configuration_sha256"] or result.execution_sha256 != payload["execution_sha256"]):
            raise RandomizationResultError("summary/design/result identity does not reconcile")
        return result
    except RandomizationResultError:
        raise
    except (OSError, ValueError, TypeError, KeyError, OverflowError, zipfile.BadZipFile, EOFError, RecursionError) as error:
        raise RandomizationResultError(f"invalid randomization bundle: {error}") from error
