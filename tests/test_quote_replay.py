"""Synthetic-only, independent replay ordering/book and native execution oracles."""

import hashlib
import json
from dataclasses import asdict, replace

import numpy as np
import pytest

from gambit.quote_replay import (
    QuoteTradeCorpus,
    QuoteTradeInstrument,
    QuoteTradeLatency,
    QuoteTradeLimits,
    QuoteTradeRecord,
    QuoteTradeReplay,
    QuoteTradeReplayError,
    run_quote_trade_replay,
)
from gambit.quote_replay_io import write_quote_trade_corpus
from gambit.tick_backtest import BOOK_DTYPE, QUEUE_DTYPE, TopOfBookBacktester
from test_fifo_backtest import python_fifo
from test_top_of_book_backtest import assert_matches_reference, python_reference


def records(source="a", instrument=0, count=24):
    for i in range(count):
        bid = 99 + instrument * 10
        kind = "snapshot" if i % 3 == 0 else "delta" if i % 3 == 1 else "trade_snapshot"
        yield QuoteTradeRecord(source, i, instrument, kind, i * 10000, i * 10000 + 100,
                               i, i - 1 if i else None,
                               ((bid, 2),) if kind == "delta" else ((bid, 5), (bid - 1, 7)),
                               () if kind == "delta" else ((bid + 2, 5), (bid + 3, 8)),
                               bid if kind == "trade_snapshot" else 0,
                               9 if kind == "trade_snapshot" else 0,
                               -1 if kind == "trade_snapshot" else 0)


def corpus(tmp_path, *, chunk=3, rows=None, limits=None, latency=None):
    return write_quote_trade_corpus(
        tmp_path / "corpus", instruments=tuple(QuoteTradeInstrument(i, s, "USD", 100, 1, s + "-book")
                                               for i, s in enumerate(("SYNTH_A", "SYNTH_B"))),
        sources=rows if rows is not None else {"a": records(), "b": records("b", 1)},
        source_order=("a", "b"), data_origin="synthetic", clock_provenance="fabricated UTC nanoseconds; not observed capture",
        rights_owner="Gambit synthetic fixture", license_id="project-test-fixture", retention_policy="test fixture",
        limits=limits or QuoteTradeLimits(batch_rows=chunk), latency=latency or QuoteTradeLatency(order_entry_ns=50))


def offline_reference(inputs, projection):
    """Unbounded test oracle: sort all rows, apply plain dictionaries, emit tuples."""
    ordered = sorted(inputs, key=lambda r: (r.receive_time_ns, {"a": 0, "b": 1}[r.source_id], r.source_ordinal))
    states = {}
    result = np.zeros(len(ordered), dtype=QUEUE_DTYPE if projection == "queue" else BOOK_DTYPE)
    for sequence, record in enumerate(ordered):
        if record.kind != "delta":
            states[record.instrument_id] = [dict(record.bids), dict(record.asks)]
        else:
            for side, updates in zip(states[record.instrument_id], (record.bids, record.asks)):
                for price, quantity in updates:
                    if quantity:
                        side[price] = quantity
                    else:
                        del side[price]
        bids, asks = states[record.instrument_id]
        book = (sequence, record.event_time_ns, record.receive_time_ns, max(bids), min(asks),
                bids[max(bids)], asks[min(asks)], record.instrument_id, 0)
        result[sequence] = (book, record.trade_price_ticks, record.trade_quantity_lots, record.aggressor, 0) if projection == "queue" else book
    return result, ordered


@pytest.mark.parametrize("projection", ["book", "queue"])
@pytest.mark.parametrize("chunk", [1, 3, 17, 4096])
def test_offline_and_native_oracles(tmp_path, projection, chunk):
    c = corpus(tmp_path, chunk=chunk)
    loaded = QuoteTradeCorpus.load(c.root)
    assert loaded.manifest == c.manifest
    expected, ordered = offline_reference([*records(), *records("b", 1)], projection)
    with QuoteTradeReplay(loaded, projection=projection) as replay:
        batches = list(replay.iter_batches())
    actual = np.concatenate([b.records for b in batches])
    np.testing.assert_array_equal(actual, expected)
    origins = [o for b in batches for o in b.origins]
    assert [(o.source_id, o.source_ordinal) for o in origins] == [(r.source_id, r.source_ordinal) for r in ordered]
    assert replay.clock.native_sequence == 47
    assert replay.receipt["status"] == "complete"
    assert replay.receipt["heap_high_water"] <= 2
    assert replay.receipt["projection_high_water"] <= chunk
    assert replay.receipt["book_states"] == 2
    assert replay.receipt["levels_per_side_high_water"] == 2
    assert replay.receipt["projection_sha256"] == hashlib.sha256(expected.tobytes()).hexdigest()
    if TopOfBookBacktester is None:
        pytest.skip("projection verified; native execution requires compiled extension")
    config = dict(instruments=2, cash=1000000, target_lots=3, rebalance_events=4, fee_ppm=100, latency_ns=50)
    reference = (python_fifo if projection == "queue" else python_reference)(expected, **config)
    result = run_quote_trade_replay(loaded, projection=projection, **{k: v for k, v in config.items() if k not in ("instruments", "latency_ns")})
    assert_matches_reference(result["native"], reference)
    if projection == "queue":
        assert result["native"]["queues"].tolist() == reference["queues"]
        assert len(result["native"]["fills"]) > 0


