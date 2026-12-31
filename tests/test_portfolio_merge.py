"""Sparse portfolio dispatch against an independent event-order reference."""
from __future__ import annotations

import hashlib

import numpy as np
import pytest

from gambit.boundaries import final_timestamp_at_or_before
from gambit.execution_costs import PerUnitCharge
from gambit.portfolio import Portfolio
from gambit.pq_types import Contract, ContractGroup, MarketOrder
from gambit.strategy import Strategy
from gambit.strategy_components import SimpleMarketSimulator

pytestmark = [pytest.mark.integration, pytest.mark.acceptance]


class Grid:
    def __init__(self, timestamps, calls, name):
        self.timestamps, self.calls, self.name = timestamps, calls, name

    def _generate_order_iterations(self, **kwargs):
        self.calls.append(self.name)


def expected_events(strategies, start, end):
    events = []
    for rank, strategy in enumerate(strategies):
        for index, timestamp in enumerate(strategy.timestamps):
            if (np.isnat(start) or timestamp >= start) and (np.isnat(end) or timestamp <= end):
                events.append((timestamp, rank, index))
    return [(strategies[rank], index) for _, rank, index in sorted(events)]


def collect_events(schedule):
    # Allow comparison against the frozen old private dense helper as well.
    if isinstance(schedule, tuple):
        timestamps, iterations = schedule
        return [(strategy, int(indices[i])) for i, timestamp in enumerate(timestamps)
                for strategy, indices in iterations
                if indices[i] < len(strategy.timestamps) and strategy.timestamps[indices[i]] == timestamp]
    return list(schedule)


@pytest.mark.parametrize('layout', ['disjoint', 'overlap', 'aligned', 'mixed', 'single'])
@pytest.mark.parametrize('window', ['all', 'closed', 'between', 'before', 'after'])
def test_streamed_events_match_independent_sort_with_selected_tie_order(layout, window):
    rng = np.random.default_rng(731)
    origin = np.datetime64('1969-12-29', 'ns')
    for _ in range(8):
        count = 1 if layout == 'single' else 7
        calls, strategies = [], []
        for rank in range(count):
            offsets = np.arange(8) if layout == 'aligned' else np.sort(rng.choice(24, size=8, replace=False))
            if layout == 'disjoint':
                offsets = offsets * count + rank
            grid = origin + offsets * np.timedelta64(1, 'D')
            if layout == 'mixed':
                grid = grid.astype(['datetime64[D]', 'datetime64[s]', 'datetime64[ns]'][rank % 3])
            strategies.append(Grid(grid, calls, rank))
        rng.shuffle(strategies)
        bounds = {'all': (np.datetime64('NaT'), np.datetime64('NaT')),
                  'closed': (origin, origin + np.timedelta64(5, 'D')),
                  'between': (origin + np.timedelta64(12, 'h'), origin + np.timedelta64(85, 'h')),
                  'before': (origin - np.timedelta64(2, 'D'), origin - np.timedelta64(1, 'D')),
                  'after': (origin + np.timedelta64(500, 'D'), np.datetime64('NaT'))}
        start, end = bounds[window]
        originals = [s.timestamps.copy() for s in strategies]
        schedule = Portfolio._generate_order_iterations(None, strategies, start, end)
        assert calls == [s.name for s in strategies], 'all preparation must precede iterator consumption'
        assert collect_events(schedule) == expected_events(strategies, start, end)
        assert all(np.array_equal(s.timestamps, original) for s, original in zip(strategies, originals))


def make_portfolio(lag=1, calls=None):
    origin = np.datetime64('2024-01-02T09:30', 'ns')
    portfolio = Portfolio()
    trace = [] if calls is None else calls
    for rank in range(2):
        group = ContractGroup.get(f'merge-{lag}-{rank}')
        contract = Contract.get_or_create(f'MERGE-{lag}-{rank}', group, multiplier=10.)
        grid = origin + (np.arange(9) * 2 + rank % 2) * np.timedelta64(1, 'm')
        def make(rank, contract, group, grid):
            def price(_contract, _timestamps, index, _context):
                return 100. + index + rank * .5
            def signal(_group, timestamps, *_args):
                return np.arange(len(timestamps)) == 1
            def rule(_group, index, timestamps, *_args):
                return [MarketOrder(contract=contract, timestamp=timestamps[index], qty=2)]
            strategy = Strategy(grid, [group], price, trade_lag=lag, run_final_calc=False, log_trades=False)
            strategy.add_signal('entry', signal)
            strategy.add_rule('entry', rule, signal_name='entry')
            strategy.add_market_sim(SimpleMarketSimulator(price, commission=.01, fee_model=PerUnitCharge(.02)))
            strategy.record_input_fingerprint('grid', hashlib.sha256(grid.tobytes()).hexdigest())
            run = strategy._run_iteration
            def observed(index):
                trace.append((strategy.timestamps[index], rank, index))
                run(index)
            strategy._run_iteration = observed
            return strategy
        portfolio.add_strategy(str(rank), make(rank, contract, group, grid))
    return portfolio, trace


