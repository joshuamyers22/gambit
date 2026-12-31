"""Independent tiny enumerations and causal/identity contracts for QP-01."""

from __future__ import annotations

import itertools
import math
import random
import threading
from dataclasses import replace

import numpy as np
import pytest

from gambit import (
    LaggedSignReturnStrategy,
    RandomizationConfig,
    RandomizationData,
    ResearchExecutionLimits,
    StrategyRandomizationRunner,
)

pytestmark = [pytest.mark.acceptance, pytest.mark.integration]


def make_data(values=(.1, .2, -.1), *, blocks=None, **changes):
    returns = np.array(values, dtype=float)
    if returns.ndim == 1:
        returns = returns[:, None]
    rows, assets = returns.shape
    times = np.datetime64("2026-01-01", "ns") + np.arange(rows) * np.timedelta64(1, "D")
    options = dict(symbols=tuple(f"asset-{i}" for i in range(assets)), blocks=blocks or ("block",)*rows,
                   eligible=np.ones_like(returns, bool), return_available_at=np.repeat(times[:, None], assets, axis=1),
                   eligibility_available_at=np.full(returns.shape, times[0]),
                   block_available_at=np.full(rows, times[0]), source_id="independent-tiny-v1")
    options.update(changes)
    return RandomizationData(times, returns, **options)


def run(data=None, *, trials=None, workers=1, seed=42, cost_bps=0, **changes):
    return StrategyRandomizationRunner(
        data or make_data(), LaggedSignReturnStrategy(cost_bps),
        RandomizationConfig(trials=trials, workers=workers, seed=seed, **changes),
    ).run()


def independent_statistic(values, cost=0.):
    position, total = 0., 0.
    for i in range(len(values)):
        next_position = (1. if values[i-1] > 0 else -1. if values[i-1] < 0 else 0.) if i else 0.
        total += next_position * values[i] - abs(next_position-position)*cost
        position = next_position
    total -= abs(position)*cost
    return total / len(values)


def test_exact_three_row_group_has_hand_computed_p_value_and_no_lost_identity():
    result = run()
    expected = [independent_statistic(values) for values in itertools.permutations((.1, .2, -.1))]
    np.testing.assert_allclose([t.statistic for t in result.trials], expected, rtol=0, atol=1e-16)
    assert result.summary["p_value"] == 2/6
    assert result.summary["exceedances"] == 1
    assert len({t.permutation_sha256 for t in result.trials}) == 6
    assert result.summary["tail_probability_bound_95"] is None


def test_costs_include_entry_flip_and_terminal_liquidation_and_are_rerun():
    data = make_data()
    trace = LaggedSignReturnStrategy(100.).evaluate(data)
    np.testing.assert_allclose(trace["turnover"], [0, 1, 1])
    np.testing.assert_allclose(trace["net_return"], [0, .19, -.11])
    result = run(data, cost_bps=100.)
    expected = [independent_statistic(values, .01) for values in itertools.permutations((.1, .2, -.1))]
    np.testing.assert_allclose([t.statistic for t in result.trials], expected, rtol=0, atol=1e-16)
    assert result.trials[1].statistic != result.trials[0].statistic


def test_repeated_values_retain_group_multiplicity_and_ties():
    result = run(make_data((.1, .1, .1)))
    assert len(result.trials) == 6 and result.summary["p_value"] == 1.
    assert len({t.permutation_sha256 for t in result.trials}) == 6
    assert len({t.path_sha256 for t in result.trials}) == 1


def test_multiple_blocks_form_product_group_and_reset_positions():
    data = make_data((.1, .2, -.1, -.2), blocks=("a", "a", "b", "b"))
    result = run(data)
    assert len(result.trials) == 4
    trace = LaggedSignReturnStrategy(0.).evaluate(data)
    np.testing.assert_allclose(trace["gross_return"], [0, .2, 0, .2])


def test_singleton_exact_group_is_defined_and_bounded_before_enumeration():
    result = run(make_data((.1,)))
    assert len(result.trials) == 1 and result.summary["p_value"] == 1.
    with pytest.raises(ValueError, match="exact permutation group"):
        run(make_data(tuple(.01 for _ in range(100))))


def test_seeded_monte_carlo_matches_independent_group_draws_and_plus_one():
    result = run(trials=19)
    values = np.array([.1, .2, -.1])
    expected = []
    for trial in result.trials:
        path = values if trial.trial_id == 0 else np.random.Generator(np.random.PCG64(trial.seed)).permutation(values)
        expected.append(independent_statistic(path))
    np.testing.assert_allclose([t.statistic for t in result.trials], expected, rtol=0, atol=1e-16)
    exceedances = sum(value >= expected[0] for value in expected[1:])
    assert result.summary["p_value"] == (exceedances+1)/20
    assert result.summary["p_value"] >= 1/20
    low, high = result.summary["tail_probability_bound_95"]
    fraction, radius = exceedances/19, math.sqrt(math.log(40)/38)
    assert low == max(0, fraction-radius) and high == min(1, fraction+radius)


