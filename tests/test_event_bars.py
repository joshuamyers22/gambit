"""Independent hand/Fraction cases and bounded online state contracts."""

from __future__ import annotations

from dataclasses import replace
from fractions import Fraction

import polars as pl
import pytest

from gambit.event_bar_reference import build_event_bars
from gambit.event_bars import (
    INT64_MAX,
    MAX_NOTIONAL,
    TRADE_SCHEMA,
    UINT64_MAX,
    EventBarBatchError,
    EventBarCapacityError,
    EventBarConfig,
    EventBarTrade,
    StreamingEventBarBuilder,
    bars_to_frame,
)

pytestmark = pytest.mark.acceptance


def config(mode="tick_count", threshold=3, **changes):
    return EventBarConfig(mode, threshold, price_scale=100, quantity_scale=10, **changes)


def trades():
    return [EventBarTrade(i, i//2, 100+i, "A" if i % 3 else "B", p, q)
            for i, (p, q) in enumerate(zip([100, 120, 90, 140, 110, 80, 150, 100, 130], [2, 0, 4, 1, 9, 3, 0, 5, 2]))]


def frame(records):
    return pl.DataFrame([[getattr(t, n) for n in TRADE_SCHEMA] for t in records], schema=TRADE_SCHEMA, orient="row")


def builder(cfg=None):
    return StreamingEventBarBuilder(cfg or config(), source_id="owned-tiny-v1", source_sha256="a"*64)


def streamed(records, cfg=None, chunks=1):
    b = builder(cfg)
    result = []
    for start in range(0, len(records), chunks):
        b.push_frame(frame(records[start:start+chunks]))
        result.extend(b.drain())
    b.finish(1000)
    result.extend(b.drain())
    return tuple(result), b.metrics


def test_tick_hand_ohlc_exact_quantity_notional_and_vwap():
    records = [EventBarTrade(i, i, i+10, "A", p, q) for i, (p, q) in enumerate([(100, 2), (120, 3), (90, 1)])]
    bars, metrics = streamed(records)
    assert len(bars) == 1
    bar = bars[0]
    assert (bar.open_ticks, bar.high_ticks, bar.low_ticks, bar.close_ticks) == (100, 120, 90, 90)
    assert (bar.quantity_lots, bar.notional_ticks_lots, bar.tick_count) == (6, 650, 3)
    assert bar.vwap == float(Fraction(650, 6*100))
    assert (bar.open_time_ns, bar.close_time_ns, bar.available_at_ns) == (0, 2, 12)
    assert bar.complete and metrics["completed_ticks"] == 3
    assert bars_to_frame(bars)["notional_ticks_lots"][0] == 650


def test_volume_whole_crossing_trade_overshoot_no_carry_and_large_trade_no_fanout():
    records = [EventBarTrade(i, i, i, "A", 100+i, q) for i, q in enumerate([4, 9, 3, 1000, 2])]
    bars, metrics = streamed(records, config("volume", 10, tail_policy="emit"))
    assert [b.quantity_lots for b in bars] == [13, 1003, 2]
    assert [b.tick_count for b in bars] == [2, 2, 1]
    assert [b.complete for b in bars] == [True, True, False]
    assert bars[-1].available_at_ns == 1000
    assert sum(b.quantity_lots for b in bars) == sum(t.quantity_lots for t in records)
    assert metrics["partial_emitted_volume_lots"] == 2


def test_vwap_rounds_exact_ratio_once_with_fraction_reference():
    records = [EventBarTrade(i, i, i, "A", p, 1) for i, p in enumerate((1, 1, 2))]
    bars, _ = streamed(records)
    assert bars[0].vwap == float(Fraction(4, 3*100))


def test_zero_quantity_tick_bars_have_null_vwap_and_volume_bars_ignore_them():
    records = [EventBarTrade(i, i, i+2, "A", 100+i, 0) for i in range(3)]
    tick, _ = streamed(records)
    assert tick[0].tick_count == 3 and tick[0].vwap is None
    assert bars_to_frame(tick)["vwap"].null_count() == 1
    volume, metrics = streamed(records, config("volume", 3, tail_policy="emit"))
    assert not volume and metrics["ignored_zero_quantity_events"] == 3
    assert metrics["last_sequence"] == 2 and metrics["registered_symbols"] == 1


@pytest.mark.parametrize("mode,threshold", [("tick_count", 1), ("tick_count", 3), ("volume", 5), ("volume", 10)])
@pytest.mark.parametrize("tail", ["drop", "emit"])
def test_independent_batch_reference_equal_time_interleaving_and_chunk_invariance(mode, threshold, tail):
    cfg = config(mode, threshold, tail_policy=tail)
    records = trades()
    expected = build_event_bars(frame(records), cfg, source_id="owned-tiny-v1", source_sha256="a"*64, finish_as_of_ns=1000)
    for chunks in (1, 2, 4, 9):
        result, metrics = streamed(records, cfg, chunks)
        assert result == expected
        assert metrics["accepted_volume_lots"] == (metrics["completed_volume_lots"]+metrics["partial_emitted_volume_lots"]
                                                    +metrics["discarded_tail_volume_lots"]+metrics["open_volume_lots"])
        assert metrics["accepted_events"] == (metrics["completed_ticks"]+metrics["partial_emitted_ticks"]
                                               +metrics["discarded_tail_events"]+metrics["ignored_zero_quantity_events"])


def test_tails_drop_accounting_terminal_availability_and_no_empty_interval_bars():
    b = builder(config(tail_policy="drop"))
    b.push(EventBarTrade(0, 0, 100, "A", 100, 2))
    assert b.drain() == ()
    b.finish(10000)
    assert b.drain() == () and b.metrics["discarded_tail_events"] == 1
    assert b.metrics["discarded_tail_volume_lots"] == 2
    empty = builder(config(tail_policy="emit"))
    empty.finish(0)
    assert not empty.drain()
    with pytest.raises(RuntimeError, match="finalized"):
        empty.push(EventBarTrade(0, 0, 0, "A", 1, 1))
    with pytest.raises(RuntimeError):
        empty.finish(1)


def test_output_backpressure_is_failure_atomic_and_trade_can_be_retried_after_drain():
    b = builder(config(threshold=1, max_pending_bars=1, max_symbols=1))
    first = EventBarTrade(0, 0, 1, "A", 100, 1)
    second = EventBarTrade(1, 1, 2, "A", 200, 2)
    b.push(first)
    before = b.metrics
    with pytest.raises(EventBarCapacityError, match="drain"):
        b.push(second)
    assert b.metrics == before
    assert b.drain()[0].first_sequence == 0
    b.push(second)
    assert b.drain()[0].first_sequence == 1
    assert b.metrics["accepted_events"] == 2


def test_tail_emission_preflights_all_symbols_without_partial_finish():
    cfg = config(threshold=2, tail_policy="emit", max_symbols=2, max_pending_bars=2)
    b = builder(cfg)
    for i, symbol in enumerate(("A", "A", "B", "A")):
        b.push(EventBarTrade(i, i, i+10, symbol, 100, 1))
    before = b.metrics
    with pytest.raises(EventBarCapacityError):
        b.finish(100)
    assert b.metrics == before and not b.metrics["finished"]
    complete = b.drain()
    b.finish(100)
    tails = b.drain()
    assert len(complete) == 1 and len(tails) == 2
    assert [v.available_at_ns for v in tails] == [100, 100]
    assert [v.emission_index for v in (*complete, *tails)] == [0, 1, 2]
    assert [v.last_sequence for v in tails] == [2, 3]


@pytest.mark.parametrize("bad", [
    EventBarTrade(0, 1, 11, "A", 100, 1),
    EventBarTrade(2, -1, 11, "A", 100, 1),
    EventBarTrade(2, 1, 9, "A", 100, 1),
])
def test_duplicate_late_event_and_backward_publication_preserve_accepted_prefix(bad):
    b = builder()
    b.push(EventBarTrade(1, 0, 10, "A", 100, 1))
    before = b.metrics
    with pytest.raises(ValueError):
        b.push(bad)
    assert b.metrics == before


def test_chunk_error_reports_accepted_prefix_and_unconsumed_record():
    records = [EventBarTrade(i, i, i, "A", 100, 1) for i in (0, 1, 1, 3)]
    b = builder()
    with pytest.raises(EventBarBatchError) as error:
        b.push_frame(frame(records))
    assert error.value.accepted_rows == 2 and isinstance(error.value.__cause__, ValueError)
    assert b.metrics["accepted_events"] == 2
    b.push(EventBarTrade(2, 2, 2, "A", 100, 1))
    assert b.drain()[0].tick_count == 3


def test_symbol_churn_is_bounded_including_symbols_without_open_bars():
    b = builder(config(threshold=1, max_symbols=2, max_pending_bars=2))
    for i in range(2):
        b.push(EventBarTrade(i, i, i, str(i), 1, 1))
        b.drain()
    before = b.metrics
    with pytest.raises(EventBarCapacityError, match="registry"):
        b.push(EventBarTrade(2, 2, 2, "third", 1, 1))
    assert b.metrics == before and b.metrics["registered_symbols"] == 2


def test_quantity_and_notional_overflow_leave_state_and_watermarks_unchanged():
    b = builder(config(threshold=10))
    b.push(EventBarTrade(0, 0, 0, "A", 1, UINT64_MAX))
    before = b.metrics
    with pytest.raises(OverflowError):
        b.push(EventBarTrade(1, 1, 1, "A", 1, 1))
    assert b.metrics == before
    n = builder(config(threshold=10))
    n.push(EventBarTrade(0, 0, 0, "A", INT64_MAX, 10**19))
    before = n.metrics
    with pytest.raises(OverflowError):
        n.push(EventBarTrade(1, 1, 1, "A", INT64_MAX, 10**18))
    assert n.metrics == before
    assert MAX_NOTIONAL < INT64_MAX*(10**19+10**18)
    with pytest.raises(OverflowError):
        build_event_bars(frame([EventBarTrade(0, 0, 0, "A", 1, UINT64_MAX), EventBarTrade(1, 1, 1, "A", 1, 1)]),
                         config(threshold=10), source_id="owned", source_sha256="a"*64, finish_as_of_ns=100)


def test_prefix_future_mutation_never_changes_already_published_bars():
    cfg = config(threshold=2)
    original, _ = streamed(trades(), cfg)
    prefix, _ = streamed(trades()[:4], cfg)
    changed = trades()[:4]+[replace(t, price_ticks=99999, quantity_lots=1000) for t in trades()[4:]]
    future, _ = streamed(changed, cfg)
    assert prefix == original[:len(prefix)] == future[:len(prefix)]
    for bar in original:
        contributing = [t for t in trades() if t.symbol == bar.symbol and bar.first_sequence <= t.sequence <= bar.last_sequence]
        assert bar.available_at_ns == max(t.available_at_ns for t in contributing)
        assert bar.available_at_ns >= bar.close_time_ns


def test_bounded_pending_stream_stress_and_immutable_configuration():
    b = builder(config(threshold=5, max_symbols=4, max_pending_bars=16))
    for i in range(10000):
        b.push(EventBarTrade(i, i, i, str(i % 4), 100+i % 9, i % 5))
        if i % 32 == 31:
            b.drain()
    b.finish(10000)
    b.drain()
    assert b.metrics["pending_high_water"] <= 16 and b.metrics["symbols_high_water"] == 4
    assert b.metrics["open_bars"] == 0
    with pytest.raises(AttributeError):
        b.config = config(threshold=99)


def test_invalid_input_config_chunks_and_nanosecond_boundaries_fail_explicitly():
    for changes in ({"sequence": True}, {"price_ticks": 1.5}, {"quantity_lots": -1},
                    {"event_time_ns": -2**63}, {"available_at_ns": -1}, {"symbol": ""}):
        fields = dict(sequence=0, event_time_ns=0, available_at_ns=0, symbol="A", price_ticks=1, quantity_lots=1)
        fields.update(changes)
        with pytest.raises(ValueError):
            EventBarTrade(**fields)
    for changes in ({"threshold": 0}, {"threshold": True}, {"max_symbols": 4097}, {"tail_policy": "split"},
                    {"max_pending_bars": 1, "max_symbols": 2, "tail_policy": "emit"}):
        with pytest.raises(ValueError):
            replace(config(), **changes)
    b = builder(config(max_chunk_rows=1))
    with pytest.raises(ValueError, match="budget"):
        b.push_frame(frame(trades()[:2]))
    assert b.metrics["accepted_events"] == 0
    with pytest.raises(ValueError, match="schema"):
        b.push_frame(frame(trades()).with_columns(pl.col("price_ticks").cast(pl.Float64)))
    b.push(EventBarTrade(0, -INT64_MAX, -INT64_MAX+1, "A", 1, 1))
    with pytest.raises(ValueError, match="precede"):
        b.finish(-INT64_MAX)