def test_chunk_hashes_and_owned_batches(tmp_path):
    c = corpus(tmp_path, chunk=1)
    hashes = []
    for chunk in (1, 7, 4096) if TopOfBookBacktester is not None else ():
        derived = replace(c, manifest=replace(c.manifest, limits=replace(c.manifest.limits, batch_rows=chunk)))
        result = run_quote_trade_replay(derived, cash=100000, target_lots=3, rebalance_events=4)
        hashes.append((result["native_result_sha256"], result["replay"]["projection_sha256"], result["replay"]["origins_sha256"]))
    assert len(set(hashes)) == (1 if TopOfBookBacktester is not None else 0)
    with QuoteTradeReplay(c) as replay:
        iterator = replay.iter_batches()
        first = next(iterator)
        before = first.records.tobytes()
        next(iterator)
        view = first.records
        assert not view.flags.writeable
        view.flags.writeable = True
        view["trade_size"] = 1234
        assert first.records.tobytes() == before
    assert replay.receipt["status"] == "cancelled"
    assert replay.receipt["projection_sha256"] is None
    iterator.close()


@pytest.mark.parametrize("change", [
    {"book_sequence": 9}, {"book_sequence": 0}, {"previous_book_sequence": 9}, {"quality_flags": 1},
    {"bids": ((999, 1),)}, {"bids": ((99, 0), (98, 0))}, {"bids": ((88, 0),)},
    {"event_time_ns": 0, "receive_time_ns": 2000000000},
])
def test_invalid_update_never_qualifies(tmp_path, change):
    rows = list(records(count=2))
    rows[1] = replace(rows[1], **change)
    c = corpus(tmp_path, rows={"a": rows, "b": []})
    with QuoteTradeReplay(c) as replay:
        with pytest.raises(QuoteTradeReplayError):
            list(replay.iter_batches())
    assert replay.receipt["status"] == "failed"
    assert replay.receipt["projection_sha256"] is None
    if TopOfBookBacktester is not None:
        with pytest.raises(QuoteTradeReplayError):
            run_quote_trade_replay(c, cash=1000, target_lots=1, rebalance_events=1)


def test_initial_delta_backward_time_depth_and_delete(tmp_path):
    c = corpus(tmp_path, rows={"a": [replace(next(records()), kind="delta", previous_book_sequence=0)], "b": []})
    with QuoteTradeReplay(c) as replay, pytest.raises(QuoteTradeReplayError, match="begin"):
        list(replay.iter_batches())
    c = replace(c, manifest=replace(c.manifest, limits=replace(c.manifest.limits, max_levels=1)))
    # Initial full snapshot exceeds depth limit.
    other = tmp_path / "other"
    other.mkdir()
    c = corpus(other, limits=QuoteTradeLimits(max_levels=1))
    with QuoteTradeReplay(c) as replay, pytest.raises(QuoteTradeReplayError, match="depth"):
        list(replay.iter_batches())
    rows = list(records(count=3))
    rows[2] = replace(rows[2], event_time_ns=1)
    other = tmp_path / "backward"
    other.mkdir()
    c = corpus(other, rows={"a": rows, "b": []})
    with QuoteTradeReplay(c) as replay, pytest.raises(QuoteTradeReplayError, match="backward"):
        list(replay.iter_batches())


def test_exchange_watermark_is_prefix_causal(tmp_path):
    a = replace(next(records()), event_time_ns=90, receive_time_ns=100)
    b = replace(next(records("b", 1)), event_time_ns=10, receive_time_ns=101)
    c = corpus(tmp_path, rows={"a": [a], "b": [b]}, chunk=1)
    with QuoteTradeReplay(c) as replay:
        it = replay.iter_batches()
        next(it)
        assert replay.clock.exchange_watermark_ns == 90
        assert replay.clock.receive_time_ns == 100
        next(it)
        assert replay.clock.event_time_ns == 10
        assert replay.clock.exchange_watermark_ns == 90
        list(it)