def test_process_count_and_trial_count_do_not_change_existing_trial_seeds_or_values():
    first = run(trials=5, workers=1)
    parallel = run(trials=5, workers=2)
    extended = run(trials=9, workers=1)
    assert first.trials == parallel.trials == extended.trials[:6]
    assert first.results_sha256 == parallel.results_sha256
    assert first.configuration_sha256 != parallel.configuration_sha256
    assert first.execution_sha256 != parallel.execution_sha256
    assert first.design_sha256 != extended.design_sha256


def test_global_rng_states_are_unchanged():
    np.random.seed(123)
    random.seed(456)
    before_np, before_py = np.random.get_state(), random.getstate()
    run(trials=3)
    after = np.random.get_state()
    assert before_np[0] == after[0] and np.array_equal(before_np[1], after[1]) and before_np[2:] == after[2:]
    assert random.getstate() == before_py


def test_cross_asset_permutations_are_synchronized_and_eligibility_preserved():
    data = make_data([[.1, .2], [.2, .4], [-.1, -.2]], eligible=np.array([[True, False]]*3))
    result = run(data)
    expected = [independent_statistic(values)/2 for values in itertools.permutations((.1, .2, -.1))]
    np.testing.assert_allclose([t.statistic for t in result.trials], expected, rtol=0, atol=1e-16)
    all_assets = run(make_data([[.1, .2], [.2, .4], [-.1, -.2]]))
    np.testing.assert_allclose([t.statistic for t in all_assets.trials], np.array(expected)*3, atol=1e-16)


def test_original_strategy_is_prefix_causal_and_input_snapshots_are_owned():
    base = make_data((.1, .2, -.1, .3, -.2))
    changed = make_data((.1, .2, -.1, -.9, 10.))
    strategy = LaggedSignReturnStrategy(1.)
    np.testing.assert_array_equal(strategy.evaluate(base)["net_return"][:3], strategy.evaluate(changed)["net_return"][:3])
    copy = base.returns
    copy[:] = 999
    assert base.returns[0, 0] == .1
    with pytest.raises(AttributeError):
        base.input_sha256 = "0"*64
    base._arrays["returns"].flags.writeable = True
    base._arrays["returns"][0, 0] = 123
    with pytest.raises(ValueError, match="identity changed"):
        run(base, trials=2)


@pytest.mark.parametrize("name", ["return_available_at", "eligibility_available_at", "block_available_at"])
def test_late_availability_fails_before_trials(name):
    dates = np.datetime64("2030-01-01", "ns")
    shape = (3,) if name == "block_available_at" else (3, 1)
    with pytest.raises(ValueError, match="available|unavailable"):
        make_data(**{name: np.full(shape, dates)})


def test_eligibility_and_partition_violations_are_rejected():
    with pytest.raises(ValueError, match="constant"):
        make_data(eligible=np.array([[True], [False], [True]]))
    with pytest.raises(ValueError, match="contiguous"):
        make_data(blocks=("a", "b", "a"))
    with pytest.raises(ValueError, match="finite"):
        make_data((.1, np.nan, .2))
    with pytest.raises(ValueError, match="below -1"):
        make_data((.1, -1.1, .2))


@pytest.mark.parametrize("kwargs", [{"trials": True}, {"trials": 0}, {"trials": 10001}, {"seed": -1},
                                    {"seed": 2**64}, {"workers": 0}, {"workers": True}, {"max_trials": 10001}])
def test_config_has_explicit_finite_bounds(kwargs):
    with pytest.raises((TypeError, ValueError)):
        RandomizationConfig(**kwargs)


def test_cancelled_inventory_includes_all_planned_trials_and_has_no_p_value():
    event = threading.Event()
    event.set()
    runner = StrategyRandomizationRunner(make_data(), LaggedSignReturnStrategy(0.), RandomizationConfig(trials=7))
    result = runner.run(cancel_event=event)
    assert len(result.trials) == 8 and all(t.status == "not_run" for t in result.trials)
    assert result.summary["p_value"] is None and result.summary["status"] == "incomplete"
    with pytest.raises(ValueError, match="inventory"):
        replace(result, trials=result.trials[:-1])


def test_preflight_memory_and_task_limits_reject_without_starting_workers():
    with pytest.raises(ValueError, match="memory budget"):
        run(trials=2, limits=ResearchExecutionLimits(memory_bytes=1024))
    with pytest.raises(ValueError, match="max_tasks"):
        run(trials=3, limits=ResearchExecutionLimits(max_tasks=2))
