"""Complete-family persistence, corruption and interrupted-publication checks."""

from __future__ import annotations

import hashlib
import json
import threading
import zipfile

import pytest

from gambit.family_randomization import (
    FamilyRandomizationResult,
    StrategyFamilyCandidate,
    StrategyFamilyRandomizationRunner,
)
from gambit.family_randomization_io import FamilyRandomizationResultError
from gambit.randomization import RandomizationConfig, _json, _sha
from test_family_randomization import candidates, context, run_family
from test_randomization import make_data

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


def test_complete_round_trip_retains_family_context_inputs_and_all_identities(tmp_path):
    result = run_family(trials=5)
    path = result.save(tmp_path/"family.qp02")
    loaded = FamilyRandomizationResult.load(path)
    assert loaded.candidates == result.candidates and loaded.context == result.context
    assert loaded.trials == result.trials and loaded.summary == result.summary
    for name in ("design_sha256", "configuration_sha256", "execution_sha256", "results_sha256"):
        assert getattr(loaded, name) == getattr(result, name)
    assert loaded.data.fingerprint() == result.data.fingerprint()
    with pytest.raises(FileExistsError):
        result.save(path)


@pytest.mark.parametrize("kind", ["cancelled", "failed"])
def test_incomplete_runs_remain_rectangular_and_supply_no_adjusted_pvalues_after_reload(tmp_path, kind):
    if kind == "cancelled":
        event = threading.Event()
        event.set()
        result = StrategyFamilyRandomizationRunner(make_data(), candidates(), context(), RandomizationConfig(trials=3)).run(cancel_event=event)
    else:
        result = run_family(data=make_data((1e308,)*3), members=(StrategyFamilyCandidate("overflow"), StrategyFamilyCandidate("flat", lag=64)))
    loaded = FamilyRandomizationResult.load(result.save(tmp_path/"incomplete.qp02"))
    assert loaded.trials == result.trials and loaded.summary["status"] == "incomplete"
    assert all(m["raw_p_value"] is None and m["adjusted_p_value"] is None for m in loaded.summary["members"].values())


@pytest.mark.parametrize("mutate", [
    lambda e: e.update(version=2),
    lambda e: e.update(version=True),
    lambda e: e["payload"]["trials"].pop(),
    lambda e: e["payload"]["trials"][0]["outcomes"].pop(),
    lambda e: e["payload"]["trials"][0].update(seed=0),
    lambda e: e["payload"]["trials"][0]["outcomes"][0].update(statistic=True),
    lambda e: e["payload"]["candidates"].reverse(),
    lambda e: e["payload"]["candidates"][0].update(lag=True),
    lambda e: e["payload"]["summary"].update(family_size=True),
    lambda e: e["payload"]["context"].update(heldout_start="2026-01-02"),
    lambda e: e["payload"]["context"].update(selection_evidence_sha256="invalid"),
    lambda e: e["payload"]["arrays"]["returns"].update(shape=[True, 1]),
    lambda e: e["payload"].update(unknown="field"),
])
def test_semantic_corruption_is_rejected_even_with_recomputed_payload_checksum(tmp_path, mutate):
    source = run_family(trials=2).save(tmp_path/"original.qp02")
    target = tmp_path/"corrupt.qp02"
    rewrite(source, target, mutate)
    with pytest.raises(FamilyRandomizationResultError):
        FamilyRandomizationResult.load(target)


@pytest.mark.parametrize("kind", ["unknown_member", "compressed", "duplicate_member", "duplicate_json", "array", "truncated", "symlink"])
def test_archive_and_numeric_corruption_fail_closed(tmp_path, kind):
    source = run_family(trials=1).save(tmp_path/"source.qp02")
    target = tmp_path/"bad.qp02"
    if kind == "unknown_member":
        rewrite(source, target, extra={"../escape": b"bad"})
    elif kind == "compressed":
        rewrite(source, target, compression=zipfile.ZIP_DEFLATED)
    elif kind == "duplicate_member":
        rewrite(source, target)
        with pytest.warns(UserWarning), zipfile.ZipFile(target, "a") as archive:
            archive.writestr("manifest.json", b"{}")
    elif kind == "duplicate_json":
        rewrite(source, target, extra={"manifest.json": b'{"version":1,"version":1}'})
    elif kind == "array":
        rewrite(source, target, extra={"returns.npy": b"not-an-array"})
    elif kind == "truncated":
        target.write_bytes(source.read_bytes()[:100])
    else:
        target.symlink_to(source)
    with pytest.raises(FamilyRandomizationResultError):
        FamilyRandomizationResult.load(target)


def test_atomic_publication_failure_removes_temporary_and_leaves_no_destination(tmp_path, monkeypatch):
    result = run_family(trials=1)
    def fail_link(*args):
        raise OSError("publication interrupted")
    monkeypatch.setattr("gambit.family_randomization_io.os.link", fail_link)
    with pytest.raises(OSError, match="interrupted"):
        result.save(tmp_path/"result.qp02")
    assert not list(tmp_path.iterdir())


def test_private_input_mutation_is_detected_before_save(tmp_path):
    result = run_family(trials=1)
    result.data._source_id = "mutated"
    with pytest.raises(ValueError, match="identity"):
        result.save(tmp_path/"mutated.qp02")


def test_p16_evidence_reference_is_retained_alongside_unchanged_full_trial_inventory(tmp_path):
    from dataclasses import replace

    from gambit import WalkForwardExperimentResult
    from test_walk_forward import _optimize_with_failure

    experiment = _optimize_with_failure()
    path = experiment.save(tmp_path/"p16-selection")
    manifest = (path/"manifest.json").read_bytes()
    assert experiment[0].trials and experiment[0].failures
    result = run_family(trials=2)
    linked = replace(result, context=replace(result.context, selection_evidence_sha256=hashlib.sha256(manifest).hexdigest()))
    loaded = FamilyRandomizationResult.load(linked.save(tmp_path/"family.qp02"))
    assert loaded.context.selection_evidence_sha256 == hashlib.sha256(manifest).hexdigest()
    assert (path/"manifest.json").read_bytes() == manifest
    assert WalkForwardExperimentResult.load(path) == experiment
