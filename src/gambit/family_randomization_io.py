"""Separate bounded version-1 evidence for complete strategy families."""

from __future__ import annotations

import io
import json
import os
import tempfile
import zipfile
from dataclasses import asdict
from pathlib import Path

import numpy as np

from gambit.family_randomization import (
    FamilyCandidateOutcome,
    FamilyRandomizationResult,
    FamilyRandomizationTrial,
    FamilyResearchContext,
    StrategyFamilyCandidate,
    _validate_design,
)
from gambit.randomization import MAX_INPUT_BYTES, RandomizationConfig, RandomizationData, _json, _sha
from gambit.randomization_io import ARRAY_NAMES, _constant, _fields, _read_array, _unique, math_product
from gambit.research_workers import ResearchExecutionLimits

FORMAT = "gambit.strategy-family-randomization"
VERSION = 1
MAX_MANIFEST_BYTES = 64*1024**2
MAX_BUNDLE_BYTES = 112*1024**2


class FamilyRandomizationResultError(ValueError):
    """Family evidence is corrupt, incomplete or inconsistent."""


def save_family_randomization(result: FamilyRandomizationResult, destination: str | Path) -> Path:
    if not isinstance(result, FamilyRandomizationResult):
        raise TypeError("result must be FamilyRandomizationResult")
    result.__post_init__()
    destination = Path(destination)
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    arrays, contents = {}, {}
    for name in ARRAY_NAMES:
        array = result.data._arrays[name]
        stream = io.BytesIO()
        np.save(stream, array, allow_pickle=False)
        raw = stream.getvalue()
        contents[name+".npy"] = raw
        arrays[name] = {"dtype": array.dtype.str, "shape": list(array.shape), "bytes": len(raw), "sha256": _sha(raw)}
    payload = {"input": {"symbols": result.data.symbols, "blocks": result.data.blocks,
                         "source_id": result.data.source_id, "sha256": result.data.input_sha256},
               "arrays": arrays, "candidates": [asdict(c) for c in result.candidates], "context": asdict(result.context),
               "config": asdict(result.config), "trials": [asdict(t) for t in result.trials],
               "environment": json.loads(result.environment_json), "summary": result.summary, "design": result.design,
               "design_sha256": result.design_sha256, "configuration_sha256": result.configuration_sha256,
               "execution_sha256": result.execution_sha256, "results_sha256": result.results_sha256}
    manifest = _json({"format": FORMAT, "version": VERSION, "payload": payload, "payload_sha256": _sha(_json(payload))})
    if len(manifest) > MAX_MANIFEST_BYTES:
        raise FamilyRandomizationResultError("family manifest exceeds byte limit")
    descriptor, temporary = tempfile.mkstemp(prefix=f".{destination.name}.", dir=destination.parent)
    try:
        with os.fdopen(descriptor, "w+b") as target:
            with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
                for name, content in {"manifest.json": manifest, **contents}.items():
                    archive.writestr(zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)), content)
            if target.tell() > MAX_BUNDLE_BYTES:
                raise FamilyRandomizationResultError("family bundle exceeds byte limit")
            target.flush()
            os.fsync(target.fileno())
        os.link(temporary, destination)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return destination


