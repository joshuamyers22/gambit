"""Complete, atomic and bounded QP-01 bundles, including failed experiments."""

from __future__ import annotations

import hashlib
import io
import json
import threading
import zipfile
from dataclasses import replace

import numpy as np
import pytest

from gambit import (
    LaggedSignReturnStrategy,
    RandomizationConfig,
    RandomizationResult,
    RandomizationResultError,
    StrategyRandomizationRunner,
)
from test_randomization import make_data, run

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def result():
    return run(trials=5)


def rewrite(source, destination, mutate, *, recalculate=True):
    with zipfile.ZipFile(source) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    manifest = json.loads(files["manifest.json"])
    mutate(manifest, files)
    if recalculate:
        payload = json.dumps(manifest["payload"], sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        manifest["payload_sha256"] = hashlib.sha256(payload).hexdigest()
    files["manifest.json"] = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, data in files.items():
            archive.writestr(name, data)


def test_round_trip_retains_every_input_trial_definition_and_identity(result, tmp_path):
    path = result.save(tmp_path / "result.qp01")
    restored = RandomizationResult.load(path)
    assert restored.trials == result.trials and restored.summary == result.summary
    assert restored.design == result.design
    assert restored.configuration_sha256 == result.configuration_sha256
    assert restored.execution_sha256 == result.execution_sha256
    assert restored.results_sha256 == result.results_sha256
    np.testing.assert_array_equal(restored.data.returns, result.data.returns)
    np.testing.assert_array_equal(restored.data.timestamps, result.data.timestamps)
    assert restored.data.input_sha256 == result.data.input_sha256
    with pytest.raises(FileExistsError):
        restored.save(path)


def test_cancelled_and_failed_inventory_is_persistable_without_an_inferential_p_value(tmp_path):
    event = threading.Event()
    event.set()
    cancelled = StrategyRandomizationRunner(make_data(), LaggedSignReturnStrategy(), RandomizationConfig(trials=3)).run(cancel_event=event)
    restored_cancelled = RandomizationResult.load(cancelled.save(tmp_path / "cancelled.qp01"))
    assert restored_cancelled.trials == cancelled.trials and restored_cancelled.summary["p_value"] is None
    incomplete = run(make_data((1e308, 1e308, 1e308)), trials=3)
    assert all(t.status == "failed" for t in incomplete.trials)
    assert all(t.error_type == "FloatingPointError" for t in incomplete.trials)
    assert incomplete.summary["p_value"] is None
    restored = RandomizationResult.load(incomplete.save(tmp_path / "failed.qp01"))
    assert restored.trials == incomplete.trials and restored.summary["p_value"] is None


@pytest.mark.parametrize("field,value", [("p_value", 0.), ("completed", 999), ("p_value", True)])
def test_modified_summary_is_rejected_even_with_a_valid_payload_checksum(result, tmp_path, field, value):
    source = result.save(tmp_path / "source.qp01")
    target = tmp_path / "corrupt.qp01"
    rewrite(source, target, lambda m, _: m["payload"]["summary"].__setitem__(field, value))
    with pytest.raises(RandomizationResultError, match="reconcile"):
        RandomizationResult.load(target)


@pytest.mark.parametrize("mutation", ["seed", "id", "drop", "nonfinite", "unknown", "format", "version"])
def test_trial_inventory_and_format_corruption_fail_closed(result, tmp_path, mutation):
    source = result.save(tmp_path / "source.qp01")
    target = tmp_path / "corrupt.qp01"

    def mutate(manifest, files):
        payload = manifest["payload"]
        if mutation == "seed":
            payload["trials"][0]["seed"] += 1
        elif mutation == "id":
            payload["trials"][0]["trial_id"] = False
        elif mutation == "drop":
            payload["trials"].pop()
        elif mutation == "nonfinite":
            payload["trials"][0]["statistic"] = None
        elif mutation == "unknown":
            payload["unknown"] = "ignored?"
        elif mutation == "format":
            manifest["format"] = "other"
        else:
            manifest["version"] = True

    rewrite(source, target, mutate)
    with pytest.raises(RandomizationResultError):
        RandomizationResult.load(target)


@pytest.mark.parametrize("mutation", ["array-byte", "header", "missing", "extra", "compression", "duplicate-json"])
def test_arrays_archive_members_and_json_are_checked_before_loading(result, tmp_path, mutation):
    source = result.save(tmp_path / "source.qp01")
    with zipfile.ZipFile(source) as archive:
        files = {name: archive.read(name) for name in archive.namelist()}
    target = tmp_path / "corrupt.qp01"
    if mutation == "array-byte":
        files["returns.npy"] = files["returns.npy"][:-1] + bytes([files["returns.npy"][-1] ^ 1])
    elif mutation == "header":
        stream = io.BytesIO()
        np.save(stream, np.array([object()], dtype=object), allow_pickle=True)
        files["returns.npy"] = stream.getvalue()
    elif mutation == "missing":
        files.pop("eligible.npy")
    elif mutation == "extra":
        files["../escape"] = b"x"
    elif mutation == "duplicate-json":
        files["manifest.json"] = b'{"format":"duplicate",' + files["manifest.json"][1:]
    compression = zipfile.ZIP_DEFLATED if mutation == "compression" else zipfile.ZIP_STORED
    with zipfile.ZipFile(target, "w", compression=compression) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    with pytest.raises(RandomizationResultError):
        RandomizationResult.load(target)


def test_atomic_publish_failure_keeps_destination_absent_and_cleans_temporary_file(result, tmp_path, monkeypatch):
    import gambit.randomization_io as module

    def fail(*args):
        raise OSError("injected publication failure")

    monkeypatch.setattr(module.os, "link", fail)
    with pytest.raises(OSError, match="injected"):
        result.save(tmp_path / "absent.qp01")
    assert not list(tmp_path.iterdir())


def test_forged_huge_array_header_is_rejected_even_with_updated_file_and_payload_hashes(result, tmp_path):
    source = result.save(tmp_path / "source.qp01")
    target = tmp_path / "huge.qp01"

    def mutate(manifest, files):
        header = b"{'descr': '<f8', 'fortran_order': False, 'shape': (1000000000000, 1), }\n"
        content = np.lib.format.magic(1, 0) + len(header).to_bytes(2, "little") + header
        files["returns.npy"] = content
        meta = manifest["payload"]["arrays"]["returns"]
        meta.update(bytes=len(content), sha256=hashlib.sha256(content).hexdigest())

    rewrite(source, target, mutate)
    with pytest.raises(RandomizationResultError, match="header"):
        RandomizationResult.load(target)


def test_saved_input_mutation_and_invalid_trial_status_cannot_be_published(result, tmp_path):
    with pytest.raises(ValueError):
        replace(result, trials=(replace(result.trials[0], status="unknown"), *result.trials[1:]))
    clone = RandomizationResult.load(result.save(tmp_path / "source.qp01"))
    clone.data._arrays["returns"].flags.writeable = True
    clone.data._arrays["returns"][0, 0] = .5
    with pytest.raises(ValueError, match="identity"):
        clone.save(tmp_path / "mutated.qp01")
    assert not (tmp_path / "mutated.qp01").exists()
