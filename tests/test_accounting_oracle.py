from __future__ import annotations

from collections import deque
from types import SimpleNamespace

import numpy as np
import pytest
from gambit.compute_pnl import calc_trade_pnl

from gambit.account import Account, df_roundtrip_trade
from gambit.contract_pnl import ContractPNL
from gambit.pq_types import Contract, ContractGroup, MarketOrder, Trade


def fifo_ledger_oracle(
    open_lots: list[tuple[int, float]], trades: list[tuple[int, float]], multiplier: float
) -> tuple[np.ndarray, np.ndarray, float]:
    """Small, independent FIFO ledger used only to verify the native engine."""
    positions = deque((qty, price) for qty, price in open_lots if qty)
    realized = 0.0

    for trade_qty, trade_price in trades:
        remaining = trade_qty
        while remaining and positions and np.sign(positions[0][0]) != np.sign(remaining):
            position_qty, position_price = positions.popleft()
            matched = min(abs(position_qty), abs(remaining))
            realized += matched * np.sign(position_qty) * (trade_price - position_price) * multiplier

            position_qty -= int(np.sign(position_qty)) * matched
            remaining -= int(np.sign(remaining)) * matched
            if position_qty:
                positions.appendleft((position_qty, position_price))

        if remaining:
            positions.append((remaining, trade_price))

    quantities = np.asarray([qty for qty, _ in positions], dtype=int)
    prices = np.asarray([price for _, price in positions], dtype=float)
    return quantities, prices, realized


def test_native_pnl_matches_independent_fifo_oracle() -> None:
    rng = np.random.default_rng(20260827)

    for _ in range(250):
        initial_side = int(rng.choice([-1, 1]))
        open_lots = [
            (initial_side * int(rng.integers(1, 20)), float(rng.uniform(25, 250)))
            for _ in range(int(rng.integers(0, 8)))
        ]
        trades = [
            (int(rng.choice([-1, 1])) * int(rng.integers(1, 25)), float(rng.uniform(25, 250)))
            for _ in range(int(rng.integers(1, 30)))
        ]
        multiplier = float(rng.choice([1, 10, 50, 100]))

        expected_qtys, expected_prices, expected_realized = fifo_ledger_oracle(open_lots, trades, multiplier)
        actual_qtys, actual_prices, actual_realized = calc_trade_pnl(
            np.asarray([qty for qty, _ in open_lots], dtype=int),
            np.asarray([price for _, price in open_lots], dtype=float),
            np.asarray([qty for qty, _ in trades], dtype=int),
            np.asarray([price for _, price in trades], dtype=float),
            multiplier,
        )

        assert np.array_equal(actual_qtys, expected_qtys)
        assert np.allclose(actual_prices, expected_prices)
        assert np.isclose(actual_realized, expected_realized)


def test_golden_account_scenario_reconciles_equity_and_pnl() -> None:
    group = ContractGroup.get("golden-account")
    contract = Contract.create("GOLDEN", group)
    timestamps = np.array(["2024-01-02T09:30", "2024-01-02T10:30", "2024-01-02T15:00"], dtype="datetime64[ns]")
    context = SimpleNamespace(prices=np.array([100.0, 110.0, 90.0]))

    def mark_price(_contract, _timestamps, index, strategy_context):
        return strategy_context.prices[index]

    account = Account([group], timestamps, mark_price, context, starting_equity=1_000.0)
    fills = [(10, 100.0, 2.0, 1.0), (-4, 110.0, 1.0, 0.5), (-6, 90.0, 1.5, 0.75)]
    trades = [
        Trade(
            contract,
            MarketOrder(contract=contract, timestamp=timestamp, qty=qty),
            timestamp,
            qty,
            price,
            fee,
            commission,
        )
        for timestamp, (qty, price, fee, commission) in zip(timestamps, fills)
    ]

    account.add_trades(trades)
    account.calc(timestamps[-1])

    pnl = account.symbol_pnls[contract.symbol].df()
    assert pnl["position"].to_list() == [10, 6, 0]
    assert np.allclose(pnl["realized"].to_numpy(), [0.0, 40.0, -20.0])
    assert np.allclose(pnl["unrealized"].to_numpy(), [0.0, 60.0, 0.0])
    assert np.allclose(pnl["commission"].to_numpy(), [1.0, 1.5, 2.25])
    assert np.allclose(pnl["fee"].to_numpy(), [2.0, 3.0, 4.5])
    assert np.allclose(pnl["net_pnl"].to_numpy(), [-3.0, 95.5, -26.75])
    assert np.isclose(account.equity(timestamps[-1]), 973.25)
    assert np.isclose(account.equity(timestamps[-1]) - account.starting_equity, pnl["net_pnl"][-1])

    original_state = [(trade.qty, trade.commission, vars(trade.properties).copy()) for trade in trades]
    early_roundtrips = account.roundtrip_trades(end_date=timestamps[1])
    repeated_roundtrips = account.roundtrip_trades(end_date=timestamps[1])
    completed = [trade for trade in early_roundtrips if not np.isnat(trade.exit_timestamp)]
    assert len(completed) == 1
    assert completed[0].exit_timestamp == timestamps[1]
    assert [(trade.qty, trade.commission, vars(trade.properties).copy()) for trade in trades] == original_state
    assert df_roundtrip_trade(early_roundtrips).equals(df_roundtrip_trade(repeated_roundtrips))