@pytest.mark.parametrize('lag', [1, 3])
@pytest.mark.parametrize('window', ['all', 'partial', 'none'])
def test_complete_portfolio_matches_manual_heartbeat_execution_and_final_accounting(lag, window):
    portfolio, trace = make_portfolio(lag)
    reference, reference_trace = make_portfolio(lag)
    strategies = tuple(portfolio.strategies.values())
    refs = tuple(reference.strategies.values())
    start, end = np.datetime64('NaT'), np.datetime64('NaT')
    if window == 'partial':
        end = strategies[0].timestamps[6]
    elif window == 'none':
        start = strategies[0].timestamps[-1] + np.timedelta64(2, 'D')
    portfolio.run(start_date=start, end_date=end)
    for strategy in refs:
        strategy.run_indicators()
        strategy.run_signals()
        strategy._generate_order_iterations(start_date=start, end_date=end)
    for strategy, index in expected_events(refs, start, end):
        strategy._run_iteration(index)
    for strategy in refs:
        final = final_timestamp_at_or_before(strategy.timestamps, end)
        if final is not None:
            strategy.account.calc(final)
    assert trace == reference_trace
    for strategy, expected in zip(strategies, refs):
        actual_frames, expected_frames = strategy._backtest_result(()).frames, expected._backtest_result(()).frames
        assert all(actual_frames[name].equals(expected_frames[name]) for name in actual_frames)
        assert strategy.account.df_account_pnl().equals(expected.account.df_account_pnl())
        assert strategy.account.df_roundtrip_trades().equals(expected.account.df_roundtrip_trades())
        assert strategy.provenance.run_fingerprint == expected.provenance.run_fingerprint
        if window != 'none':
            trade = strategy.trades()[0]
            assert trade.timestamp == strategy.timestamps[1 + lag]
            assert trade.commission == .02 and trade.fee == .04
        assert strategy.account._pnl, 'Portfolio always performs its final calculation, even with run_final_calc=False'


def test_duplicate_selected_names_keep_first_requested_order_at_ties(monkeypatch):
    timestamps = np.array(['2024-01-02', '2024-01-03'], dtype='datetime64[D]')
    portfolio = Portfolio()
    trace = []
    for name in ['a', 'b', 'unselected']:
        strategy = Strategy(timestamps, [ContractGroup.get(f'merge-select-{name}')], lambda *_: 100.)
        monkeypatch.setattr(strategy, '_run_iteration', lambda index, name=name: trace.append((index, name)))
        portfolio.add_strategy(name, strategy)
    portfolio.run_rules(['b', 'a', 'b'])
    assert trace == [(0, 'b'), (0, 'a'), (1, 'b'), (1, 'a')]
    assert not portfolio.strategies['unselected'].account._pnl


@pytest.mark.parametrize('selection', [[], ['missing']])
def test_invalid_selection_fails_before_preparation_or_callbacks(selection, monkeypatch):
    portfolio, trace = make_portfolio()
    monkeypatch.setattr(next(iter(portfolio.strategies.values())), '_generate_order_iterations',
                        lambda **_: pytest.fail('prepared before rejecting selection'))
    with pytest.raises(ValueError):
        portfolio.run_rules(selection)
    assert trace == []


def test_preparation_failure_never_dispatches_or_performs_final_accounting(monkeypatch):
    portfolio, trace = make_portfolio()
    def fail(**_kwargs):
        raise MemoryError('injected preparation failure')
    monkeypatch.setattr(portfolio.strategies['1'], '_generate_order_iterations', fail)
    with pytest.raises(MemoryError, match='injected'):
        portfolio.run()
    assert trace == [] and all(not s.account._pnl for s in portfolio.strategies.values())


def test_dispatch_failure_stops_before_later_equal_timestamp_strategy(monkeypatch):
    grid = np.array(['2024-01-02', '2024-01-03'], dtype='datetime64[D]')
    portfolio = Portfolio()
    trace = []
    for name in ['a', 'b']:
        strategy = Strategy(grid, [ContractGroup.get(f'merge-fail-{name}')], lambda *_: 100.)
        portfolio.add_strategy(name, strategy)
        def run(index, name=name):
            trace.append((name, index))
            if name == 'a':
                raise RuntimeError('injected dispatch failure')
        monkeypatch.setattr(strategy, '_run_iteration', run)
    with pytest.raises(RuntimeError, match='injected'):
        portfolio.run_rules()
    assert trace == [('a', 0)] and all(not s.account._pnl for s in portfolio.strategies.values())