@pytest.mark.parametrize("field", ["cancel_ns", "response_ns", "private_event_ns"])
def test_unsupported_latency(tmp_path, field):
    c = corpus(tmp_path, latency=QuoteTradeLatency(**{field: 1}))
    with pytest.raises(QuoteTradeReplayError, match="order-entry"):
        QuoteTradeReplay(c)


def test_units_empty_audit_and_single_use(tmp_path):
    c = corpus(tmp_path, rows={"a": [], "b": []})
    if TopOfBookBacktester is not None:
        result = run_quote_trade_replay(c, cash=1000, target_lots=1, rebalance_events=1)
        assert result["replay"]["status"] == "complete"
        assert result["native"]["processed"] == 0
    with QuoteTradeReplay(c) as replay:
        list(replay.iter_batches())
        with pytest.raises(QuoteTradeReplayError, match="single-use"):
            list(replay.iter_batches())
    instruments = (c.manifest.instruments[0], replace(c.manifest.instruments[1], quote_currency="EUR"))
    with pytest.raises(QuoteTradeReplayError, match="monetary"):
        QuoteTradeReplay(replace(c, manifest=replace(c.manifest, instruments=instruments)))
    other = tmp_path / "audit"
    other.mkdir()
    c = corpus(other)
    if TopOfBookBacktester is not None:
        with pytest.raises((ValueError, RuntimeError), match="capacity"):
            run_quote_trade_replay(c, cash=10000, target_lots=1, rebalance_events=1, audit_capacity=1)


@pytest.mark.parametrize("field,value", [("event_time_ns", True), ("receive_time_ns", -1), ("source_ordinal", 1.0),
                                        ("kind", "trade"), ("bids", ((99, 1), (99, 2))), ("aggressor", 1)])
def test_strict_record_fields(field, value):
    with pytest.raises(QuoteTradeReplayError):
        replace(next(records()), **{field: value})


def rewrite_source(c, mutate):
    path = c.root / "a.jsonl"
    rows = path.read_bytes().splitlines(keepends=True)
    raw = mutate(rows)
    path.write_bytes(raw)
    source = replace(c.manifest.sources[0], bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())
    manifest = replace(c.manifest, sources=(source, c.manifest.sources[1]))
    (c.root / "manifest.json").write_bytes(manifest.encoded)
    return QuoteTradeCorpus.load(c.root)


@pytest.mark.parametrize("mode", ["missing", "duplicate", "unknown", "ordinal", "receive", "framing", "nan", "count"])
def test_strict_source_failures(tmp_path, mode):
    c = corpus(tmp_path)
    def mutate(rows):
        value = json.loads(rows[1])
        if mode == "missing":
            del value["receive_time_ns"]
        elif mode == "unknown":
            value["extra"] = 1
        elif mode == "ordinal":
            value["source_ordinal"] = 9
        elif mode == "receive":
            value["event_time_ns"], value["receive_time_ns"] = 0, 1
        rows[1] = json.dumps(value).encode() + b"\n"
        if mode == "duplicate":
            rows[1] = rows[1].replace(b"{", b'{"source_id":"a",', 1)
        if mode == "nan":
            rows[1] = rows[1].replace(b'"quality_flags": 0', b'"quality_flags": NaN')
        if mode == "framing":
            return b"".join(rows).rstrip(b"\n")
        if mode == "count":
            rows.pop()
        return b"".join(rows)
    c = rewrite_source(c, mutate)
    with pytest.raises(QuoteTradeReplayError):
        with QuoteTradeReplay(c) as replay:
            list(replay.iter_batches())


def test_corruption_midstream_and_symlink(tmp_path):
    c = corpus(tmp_path, chunk=1)
    with QuoteTradeReplay(c) as replay:
        iterator = replay.iter_batches()
        next(iterator)
        path = c.root / "a.jsonl"
        path.write_bytes(path.read_bytes() + b"\n")
        with pytest.raises(QuoteTradeReplayError):
            list(iterator)
    assert replay.receipt["status"] == "failed"
    assert replay.receipt["origins_sha256"] is None
    with pytest.raises(QuoteTradeReplayError, match="checksum"):
        QuoteTradeReplay(c)
    path.unlink()
    path.symlink_to(c.root / "b.jsonl")
    with pytest.raises(QuoteTradeReplayError, match="regular"):
        QuoteTradeReplay(c)