@pytest.mark.parametrize("unit", ["m", "s", "ms", "ns"])
def test_timestamp_groups_reconcile_independent_fifo_prefixes(unit) -> None:
    group = ContractGroup.get("timestamp-prefixes")
    contracts = [Contract.create("GROUP-A", group, multiplier=10), Contract.create("GROUP-B", group, multiplier=5)]
    timestamps = np.array(["2026-01-05T09:30", "2026-01-05T09:31", "2026-01-05T09:32"], dtype=f"datetime64[{unit}]")
    marks = {"GROUP-A": [115.0, 125.0, 140.0], "GROUP-B": [200.0, 205.0, 210.0]}
    account = Account([group], timestamps, lambda contract, _ts, i, _ctx: marks[contract.symbol][i],
                      SimpleNamespace(), starting_equity=10_000.0)
    # Equal instants deliberately use different units. Their scalar hashes need
    # not agree, so a dictionary keyed by raw timestamps is insufficient.
    terms = [
        (0, 0, "m", 2, 100.0, .5, .2),
        (1, 0, "s", -3, 200.0, 1.0, .3),
        (0, 0, "ns", 3, 110.0, -.1, .1),
        (1, 1, "us", 1, 190.0, .2, 0.0),
        (0, 1, "s", -4, 120.0, .3, .2),
        (0, 1, "ms", 1, 130.0, 0.0, .1),
        (1, 2, "s", 2, 210.0, .4, .2),
        (0, 2, "m", -2, 140.0, .6, .3),
    ]
    trades = []
    for symbol_index, time_index, fill_unit, qty, price, fee, commission in terms:
        contract = contracts[symbol_index]
        timestamp = timestamps[time_index].astype(f"datetime64[{fill_unit}]")
        trades.append(Trade(contract, MarketOrder(contract=contract, timestamp=timestamp, qty=qty),
                            timestamp, qty, price, fee, commission))
    # Public admission must sort timestamps while preserving equal-time FIFO.
    submitted = [trades[i] for i in [6, 4, 0, 1, 2, 5, 3, 7]]
    account.add_trades(submitted)
    expected_order = sorted(submitted, key=lambda trade: trade.timestamp)
    assert [(t.contract.symbol, t.timestamp, t.qty, t.price) for t in account.trades()] == [
        (t.contract.symbol, t.timestamp, t.qty, t.price) for t in expected_order
    ]

    for contract in contracts:
        ledger = account.symbol_pnls[contract.symbol]
        symbol_trades = [t for t in expected_order if t.contract is contract]
        common_dtype = np.asarray([t.timestamp for t in symbol_trades]).dtype
        assert all(key.dtype == common_dtype for key in ledger._trade_pnl)
        for i, timestamp in enumerate(timestamps):
            prefix = [t for t in symbol_trades if t.timestamp <= timestamp]
            quantities, prices, realized = fifo_ledger_oracle([], [(t.qty, t.price) for t in prefix], contract.multiplier)
            mark = marks[contract.symbol][i]
            unrealized = sum(int(q) * (mark - float(p)) * contract.multiplier for q, p in zip(quantities, prices))
            fee = sum(t.fee for t in prefix)
            commission = sum(t.commission for t in prefix)
            actual = ledger.pnl(timestamp.astype(common_dtype))
            assert actual[0] == sum(t.qty for t in prefix)
            assert np.allclose(actual[2:], [realized, unrealized, fee, commission, realized + unrealized - fee - commission])
        assert np.array_equal(ledger.open_qtys, quantities)
        assert np.array_equal(ledger.open_prices, prices)
    assert account.equity(timestamps[-1]) == pytest.approx(10_945.7)


