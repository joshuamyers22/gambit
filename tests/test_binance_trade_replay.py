import importlib
import json
from decimal import Decimal
from pathlib import Path

import pytest

pytestmark = pytest.mark.native


@pytest.fixture
def replay(monkeypatch):
    pytest.importorskip("pyarrow")
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1] / "benchmarks"))
    return importlib.import_module("binance_trade_replay")


@pytest.fixture
def corpus(tmp_path, replay):
    import pyarrow as pa
    import pyarrow.parquet as pq

    # Gaps, equal timestamps, row-group crossings and a short final batch.
    ids = [10, 11, 14, 15, 16, 17, 18]
    stamps = [100, 100, 101, 102, 103, 103, 104]
    prices = ["10", "11", "9", "12", "10", "11", "10"]
    table = pa.table({
        "trade_id": pa.array(ids, pa.int64()),
        "timestamp": pa.array(stamps, pa.timestamp("us", tz="UTC")),
        "price": pa.array([Decimal(p) for p in prices], pa.decimal128(38, 18)),
        "quantity": pa.array([Decimal("0.5")] * 7, pa.decimal128(38, 18)),
        "is_buyer_maker": [True, False, True, False, True, False, True],
        "is_best_match": [True] * 7,
    }).replace_schema_metadata({"symbol": "TESTUSDT", "archive_sha256": "source-hash"})
    source = tmp_path / "trades.parquet"
    pq.write_table(table, source, row_group_size=3, write_page_checksum=True)
    receipt = dict(status="complete", parquet_path=source.name,
                   parquet_sha256=replay.sha256(source), parquet_bytes=source.stat().st_size,
                   archive_sha256="source-hash", symbol="TESTUSDT", month="2025-09", rows=7,
                   first_trade_id=10, last_trade_id=18, first_timestamp_us=100,
                   last_timestamp_us=104, missing_trade_ids_within_archive=2)
    receipt_path = tmp_path / "receipt.json"
    receipt_path.write_text(json.dumps(receipt))
    return tmp_path, receipt_path, table


@pytest.mark.parametrize("pre_buffer", [False, True])
@pytest.mark.parametrize("preparation", ["baseline", "dictionary", "reuse", "optimized"])
@pytest.mark.parametrize("decode_parallel", [False, True])
def test_streaming_ring_matches_direct_and_independent_python(
    replay, corpus, pre_buffer, preparation, decode_parallel,
):
    import pyarrow as pa

    caller_pool_size = pa.cpu_count()
    root, receipt, table = corpus
    results = [replay.run(root, receipt, path=path, decode_batch=3, batch=2, capacity=4,
                          pre_buffer=pre_buffer, preparation=preparation, decode_parallel=decode_parallel)
               for path in ("direct", "in_place")]
    records, _ = replay.normalize(table.to_batches()[0], 0)
    oracle = importlib.import_module("crypto_tick_parity").PythonTickProcessor()
    oracle.process(records)
    expected = {k: v for k, v in oracle.snapshot.items() if k not in replay.UNAVAILABLE}
    assert results[0]["factors"] == results[1]["factors"] == expected
    assert results[1]["shutdown"] == "joined"
    assert results[1]["ring_metrics"]["dropped"] == 0
    assert results[0]["controls"]["missing_trade_ids_within_archive"] == 2
    assert pa.cpu_count() == caller_pool_size
    assert records["event_time_ns"].tolist() == [100000, 100000, 101000, 102000, 103000, 103000, 104000]
    assert records["flags"].tolist() == [3, 2, 3, 2, 3, 2, 3]


@pytest.mark.parametrize("previous_id,previous_time", [(10, None), (None, 101)])
def test_cross_batch_source_order_is_rejected(replay, corpus, previous_id, previous_time):
    _, _, table = corpus
    with pytest.raises(ValueError):
        replay.normalize(table.to_batches()[0], 0, previous_id, previous_time)


def test_tampered_file_is_rejected_before_replay(replay, corpus):
    root, receipt, _ = corpus
    with (root / "trades.parquet").open("ab") as stream:
        stream.write(b"tamper")
    with pytest.raises(ValueError, match="source does not match receipt"):
        replay.run(root, receipt)


def test_source_decode_failure_closes_concurrent_worker(replay, corpus, monkeypatch):
    root, receipt, _ = corpus

    def fail(*args, **kwargs):
        raise ValueError("bad source batch")

    monkeypatch.setattr(replay, "normalize", fail)
    with pytest.raises(ValueError, match="bad source batch"):
        replay.run(root, receipt, path="in_place", timeout=1)


@pytest.mark.parametrize("unique", [False, True])
def test_preparation_preserves_decimal_bits_and_reused_short_tail(replay, unique):
    import numpy as np
    import pyarrow as pa

    size = 8201
    # Decimal128 limits, sub-unit precision and binary64 rounding boundaries.
    coefficients = [1, 10**18 - 1, 10**18 + 1, 2**53 * 10**18 - 1,
                    2**53 * 10**18 + 1, 10**38 - 1, 123456789012345678901]
    if unique:
        coefficients = [10**25 + i * 7919 for i in range(size)]
    decimals = [Decimal((0, tuple(map(int, str(coefficients[i % len(coefficients)]))), -18))
                for i in range(size)]
    index = np.arange(size)
    raw = pa.record_batch({
        "trade_id": pa.array(index * 2 + 10),
        "timestamp": pa.array(index // 3 + 100, pa.timestamp("us", tz="UTC")),
        "price": pa.array(decimals, pa.decimal128(38, 18)),
        "quantity": pa.array(decimals[::-1], pa.decimal128(38, 18)),
        "is_buyer_maker": pa.array(index % 2 == 0),
        "is_best_match": pa.array(index % 3 == 0),
    })
    workspace = replay.RecordWorkspace(8192)
    for begin, count in ((3, 8192), (8195, 6)):
        batch = raw.slice(begin, count)
        expected, controls = replay.normalize(batch, 2**40 + begin)
        # Poison all old storage: fixed fields and high flag bits must be reset.
        workspace.records.view(np.uint8).fill(255)
        for dictionary_prices in (False, True):
            actual, observed = replay.normalize(batch, 2**40 + begin, workspace=workspace,
                                                 dictionary_prices=dictionary_prices)
            assert actual.tobytes() == expected.tobytes()
            assert observed == controls
            assert np.shares_memory(actual, workspace.records)


@pytest.mark.parametrize("column,value", [("price", None), ("price", Decimal("0")),
                                          ("quantity", Decimal("-0.01")),
                                          ("timestamp", 9223372036854776)])
def test_optimized_preparation_preserves_validation(replay, corpus, column, value):
    import pyarrow as pa

    _, _, table = corpus
    field = table.schema.field(column)
    invalid = table.set_column(table.schema.get_field_index(column), field,
                               pa.array([value] * len(table), type=field.type)).to_batches()[0]
    with pytest.raises(ValueError):
        replay.normalize(invalid, 0, workspace=replay.RecordWorkspace(len(table)), dictionary_prices=True)