@pytest.mark.parametrize("mode", ["checksum", "version", "unknown", "traversal", "constant", "duplicate"])
def test_manifest_failures(tmp_path, mode):
    c = corpus(tmp_path)
    path = c.root / "manifest.json"
    value = json.loads(path.read_bytes())
    if mode == "checksum":
        value["payload_sha256"] = "0" * 64
    elif mode == "version":
        value["version"] = True
    elif mode == "unknown":
        value["payload"]["unknown"] = 1
    elif mode == "traversal":
        value["payload"]["sources"][0]["file"] = "../a.jsonl"
    elif mode == "constant":
        value["payload"]["compression"] = "gzip"
    if mode not in ("checksum", "version"):
        value["payload_sha256"] = hashlib.sha256(json.dumps(value["payload"], sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    raw = json.dumps(value, sort_keys=True, separators=(",", ":")).encode() + b"\n"
    if mode == "duplicate":
        raw = raw.replace(b"{", b'{"version":1,', 1)
    path.write_bytes(raw)
    with pytest.raises(QuoteTradeReplayError):
        QuoteTradeCorpus.load(c.root)


def test_writer_budgets_cleanup_and_exclusive(tmp_path):
    with pytest.raises(QuoteTradeReplayError, match="budget"):
        corpus(tmp_path, limits=QuoteTradeLimits(max_records=1))
    assert not (tmp_path / "corpus").exists()
    c = corpus(tmp_path)
    before = (c.root / "manifest.json").read_bytes()
    with pytest.raises(FileExistsError):
        corpus(tmp_path)
    assert (c.root / "manifest.json").read_bytes() == before
    assert asdict(c.manifest)["data_origin"] == "synthetic"


@pytest.mark.parametrize("limits", [QuoteTradeLimits(max_source_bytes=10), QuoteTradeLimits(max_total_bytes=10),
                                  QuoteTradeLimits(max_record_bytes=10)])
def test_writer_byte_budgets(tmp_path, limits):
    with pytest.raises(QuoteTradeReplayError, match="budget"):
        corpus(tmp_path, limits=limits)
    assert not (tmp_path / "corpus").exists()


def test_snapshot_cannot_hide_gap_and_valid_level_deletion(tmp_path):
    rows = list(records(count=4))
    rows[1] = replace(rows[1], bids=((99, 0),))
    c = corpus(tmp_path, rows={"a": rows[:2], "b": []})
    with QuoteTradeReplay(c) as replay:
        projected = np.concatenate([b.records for b in replay.iter_batches()])
    assert projected["book"]["bid"].tolist() == [99, 98]
    other = tmp_path / "gap"
    other.mkdir()
    rows = list(records(count=4))
    rows[-1] = replace(rows[-1], book_sequence=50, previous_book_sequence=None)
    c = corpus(other, rows={"a": rows, "b": []})
    with QuoteTradeReplay(c) as replay, pytest.raises(QuoteTradeReplayError, match="sequence"):
        list(replay.iter_batches())


def test_source_priority_and_physical_ties(tmp_path):
    rows = list(records(count=3))
    rows = [replace(r, event_time_ns=0, receive_time_ns=100) for r in rows]
    c = corpus(tmp_path, rows={"a": rows, "b": [replace(next(records("b", 1)), event_time_ns=0)]})
    with QuoteTradeReplay(c) as replay:
        origins = [o for batch in replay.iter_batches() for o in batch.origins]
    assert [(o.source_id, o.source_ordinal) for o in origins] == [("a", 0), ("a", 1), ("a", 2), ("b", 0)]
    sources = (replace(c.manifest.sources[1], priority=0), replace(c.manifest.sources[0], priority=1))
    with QuoteTradeReplay(replace(c, manifest=replace(c.manifest, sources=sources))) as replay:
        origins = [o for batch in replay.iter_batches() for o in batch.origins]
    assert [(o.source_id, o.source_ordinal) for o in origins] == [("b", 0), ("a", 0), ("a", 1), ("a", 2)]


def test_reader_rejects_fifo_and_oversized_manifest(tmp_path):
    import os
    c = corpus(tmp_path)
    source = c.root / "a.jsonl"
    source.unlink()
    os.mkfifo(source)
    with pytest.raises(QuoteTradeReplayError, match="regular"):
        QuoteTradeReplay(c)
    (c.root / "manifest.json").write_bytes(b" " * (1024**2 + 1))
    with pytest.raises(QuoteTradeReplayError, match="bounded"):
        QuoteTradeCorpus.load(c.root)


@pytest.mark.parametrize("field,value", [("max_sources", 17), ("max_instruments", 65), ("max_levels", 257),
                                        ("batch_rows", 4097), ("max_records", 1000001), ("max_native_audit", 100001),
                                        ("max_source_bytes", 64 * 1024**2 + 1), ("maximum_feed_age_ns", -1)])
def test_hard_limits(field, value):
    with pytest.raises(QuoteTradeReplayError):
        QuoteTradeLimits(**{field: value})
