"""Independent closed-testing and tiny-path references for QP-02."""

from __future__ import annotations

import itertools
import math
import random
import threading
from dataclasses import replace

import numpy as np
import pytest

from gambit.family_randomization import (
    FamilyRandomizationResult,
    FamilyResearchContext,
    StrategyFamilyCandidate,
    StrategyFamilyRandomizationRunner,
    holm_adjusted_pvalues,
)
from gambit.randomization import RandomizationConfig
from gambit.research_workers import ResearchExecutionLimits
from test_randomization import make_data
from test_randomization import run as run_single

pytestmark = [pytest.mark.acceptance, pytest.mark.integration]


def context():
    return FamilyResearchContext("a"*64, "untouched-final-period", "2027-01-01")


def candidates():
    return (StrategyFamilyCandidate("momentum", cost_bps=0),
            StrategyFamilyCandidate("contrarian", direction=-1, cost_bps=0),
            StrategyFamilyCandidate("lag2", lag=2, cost_bps=0))


def run_family(*, data=None, members=None, trials=None, workers=1, seed=42, **kwargs):
    return StrategyFamilyRandomizationRunner(data or make_data(), members or candidates(), context(),
                                            RandomizationConfig(trials=trials, workers=workers, seed=seed, **kwargs)).run()


def independent_statistic(path, candidate):
    previous, total = 0., 0.
    for i, value in enumerate(path):
        old = path[i-candidate.lag] if i >= candidate.lag else 0.
        position = candidate.direction * (1. if old > 0 else -1. if old < 0 else 0.)
        total += position*value - abs(position-previous)*candidate.cost_bps/10000
        previous = position
    total -= abs(previous)*candidate.cost_bps/10000
    return total/len(path)


def closed_bonferroni(pvalues):
    # Independent definition: closed testing over all nonempty intersections.
    result = {}
    for name in pvalues:
        levels = []
        for size in range(1, len(pvalues)+1):
            for subset in itertools.combinations(pvalues, size):
                if name in subset:
                    levels.append(min(1., size*min(pvalues[item] for item in subset)))
        result[name] = max(levels)
    return result


@pytest.mark.parametrize("values", [(.01, .04, .03, .2), (0., .01, .01, 1.), (.5, .5, .5), (1.,), (0.,)])
def test_holm_matches_independent_closed_testing_and_monotone_reference(values):
    raw = {str(i): p for i, p in enumerate(values)}
    adjusted = holm_adjusted_pvalues(raw)
    assert adjusted == closed_bonferroni(raw)
    ordered = sorted(raw, key=raw.get)
    assert all(adjusted[n] >= raw[n] for n in raw)
    assert [adjusted[n] for n in ordered] == sorted(adjusted.values())
    assert holm_adjusted_pvalues(dict(reversed(list(raw.items())))) == adjusted


def test_holm_optional_independent_statsmodels_reference():
    multipletests = pytest.importorskip("statsmodels.stats.multitest").multipletests
    pvalues = [.001, .02, .02, .4, 1.]
    actual = holm_adjusted_pvalues({str(i): p for i, p in enumerate(pvalues)})
    np.testing.assert_allclose(list(actual.values()), multipletests(pvalues, method="holm")[1], rtol=0, atol=0)


def test_enumerated_exchangeable_null_has_at_most_declared_familywise_error():
    members = candidates()
    matrix = [[independent_statistic(p, c) for c in members] for p in itertools.permutations((.1, .2, -.1))]
    adjusted = []
    for observed in matrix:
        raw = {c.candidate_id: sum(row[j] >= observed[j] for row in matrix)/len(matrix) for j, c in enumerate(members)}
        adjusted.append(holm_adjusted_pvalues(raw))
    for alpha in (1/6, 1/3, .5, 2/3):
        assert sum(any(p <= alpha for p in row.values()) for row in adjusted)/len(matrix) <= alpha


@pytest.mark.parametrize("bad", [{}, {"a": None}, {"a": float("nan")}, {"a": True}, {"a": -.1}, {"a": 1.1}, {"": .1}])
def test_holm_rejects_missing_nonfinite_or_invalid_members(bad):
    with pytest.raises(ValueError):
        holm_adjusted_pvalues(bad)


