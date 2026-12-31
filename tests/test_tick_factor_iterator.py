"""Actual direct/original-ring factor state, including sparse and zero IDs."""
from __future__ import annotations

import math

import numpy as np
import pytest

from gambit.factor_cache import TICK_DTYPE, TickFactorProcessor, TickRing

pytestmark = pytest.mark.native


class Reference:
    def __init__(self):
        self.last = {}
        self.count = self.errors = self.latency = 0
        self.expected = None
        self.quantity = self.notional = self.spread = self.mid = self.returns = 0.0

    def process(self, records):
        for row in records:
            sequence = int(row["sequence"])
            self.errors += self.expected is not None and sequence != self.expected
            self.expected = (sequence + 1) % (1 << 64)
            self.count += 1
            price, quantity = float(row["price"]), float(row["quantity"])
            bid, ask = float(row["bid"]), float(row["ask"])
            self.quantity += quantity
            self.notional += price * quantity
            self.spread += ask - bid
            self.mid += (ask + bid) * .5
            self.latency = max(self.latency, int(row["receive_time_ns"]) - int(row["event_time_ns"]))
            instrument = int(row["instrument_id"])
            previous = self.last.get(instrument)
            if previous is not None and previous != 0:
                self.returns += abs(price / previous - 1)
            self.last[instrument] = price

    @property
    def snapshot(self):
        return dict(processed=self.count, sequence_errors=self.errors, instrument_count=len(self.last),
                    total_quantity=self.quantity, total_notional=self.notional,
                    mean_spread=self.spread / self.count if self.count else 0.0,
                    mean_mid=self.mid / self.count if self.count else 0.0,
                    mean_absolute_return=self.returns / self.count if self.count else 0.0,
                    maximum_latency_ns=self.latency)


def assert_snapshot(actual, expected):
    assert actual.keys() == expected.keys()
    for key, value in expected.items():
        if isinstance(value, int) or not math.isfinite(value):
            assert actual[key] == value, key
        else:
            assert actual[key] == pytest.approx(value, rel=1e-12, abs=1e-12), key


def ticks(count):
    records = np.zeros(count, dtype=TICK_DTYPE)
    records["sequence"] = np.arange(count)
    records["event_time_ns"] = np.arange(count) * 100
    records["receive_time_ns"] = records["event_time_ns"] + 10 + np.arange(count) % 8
    return records


def replay(records, api, chunk, *, probe_ids=()):
    if TickFactorProcessor is None or TickRing is None:
        pytest.skip("actual native factor extension required")
    native, reference = TickFactorProcessor(), Reference()
    ring = TickRing(64) if api == "ring" else None

    def feed(batch):
        if ring is None:
            assert native.process_batch(batch) == len(batch)
        else:
            assert ring.push_batch(batch) == len(batch)
            while ring.depth:
                assert ring.process_batch(native, 17) > 0
        reference.process(batch)
        assert_snapshot(native.snapshot, reference.snapshot)

    assert_snapshot(native.snapshot, reference.snapshot)
    for offset in range(0, len(records), chunk):
        feed(records[offset:offset + chunk])
    before_probe = native.snapshot
    for index, instrument in enumerate(probe_ids):
        probe = ticks(1)
        probe["sequence"] = int(records["sequence"][-1]) + index + 1
        probe["instrument_id"] = instrument
        probe["price"] = 200 + index / 16
        probe["quantity"] = 0
        probe["bid"] = probe["price"] - .25
        probe["ask"] = probe["price"] + .25
        feed(probe)  # Observe each instrument's retained price through a return.
    if ring is not None:
        ring.close()
        metrics = ring.metrics
        assert metrics["pushed"] == metrics["popped"] == len(records) + len(probe_ids)
        assert metrics["dropped"] == metrics["depth"] == 0
    return before_probe


@pytest.mark.parametrize("api", ["direct", "ring"])
@pytest.mark.parametrize("chunk", [1, 3, 64])
def test_hand_calculated_new_sparse_zero_price_transitions(api, chunk):
    records = ticks(8)
    records["instrument_id"] = [0, 2**32 - 1, 0, 17, 2**32 - 1, 0, 17, 2**32 - 1]
    records["price"] = [-0.0, 10, 5, -2, 0, 10, -4, 20]
    records["quantity"] = [1, 2, 0, 3, 1, 2, 0, 1]
    records["bid"] = records["price"] - .25
    records["ask"] = records["price"] + .25
    actual = replay(records, api, chunk, probe_ids=[0, 17, 2**32 - 1])
    assert actual == dict(processed=8, sequence_errors=0, instrument_count=3,
                          total_quantity=10.0, total_notional=54.0, mean_spread=.5,
                          mean_mid=4.875, mean_absolute_return=.375, maximum_latency_ns=17)


@pytest.mark.parametrize("api", ["direct", "ring"])
@pytest.mark.parametrize("instruments", [1, 8, 4096])
def test_map_growth_chunked_oracle_and_per_instrument_followup(api, instruments):
    rng = np.random.default_rng(20261230)
    ids = np.arange(instruments, dtype=np.uint32) * np.uint32(104729)
    ids[-1] = np.iinfo(np.uint32).max
    records = ticks(8195)
    records["instrument_id"] = ids[np.arange(len(records)) % instruments]
    records["price"] = rng.integers(-1000, 1001, len(records)) / 8
    records["price"][::31] = 0
    records["quantity"] = rng.integers(0, 100, len(records)) / 8
    records["bid"] = records["price"] - .25
    records["ask"] = records["price"] + .25
    records["sequence"][27] = records["sequence"][26]
    records["sequence"][200] += 3
    actual = replay(records, api, 61, probe_ids=ids)
    assert actual["instrument_count"] == instruments
    assert actual["processed"] == len(records)
    assert actual["sequence_errors"] == 4


@pytest.mark.parametrize("api", ["direct", "ring"])
def test_uint64_sequence_wrap_and_finite_price_overflow_preserve_behavior(api):
    records = ticks(4)
    records["sequence"] = [2**64 - 2, 2**64 - 1, 0, 1]
    records["instrument_id"] = 2**32 - 1
    records["event_time_ns"] = np.iinfo(np.int64).max - 100 + np.arange(4)
    records["receive_time_ns"] = records["event_time_ns"] + 15
    records["price"] = [-0.0, 1e-300, 1e300, 0.0]
    records["quantity"] = 0
    records["bid"] = records["price"]
    records["ask"] = records["price"]
    actual = replay(records, api, 3)
    assert actual["sequence_errors"] == 0
    assert actual["maximum_latency_ns"] == 15
    assert math.isinf(actual["mean_absolute_return"])
    assert actual["total_notional"] == 0
