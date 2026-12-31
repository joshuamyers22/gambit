import hashlib
import importlib
import sys
from pathlib import Path

import pytest


@pytest.fixture
def cache(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1] / "benchmarks"))
    return importlib.import_module("cold_file_cache")


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS file-cache controls")
def test_warm_invalidate_cold_and_rewarm_preserves_file(cache, tmp_path):
    path = tmp_path / "source.bin"
    data = bytes(range(256)) * (16 * 1024)
    path.write_bytes(data)
    identity = path.stat()
    expected = hashlib.sha256(data).hexdigest()
    assert hashlib.sha256(path.read_bytes()).hexdigest() == expected
    warm = cache.file_cache(path)
    assert warm["resident_after"] == warm["pages"]
    cold = cache.file_cache(path, invalidate=True)
    assert cold["resident_before"] == cold["pages"]
    assert cold["resident_after"] == 0
    assert hashlib.sha256(path.read_bytes()).hexdigest() == expected
    assert cache.file_cache(path)["resident_after"] == warm["pages"]
    assert (path.stat().st_size, path.stat().st_mtime_ns) == (identity.st_size, identity.st_mtime_ns)


def test_counter_reset_is_rejected(cache):
    with pytest.raises(RuntimeError, match="reset"):
        cache.delta({"Bytes (Read)": 10}, {"Bytes (Read)": 9})


@pytest.mark.parametrize("mode,read_bytes,passed", [("cold", 10000000, True),
                                                  ("cold", 0, False),
                                                  ("warm", 0, True),
                                                  ("warm", 10000000, False)])
def test_cache_claim_requires_matching_physical_io(cache, monkeypatch, mode, read_bytes, passed):
    probe = cache.StorageProbe.__new__(cache.StorageProbe)
    probe.source, probe.mode, probe.entry_id = "unused", mode, 123
    probe.quiet_delta, probe.cache = {}, {}
    probe.before = {"Bytes (Read)": 0, "Bytes (Write)": 0, "Errors (Read)": 0, "Retries (Read)": 0}
    monkeypatch.setattr(cache, "disk_counters", lambda _: dict(probe.before, **{"Bytes (Read)": read_bytes}))
    monkeypatch.setattr(cache, "file_cache", lambda _: {})
    assert probe.finish(10000000, 1)["cache_and_io_gate"] is passed


@pytest.mark.parametrize("field,value", [("Bytes (Write)", 1048577),
                                        ("Errors (Read)", 1), ("Retries (Read)", 1)])
def test_background_writes_and_device_faults_reject_evidence(cache, monkeypatch, field, value):
    probe = cache.StorageProbe.__new__(cache.StorageProbe)
    probe.source, probe.mode, probe.entry_id = "unused", "cold", 123
    probe.quiet_delta, probe.cache = {}, {}
    probe.before = {"Bytes (Read)": 0, "Bytes (Write)": 0, "Errors (Read)": 0, "Retries (Read)": 0}
    after = dict(probe.before, **{"Bytes (Read)": 10000000, field: value})
    monkeypatch.setattr(cache, "disk_counters", lambda _: after)
    monkeypatch.setattr(cache, "file_cache", lambda _: {})
    assert probe.finish(10000000, 1)["cache_and_io_gate"] is False
