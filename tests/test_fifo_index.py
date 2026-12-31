"""Native FIFO parity, signed limits, output ownership and input preservation."""
from __future__ import annotations

from collections import deque

import numpy as np
import pytest
from gambit.compute_pnl import calc_trade_pnl

pytestmark = pytest.mark.native


def oracle(opened, fills, multiplier):
    lots = deque((int(q), float(p)) for q, p in opened if q)
    realized = 0.
    for quantity, price in fills:
        remaining = int(quantity)
        while remaining and lots and (remaining > 0) != (lots[0][0] > 0):
            quantity, entry = lots.popleft()
            matched = min(abs(remaining), abs(quantity))
            side = 1 if quantity > 0 else -1
            realized += side * matched * (price - entry) * multiplier
            quantity -= side * matched
            remaining += side * matched
            if quantity:
                lots.appendleft((quantity, entry))
        if remaining:
            lots.append((remaining, float(price)))
    return list(lots), realized


@pytest.mark.parametrize("initial", [0, 1, 32, 4096])
def test_seeded_fifo_append_offset_cross_zero_matches_independent_ledger(initial):
    rng = np.random.default_rng(20261230)
    for _ in range(30):
        side = int(rng.choice([-1, 1]))
        opened = [(side * int(rng.integers(0, 10)), float(rng.integers(-800, 801)) / 8) for _ in range(initial)]
        fills = [(int(rng.integers(-15, 16)), float(rng.integers(-800, 801)) / 8) for _ in range(35)]
        multiplier = float(rng.choice([.5, 1, 10, 100]))
        expected, realized = oracle(opened, fills, multiplier)
        arrays = (np.asarray([q for q, _ in opened], dtype=int), np.asarray([p for _, p in opened], dtype=float),
                  np.asarray([q for q, _ in fills], dtype=int), np.asarray([p for _, p in fills], dtype=float))
        copies = [array.copy() for array in arrays]
        quantities, prices, actual = calc_trade_pnl(*arrays, multiplier)
        assert quantities.tolist() == [q for q, _ in expected]
        assert prices.tolist() == [p for _, p in expected]
        assert actual == realized
        assert all(np.array_equal(array, before) for array, before in zip(arrays, copies))
        assert quantities.flags.owndata and prices.flags.owndata


@pytest.mark.parametrize("source", ["open", "new"])
def test_minimum_native_quantity_rejected_without_mutation(source):
    minimum = np.iinfo(np.int_).min
    opened = np.array([minimum if source == "open" else 1], dtype=int)
    fills = np.array([minimum if source == "new" else 1], dtype=int)
    before = opened.copy(), fills.copy()
    with pytest.raises(OverflowError, match="cannot be negated"):
        calc_trade_pnl(opened, np.array([100.]), fills, np.array([101.]), 1.)
    assert np.array_equal(opened, before[0]) and np.array_equal(fills, before[1])
    assert calc_trade_pnl(np.array([2]), np.array([100.]), np.array([-1]), np.array([101.]), 1.)[2] == 1.


@pytest.mark.parametrize("quantity,fill", [(np.iinfo(np.int_).max, -1), (np.iinfo(np.int_).min + 1, 1)])
def test_negatable_native_quantity_extremes_remain_supported(quantity, fill):
    quantities, prices, realized = calc_trade_pnl(np.array([quantity], dtype=int), np.array([100.]),
                                                np.array([fill], dtype=int), np.array([99.]), 1.)
    assert quantities.tolist() == [int(quantity) + fill]
    assert prices.tolist() == [100.]
    assert realized == (-1. if quantity > 0 else 1.)


def test_empty_zero_lots_and_complete_offset_own_empty_outputs():
    for opened, fills in [([], []), ([0, 0], [0]), ([2], [-2])]:
        quantities, prices, realized = calc_trade_pnl(np.asarray(opened, dtype=int), np.full(len(opened), 100.),
                                                    np.asarray(fills, dtype=int), np.full(len(fills), 100.), 1.)
        assert quantities.size == prices.size == 0 and realized == 0.
        assert quantities.flags.owndata and prices.flags.owndata