def load_family_randomization(source: str | Path) -> FamilyRandomizationResult:
    try:
        source = Path(source)
        if source.is_symlink():
            raise FamilyRandomizationResultError("family bundle must not be a symlink")
        with source.open("rb") as file:
            raw = file.read(MAX_BUNDLE_BYTES+1)
        if len(raw) > MAX_BUNDLE_BYTES:
            raise FamilyRandomizationResultError("family bundle exceeds byte limit")
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            members = archive.infolist()
            required = {"manifest.json", *(name+".npy" for name in ARRAY_NAMES)}
            if (len(members) != len(required) or {m.filename for m in members} != required
                    or any(m.compress_type != zipfile.ZIP_STORED or m.flag_bits & 1 for m in members)):
                raise FamilyRandomizationResultError("unexpected/duplicate/compressed family members")
            if archive.getinfo("manifest.json").file_size > MAX_MANIFEST_BYTES:
                raise FamilyRandomizationResultError("family manifest exceeds byte limit")
            envelope = _fields(json.loads(archive.read("manifest.json"), object_pairs_hook=_unique, parse_constant=_constant),
                               {"format", "version", "payload", "payload_sha256"}, "family envelope")
            if envelope["format"] != FORMAT or type(envelope["version"]) is not int or envelope["version"] != VERSION:
                raise FamilyRandomizationResultError("unsupported family format/version")
            payload = _fields(envelope["payload"], {"input", "arrays", "candidates", "context", "config", "trials", "environment",
                                                   "summary", "design", "design_sha256", "configuration_sha256",
                                                   "execution_sha256", "results_sha256"}, "family payload")
            if _sha(_json(payload)) != envelope["payload_sha256"]:
                raise FamilyRandomizationResultError("family payload checksum mismatch")
            meta = _fields(payload["input"], {"symbols", "blocks", "source_id", "sha256"}, "input")
            if (not isinstance(meta["symbols"], list) or not 1 <= len(meta["symbols"]) <= 128
                    or not isinstance(meta["blocks"], list) or not 1 <= len(meta["blocks"]) <= 100000):
                raise FamilyRandomizationResultError("family input shape budget exceeded")
            rows, assets = len(meta["blocks"]), len(meta["symbols"])
            schema = {"timestamps": ((rows,), "<i8"), "returns": ((rows, assets), "<f8"),
                      "eligible": ((rows, assets), "|b1"), "return_available_at": ((rows, assets), "<i8"),
                      "eligibility_available_at": ((rows, assets), "<i8"), "block_available_at": ((rows,), "<i8"),
                      "block_codes": ((rows,), "<i4")}
            if sum(math_product(shape)*np.dtype(dtype).itemsize for shape, dtype in schema.values()) > MAX_INPUT_BYTES:
                raise FamilyRandomizationResultError("family aggregate input byte budget exceeded")
            _fields(payload["arrays"], set(ARRAY_NAMES), "arrays")
            arrays = {}
            for name, (shape, dtype) in schema.items():
                if archive.getinfo(name+".npy").file_size > math_product(shape)*np.dtype(dtype).itemsize+4096:
                    raise FamilyRandomizationResultError("family array byte budget exceeded")
                arrays[name] = _read_array(archive.read(name+".npy"), payload["arrays"][name], shape, dtype)
        data = RandomizationData(arrays["timestamps"].view("datetime64[ns]"), arrays["returns"],
                                 symbols=tuple(meta["symbols"]), blocks=tuple(meta["blocks"]), eligible=arrays["eligible"],
                                 return_available_at=arrays["return_available_at"].view("datetime64[ns]"),
                                 eligibility_available_at=arrays["eligibility_available_at"].view("datetime64[ns]"),
                                 block_available_at=arrays["block_available_at"].view("datetime64[ns]"), source_id=meta["source_id"])
        if data.input_sha256 != meta["sha256"] or not np.array_equal(data._arrays["block_codes"], arrays["block_codes"]):
            raise FamilyRandomizationResultError("family input identity mismatch")
        if not isinstance(payload["candidates"], list) or not 1 <= len(payload["candidates"]) <= 32:
            raise FamilyRandomizationResultError("family candidate budget exceeded")
        candidates = tuple(StrategyFamilyCandidate(**_fields(c, {"candidate_id", "lag", "direction", "cost_bps"}, "candidate"))
                           for c in payload["candidates"])
        context = FamilyResearchContext(**_fields(payload["context"], set(FamilyResearchContext.__dataclass_fields__), "context"))
        config_meta = _fields(payload["config"], {"trials", "seed", "workers", "max_trials", "limits"}, "config")
        limits = ResearchExecutionLimits(**_fields(config_meta["limits"], set(ResearchExecutionLimits.__dataclass_fields__), "limits"))
        config = RandomizationConfig(**{**config_meta, "limits": limits})
        _validate_design(data, candidates, context, config)
        if not isinstance(payload["trials"], list) or len(payload["trials"]) > config.max_trials+1:
            raise FamilyRandomizationResultError("family trial budget exceeded")
        trials = []
        for trial in payload["trials"]:
            _fields(trial, set(FamilyRandomizationTrial.__dataclass_fields__), "trial")
            if not isinstance(trial["outcomes"], list) or len(trial["outcomes"]) != len(candidates):
                raise FamilyRandomizationResultError("family candidate outcome inventory mismatch")
            outcomes = tuple(FamilyCandidateOutcome(**_fields(o, set(FamilyCandidateOutcome.__dataclass_fields__), "outcome"))
                             for o in trial["outcomes"])
            trials.append(FamilyRandomizationTrial(**{**trial, "outcomes": outcomes}))
        result = FamilyRandomizationResult(data, candidates, context, config, tuple(trials), _json(payload["environment"]).decode())
        expected = {"summary": result.summary, "design": result.design, "design_sha256": result.design_sha256,
                    "configuration_sha256": result.configuration_sha256, "execution_sha256": result.execution_sha256,
                    "results_sha256": result.results_sha256}
        if any(_json(payload[name]) != _json(value) for name, value in expected.items()):
            raise FamilyRandomizationResultError("family summary/design/identity reconciliation failed")
        return result
    except FamilyRandomizationResultError:
        raise
    except (ValueError, TypeError, KeyError, AttributeError, OverflowError, OSError, RecursionError, zipfile.BadZipFile, EOFError) as error:
        raise FamilyRandomizationResultError(f"invalid family evidence: {error}") from error