def test_repeated_timestamp_across_admissions_preserves_fifo_and_costs() -> None:
    group = ContractGroup.get("repeated-admission")
    contract = Contract.create("REPEATED", group, multiplier=10)
    timestamps = np.array(["2026-01-05T09:30", "2026-01-05T09:31"], dtype="datetime64[ns]")
    account = Account([group], timestamps, lambda *_: 130.0, SimpleNamespace())

    def fill(qty, price):
        return Trade(contract, MarketOrder(contract=contract, timestamp=timestamps[0], qty=qty),
                     timestamps[0], qty, price, .5, .25)

    account.add_trades([fill(2, 100.0), fill(3, 110.0)])
    account.equity(timestamps[1])  # Populate the suffix cache before replacement.
    account.add_trades([fill(-4, 120.0), fill(1, 130.0)])
    ledger = account.symbol_pnls[contract.symbol]
    assert list(ledger._trade_pnl) == [timestamps[0]]
    assert list(ledger.open_qtys) == [1, 1]
    assert list(ledger.open_prices) == [110.0, 130.0]
    assert ledger.pnl(timestamps[1])[2:] == pytest.approx((600.0, 200.0, 2.0, 1.0, 797.0))
    before = account.df_account_pnl()
    account.add_trades([])
    assert account.df_account_pnl().equals(before)
    account.add_trades([Trade(contract, MarketOrder(contract=contract, timestamp=timestamps[1], qty=1),
                             timestamps[1], 1, 130.0)])
    with pytest.raises(ValueError, match="non-decreasing timestamps"):
        account.add_trades([fill(1, 100.0)])
    assert account.trade_count == 5


@pytest.mark.parametrize("error", [RuntimeError, KeyboardInterrupt, OverflowError])
def test_timestamp_group_failure_restores_all_account_state(error) -> None:
    group = ContractGroup.get("group-rollback")
    first, second, new = [Contract.create(symbol, group) for symbol in ["ROLL-A", "ROLL-B", "ROLL-C"]]
    timestamps = np.array(["2026-01-05T09:30", "2026-01-05T09:31", "2026-01-05T09:32"], dtype="datetime64[ns]")
    failing = False
    visited = []

    def price(contract, _ts, i, _ctx):
        visited.append((contract.symbol, i))
        if failing and contract is second and i == 2:
            if error is OverflowError:
                return 1e308  # Finite input; quantity times mark must overflow.
            raise error("late timestamp failure")
        return 110.0

    def fill(contract, index, qty=1):
        return Trade(contract, MarketOrder(contract=contract, timestamp=timestamps[index], qty=qty),
                     timestamps[index], qty, 100.0, .5, .25)

    account = Account([group], timestamps, price, SimpleNamespace())
    account.add_trades([fill(first, 0), fill(second, 0)])
    before_frame = account.df_account_pnl()
    before = account._snapshot_trade_state(account.symbols())
    failing = True
    with pytest.raises(error):
        account.add_trades([fill(first, 1), fill(new, 1), fill(second, 1, 2),
                            fill(first, 2), fill(second, 2)])
    assert (first.symbol, 2) in visited and (new.symbol, 1) in visited
    assert account.contracts == before.contracts
    assert account.symbol_pnls == before.symbol_pnls
    assert dict(account.symbol_pnls_by_contract_group) == before.group_pnls
    assert account._trades == before.trades
    assert dict(account._trades_for_date) == before.trades_for_date
    assert account._pnl == before.pnl
    for symbol, state in before.contract_states.items():
        actual = account.symbol_pnls[symbol]._snapshot_state()
        assert actual.trade_pnl == state.trade_pnl
        assert actual.net_pnl == state.net_pnl
        assert np.array_equal(actual.open_qtys, state.open_qtys)
        assert np.array_equal(actual.open_prices, state.open_prices)
        assert actual.first_trade_timestamp == state.first_trade_timestamp
        assert np.isnan(actual.final_pnl) and np.isnan(state.final_pnl)
        assert actual.new_trades_added == state.new_trades_added
    failing = False
    assert account.df_account_pnl().equals(before_frame)
    account.add_trades([fill(first, 1), fill(new, 1), fill(second, 1)])
    assert account.trade_count == 5  # The restored account remains usable.


@pytest.mark.parametrize("count", [32, 64])
def test_unique_timestamp_grouping_reads_timestamps_linearly(count) -> None:
    class CountingTrade(Trade):
        timestamp_reads = 0

        def __getattribute__(self, name):
            if name == "timestamp":
                type(self).timestamp_reads += 1
            return super().__getattribute__(name)

    contract = Contract.create("LINEAR")
    timestamps = np.datetime64("2026-01-05T09:30", "ns") + np.arange(count) * np.timedelta64(1, "s")
    ledger = ContractPNL(contract, timestamps, lambda *_: 100.0, SimpleNamespace())
    trades = [CountingTrade(contract, MarketOrder(contract=contract, timestamp=timestamp, qty=1),
                            timestamp, 1, 100.0) for timestamp in timestamps]
    CountingTrade.timestamp_reads = 0
    ledger._add_trades(trades)
    assert CountingTrade.timestamp_reads <= 4 * count
    assert ledger.pnl(timestamps[-1])[0] == count