def test_exact_family_reruns_all_rules_on_actual_shared_permutations_and_costs():
    members = tuple(replace(c, cost_bps=100.) for c in candidates())
    result = run_family(members=members)
    expected = {c.candidate_id: [independent_statistic(p, c) for p in itertools.permutations((.1, .2, -.1))] for c in members}
    raw = {}
    for name, statistics in expected.items():
        actual = [next(o.statistic for o in t.outcomes if o.candidate_id == name) for t in result.trials]
        np.testing.assert_allclose(actual, statistics, rtol=0, atol=1e-16)
        raw[name] = sum(value >= statistics[0] for value in statistics)/len(statistics)
        assert result.summary["members"][name]["raw_p_value"] == raw[name]
    assert {n: m["adjusted_p_value"] for n, m in result.summary["members"].items()} == closed_bonferroni(raw)
    assert result.summary["selected_candidate"] == "momentum"
    assert len({t.path_sha256 for t in result.trials}) == 6
    assert all(len(t.outcomes) == 3 for t in result.trials)


def test_single_member_exact_reduces_to_qp01_and_own_marginal():
    result = run_family(members=(StrategyFamilyCandidate("only", cost_bps=0),))
    single = run_single()
    member = result.summary["members"]["only"]
    assert member["raw_p_value"] == member["adjusted_p_value"] == single.summary["p_value"] == 1/3
    np.testing.assert_allclose([t.outcomes[0].statistic for t in result.trials], [t.statistic for t in single.trials], atol=0, rtol=0)


def test_constant_ties_and_duplicate_models_retain_the_complete_family():
    members = (StrategyFamilyCandidate("b", lag=64), StrategyFamilyCandidate("a", lag=64))
    result = run_family(members=members)
    assert result.summary["selected_candidate"] == "a"
    assert result.summary["family_size"] == 2
    assert all(m["raw_p_value"] == m["adjusted_p_value"] == 1. for m in result.summary["members"].values())


def test_member_order_worker_count_family_extension_and_seed_prefix_invariance():
    base = candidates()[:2]
    first = run_family(members=base, trials=7)
    parallel = run_family(members=tuple(reversed(base)), trials=7, workers=2)
    extended = run_family(trials=11)
    assert first.trials == parallel.trials
    assert first.results_sha256 == parallel.results_sha256
    assert first.configuration_sha256 != parallel.configuration_sha256
    assert first.execution_sha256 != parallel.execution_sha256
    for before, after in zip(first.trials, extended.trials):
        assert (before.seed, before.path_sha256, before.permutation_sha256) == (after.seed, after.path_sha256, after.permutation_sha256)
        assert before.outcomes == tuple(o for o in after.outcomes if o.candidate_id != "lag2")
    same_budget = run_family(trials=7)
    for name, member in first.summary["members"].items():
        assert same_budget.summary["members"][name]["raw_p_value"] == member["raw_p_value"]
        assert same_budget.summary["members"][name]["adjusted_p_value"] >= member["adjusted_p_value"]


def test_seeded_mc_matches_independent_synchronized_paths_plus_one_and_simultaneous_bounds():
    result = run_family(trials=19)
    path = np.array([.1, .2, -.1])
    for t in result.trials:
        permuted = path if t.trial_id == 0 else np.random.Generator(np.random.PCG64(t.seed)).permutation(path)
        for outcome in t.outcomes:
            c = next(c for c in result.candidates if c.candidate_id == outcome.candidate_id)
            assert outcome.statistic == pytest.approx(independent_statistic(permuted, c), abs=1e-16)
    for index, name in enumerate(c.candidate_id for c in result.candidates):
        member = result.summary["members"][name]
        exceedances = sum(t.outcomes[index].statistic >= result.trials[0].outcomes[index].statistic for t in result.trials[1:])
        assert member["raw_p_value"] == (1+exceedances)/20
        radius = math.sqrt(math.log(40*3)/38)
        assert member["simultaneous_tail_bound_95"] == [max(0., exceedances/19-radius), min(1., exceedances/19+radius)]


