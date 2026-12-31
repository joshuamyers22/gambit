"""Non-executable result evidence, malformed artifacts and publication faults."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import zipfile

import polars as pl
import pytest

from gambit.regression_diagnostics import TABLE_NAMES, RegressionDiagnosticResult, _json, _sha
from gambit.regression_diagnostics_io import RegressionDiagnosticResultError
from test_regression_diagnostics import frame, run

pytestmark = pytest.mark.integration


def rewrite(source, target, mutate=None, *, extra=None, compression=zipfile.ZIP_STORED):
    with zipfile.ZipFile(source) as archive:
        contents = {name: archive.read(name) for name in archive.namelist()}
    if mutate:
        envelope = json.loads(contents["manifest.json"])
        mutate(envelope)
        envelope["payload_sha256"] = _sha(_json(envelope["payload"]))
        contents["manifest.json"] = _json(envelope)
    if extra:
        contents.update(extra)
    with zipfile.ZipFile(target, "w", compression=compression) as archive:
        for name, content in contents.items():
            archive.writestr(name, content)


@pytest.mark.parametrize("kind", ["normal", "singular", "missing"])
def test_round_trip_preserves_all_inputs_decisions_tables_and_identities(tmp_path, kind):
    value = frame()
    if kind == "singular":
        value = value.with_columns((2*pl.col("x1")).alias("x2"))
    elif kind == "missing":
        value = value.with_columns(pl.when(pl.col("row_id") == "row-002-0").then(None).otherwise(pl.col("x1")).alias("x1"))
    result = run(value)
    path = result.save(tmp_path/"evidence.qp03")
    loaded = RegressionDiagnosticResult.load(path)
    assert loaded.report == result.report
    assert loaded.data.diagnostic_frame().equals(result.data.diagnostic_frame())
    for name in TABLE_NAMES:
        assert loaded.table(name).equals(result.table(name))
    for name in ("results_sha256", "execution_sha256", "configuration_sha256"):
        assert getattr(loaded, name) == getattr(result, name)
    with pytest.raises(FileExistsError):
        result.save(path)


def test_loading_evidence_does_not_import_statsmodels_or_execute_a_model(tmp_path):
    path = run().save(tmp_path/"no-model.qp03")
    script = """
import sys
class Block:
    def find_spec(self, fullname, *args):
        if fullname.startswith('statsmodels'):
            raise AssertionError('statsmodels imported while loading evidence')
sys.meta_path.insert(0, Block())
from gambit.regression_diagnostics import RegressionDiagnosticResult
r = RegressionDiagnosticResult.load(sys.argv[1])
assert r.report['summary']['training'] == 20
assert not any(n.startswith('statsmodels') for n in sys.modules)
"""
    child = subprocess.run([sys.executable, "-c", script, str(path)], capture_output=True, text=True, timeout=15, env=os.environ.copy())
    assert child.returncode == 0, child.stderr


@pytest.mark.parametrize("mutate", [
    lambda e: e.update(version=2),
    lambda e: e.update(version=True),
    lambda e: e["payload"].update(unknown="field"),
    lambda e: e["payload"]["config"].update(analysis_as_of="2025-01-01"),
    lambda e: e["payload"]["config"].update(analysis_plan_sha256="invalid"),
    lambda e: e["payload"]["report"]["summary"].update(training=True),
    lambda e: e["payload"]["report"].update(training_sha256="0"*64),
    lambda e: e["payload"]["report"].update(fit_sha256="0"*64),
    lambda e: e["payload"]["report"]["model"].update(estimates=[0, 0, 0]),
    lambda e: e["payload"]["tables"]["observations"].update(rows=True),
    lambda e: e["payload"]["tables"]["observations"].update(rows=20001),
    lambda e: e["payload"]["tables"]["observations"].update(bytes=2**40),
    lambda e: e["payload"]["schema"].update(feature_units=[]),
    lambda e: e["payload"]["schema"].update(features=["label"]),
])
def test_semantic_corruption_rejected_with_recomputed_envelope_hash(tmp_path, mutate):
    source = run().save(tmp_path/"source.qp03")
    target = tmp_path/"bad.qp03"
    rewrite(source, target, mutate)
    with pytest.raises(RegressionDiagnosticResultError):
        RegressionDiagnosticResult.load(target)


@pytest.mark.parametrize("kind", ["compressed", "unknown", "duplicate", "duplicate_json", "arrow", "truncated", "symlink"])
def test_container_and_arrow_corruption_are_rejected(tmp_path, kind):
    source = run().save(tmp_path/"source.qp03")
    target = tmp_path/"bad.qp03"
    if kind == "compressed":
        rewrite(source, target, compression=zipfile.ZIP_DEFLATED)
    elif kind == "unknown":
        rewrite(source, target, extra={"../outside": b"bad"})
    elif kind == "duplicate":
        rewrite(source, target)
        with pytest.warns(UserWarning), zipfile.ZipFile(target, "a") as archive:
            archive.writestr("manifest.json", b"{}")
    elif kind == "duplicate_json":
        rewrite(source, target, extra={"manifest.json": b'{"version":1,"version":1}'})
    elif kind == "arrow":
        rewrite(source, target, extra={"observations.arrow": b"invalid Arrow"})
    elif kind == "truncated":
        target.write_bytes(source.read_bytes()[:100])
    else:
        target.symlink_to(source)
    with pytest.raises(RegressionDiagnosticResultError):
        RegressionDiagnosticResult.load(target)


def test_public_snapshots_are_detached_and_private_mutation_fails_before_save(tmp_path):
    result = run()
    copy = result.table("coefficients").with_columns(pl.lit(0.).alias("estimate"))
    assert not copy.equals(result.table("coefficients"))
    result._tables["coefficients"].replace_column(1, pl.Series("estimate", [0.]*3))
    with pytest.raises(ValueError):
        result.save(tmp_path/"mutated.qp03")


def test_interrupted_publication_cleans_temporary_files_and_refuses_partial_result(tmp_path, monkeypatch):
    result = run()
    def fail(*args):
        raise OSError("publication interrupted")
    monkeypatch.setattr("gambit.regression_diagnostics_io.os.link", fail)
    with pytest.raises(OSError, match="interrupted"):
        result.save(tmp_path/"result.qp03")
    assert not list(tmp_path.iterdir())


def test_loader_byte_ceiling_is_enforced_before_decoding(tmp_path, monkeypatch):
    path = run().save(tmp_path/"budget.qp03")
    monkeypatch.setattr("gambit.regression_diagnostics_io.MAX_BUNDLE_BYTES", 100)
    with pytest.raises(RegressionDiagnosticResultError, match="byte budget"):
        RegressionDiagnosticResult.load(path)