def test_global_random_state_is_untouched():
    python_state, numpy_state = random.getstate(), np.random.get_state()
    run_family(trials=3)
    assert random.getstate() == python_state
    actual = np.random.get_state()
    assert actual[0] == numpy_state[0] and actual[2:] == numpy_state[2:]
    np.testing.assert_array_equal(actual[1], numpy_state[1])


def test_lags_reset_inside_product_blocks_and_ineligible_assets_stay_flat():
    data = make_data((.1, .2, -.1, -.2), blocks=("a", "a", "b", "b"))
    result = run_family(data=data, members=(StrategyFamilyCandidate("two", lag=2),))
    assert len(result.trials) == 4 and all(t.outcomes[0].statistic == 0 for t in result.trials)
    returns = np.array([[.1, .5], [.2, .8], [-.1, -.9]])
    mask = np.tile([True, False], (3, 1))
    two = run_family(data=make_data(returns, eligible=mask), members=(StrategyFamilyCandidate("one", cost_bps=0),))
    np.testing.assert_allclose([t.outcomes[0].statistic for t in two.trials],
                               [independent_statistic(p, StrategyFamilyCandidate("r", cost_bps=0))/2
                                for p in itertools.permutations((.1, .2, -.1))], atol=1e-16)


def test_failed_candidates_are_not_removed_and_all_family_inference_is_suppressed():
    result = run_family(data=make_data((1e308, 1e308, 1e308)),
                        members=(StrategyFamilyCandidate("overflow"), StrategyFamilyCandidate("flat", lag=64)))
    assert result.summary["status"] == "incomplete" and result.summary["selected_candidate"] is None
    assert len(result.trials) == 6
    assert all(t.outcomes[0].status == "completed" and t.outcomes[1].status == "failed" for t in result.trials)
    assert all(m["raw_p_value"] is None and m["adjusted_p_value"] is None for m in result.summary["members"].values())


def test_precancelled_inventory_keeps_every_trial_and_candidate():
    event = threading.Event()
    event.set()
    result = StrategyFamilyRandomizationRunner(make_data(), candidates(), context(), RandomizationConfig(trials=4)).run(cancel_event=event)
    assert len(result.trials) == 5 and all(len(t.outcomes) == 3 for t in result.trials)
    assert all(o.status == "not_run" for t in result.trials for o in t.outcomes)
    assert result.summary["status"] == "incomplete"


def test_context_boundaries_identity_duplicates_and_execution_budgets_fail_closed():
    with pytest.raises(ValueError, match="heldout"):
        StrategyFamilyRandomizationRunner(make_data(), candidates(), replace(context(), heldout_start="2026-01-03"))
    with pytest.raises(ValueError, match="unique"):
        StrategyFamilyRandomizationRunner(make_data(), (candidates()[0],)*2, context())
    with pytest.raises(ValueError, match="budget"):
        run_family(trials=9999, members=tuple(StrategyFamilyCandidate(str(i)) for i in range(6)))
    with pytest.raises(ValueError, match="memory"):
        run_family(limits=ResearchExecutionLimits(memory_bytes=1024))
    data = make_data()
    data._source_id = "changed"
    with pytest.raises(ValueError, match="identity"):
        run_family(data=data)
    for changes in ({"lag": True}, {"lag": 0}, {"direction": 0}, {"cost_bps": float("nan")}):
        with pytest.raises(ValueError):
            StrategyFamilyCandidate("bad", **changes)


def test_missing_or_reordered_outcomes_and_forged_seeds_fail_validation():
    result = run_family(trials=2)
    for trial in (replace(result.trials[0], outcomes=result.trials[0].outcomes[:-1]),
                  replace(result.trials[0], seed=0), replace(result.trials[0], trial_id=True)):
        with pytest.raises(ValueError):
            replace(result, trials=(trial, *result.trials[1:]))
    with pytest.raises(ValueError):
        replace(result, trials=result.trials[:-1])
    assert isinstance(result, FamilyRandomizationResult)
