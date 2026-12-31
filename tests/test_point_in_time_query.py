"""Independent causal-selection checks for fused point-in-time queries."""
from __future__ import annotations

from dataclasses import asdict

import numpy as np
import polars as pl
import pytest

from gambit.market_data import MarketDataAvailabilityPolicy, PointInTimeMarketData

pytestmark = [pytest.mark.integration, pytest.mark.acceptance]
SKIP = MarketDataAvailabilityPolicy.SKIP


def causal_rows(rows, symbol, field, start, end, heartbeat):
    """Select publications with plain Python; do not use dataframe query logic."""
    chosen = {}
    for row in rows:
        if row['symbol'] != symbol or row['field'] != field:
            continue
        observed, available = row['observation_time'], row['available_time']
        if observed > end or available > heartbeat or (start is not None and observed < start):
            continue
        previous = chosen.get(observed)
        if previous is None or available > previous['available_time']:
            chosen[observed] = row
    return [chosen[observed] for observed in sorted(chosen)]


def dataset(count, epoch):
    rng = np.random.default_rng(20261230)
    rows = []
    origin = np.datetime64(epoch, 'ns')
    for symbol in ['A', 'Z']:
        for field in ['price', 'volume']:
            for index in range(count):
                observed = origin + np.timedelta64(index * 10, 's')
                for revision, lag in [('z-first', 0), ('a-second', 8), ('m-third', 24)]:
                    rows.append(dict(symbol=symbol, field=field, observation_time=observed,
                                     available_time=observed + np.timedelta64(lag + index % 3, 's'),
                                     revision=revision, value=float(rng.integers(-500, 501)) / 8))
    schema = {'symbol': pl.String, 'field': pl.String, 'observation_time': pl.Datetime('ns'),
              'available_time': pl.Datetime('ns'), 'revision': pl.String, 'value': pl.Float64}
    # Python datetime conversion is exact for these microsecond-aligned times.
    records = [{**r, 'observation_time': r['observation_time'].astype('datetime64[us]').item(),
                'available_time': r['available_time'].astype('datetime64[us]').item()} for r in rows]
    frame = pl.DataFrame(records, schema=schema).sample(fraction=1, shuffle=True, seed=73)
    frame = pl.concat([frame.head(frame.height // 2), frame.tail(frame.height - frame.height // 2)])
    return rows, frame, origin


def observation_dict(row):
    return {**row, 'observation_time': np.datetime64(row['observation_time'], 'ns'),
            'available_time': np.datetime64(row['available_time'], 'ns')}


@pytest.mark.parametrize('epoch', ['1969-12-31T23:58', '2024-01-02T09:30'])
@pytest.mark.parametrize('count', [0, 1, 24])
def test_shuffled_revision_queries_match_python_oracle_in_arbitrary_order(count, epoch):
    rows, frame, origin = dataset(count, epoch)
    data = PointInTimeMarketData(frame, source='oracle', dataset_revision='1')
    original, fingerprint = frame.clone(), data.fingerprint
    rng = np.random.default_rng(901)
    queries = [(str(rng.choice(['A', 'Z', 'missing'])), str(rng.choice(['price', 'volume', 'missing'])),
                int(rng.integers(-1, max(2, count))), int(rng.integers(0, 40))) for _ in range(60)]
    # Replay forward/backward/repeated requests on the same object.
    for symbol, field, index, lag in queries + list(reversed(queries[:12])) + queries[:12]:
        requested = origin + np.timedelta64(index * 10, 's')
        heartbeat = requested + np.timedelta64(lag, 's')
        for previous in [False, True]:
            expected = causal_rows(rows, symbol, field, None if previous else requested, requested, heartbeat)
            actual = data.read(symbol, field, requested, as_of=heartbeat, allow_previous=previous, missing_policy=SKIP)
            assert (None if actual is None else asdict(actual)) == (expected[-1] if expected else None)
        start = requested - np.timedelta64(30, 's')
        expected = causal_rows(rows, symbol, field, start, requested, heartbeat)
        window = data.read_window(symbol, field, start, requested, as_of=heartbeat, missing_policy=SKIP)
        assert [observation_dict(row) for row in window.to_dicts()] == expected
        assert window.schema == frame.schema
    assert frame.equals(original) and data.fingerprint == fingerprint


def test_future_publications_cannot_change_earlier_results_or_poison_later_queries():
    rows, frame, origin = dataset(24, '2024-01-02T09:30')
    heartbeat = origin + np.timedelta64(15, 's')
    first = PointInTimeMarketData(frame, source='oracle', dataset_revision='1')
    changed = frame.with_columns(pl.when(pl.col('available_time') > heartbeat).then(pl.lit(99999.)).
                                 otherwise(pl.col('value')).alias('value'))
    later = PointInTimeMarketData(changed, source='oracle', dataset_revision='2')
    assert first.fingerprint != later.fingerprint
    for requested in [origin, origin + np.timedelta64(10, 's'), origin]:
        assert first.read('A', 'price', requested, as_of=heartbeat) == later.read('A', 'price', requested, as_of=heartbeat)
        assert first.read_window('A', 'price', origin, requested, as_of=heartbeat).equals(
            later.read_window('A', 'price', origin, requested, as_of=heartbeat))
    # A future-first request must not change a subsequent early read.
    first.read('A', 'price', origin + np.timedelta64(230, 's'), as_of=origin + np.timedelta64(300, 's'))
    expected = causal_rows(rows, 'A', 'price', origin, origin, heartbeat)[-1]
    assert asdict(first.read('A', 'price', origin, as_of=heartbeat)) == expected


def test_constructor_and_window_mutation_cannot_change_owned_data_or_fingerprint():
    _, frame, origin = dataset(24, '2024-01-02T09:30')
    data = PointInTimeMarketData(frame, source='oracle', dataset_revision='1')
    fingerprint = data.fingerprint
    window = data.read_window('A', 'price', origin, origin, as_of=origin)
    original = window.clone()
    frame[0, 'value'] = 99999.
    window[0, 'value'] = -99999.
    window.drop_in_place('revision')
    assert data.read_window('A', 'price', origin, origin, as_of=origin).equals(original)
    assert data.fingerprint == fingerprint


@pytest.mark.parametrize('policy', list(MarketDataAvailabilityPolicy))
def test_stale_policy_and_age_boundary_use_heartbeat_not_request(policy):
    _, frame, origin = dataset(1, '2024-01-02T09:30')
    data = PointInTimeMarketData(frame, source='oracle', dataset_revision='1')
    kwargs = dict(as_of=origin + np.timedelta64(5, 's'), max_age=np.timedelta64(5, 's'), stale_policy=policy)
    assert data.read('A', 'price', origin, **kwargs) is not None
    kwargs['as_of'] += np.timedelta64(1, 's')
    if policy is MarketDataAvailabilityPolicy.ERROR:
        with pytest.raises(LookupError, match='is stale'):
            data.read('A', 'price', origin, **kwargs)
    elif policy is MarketDataAvailabilityPolicy.WARN:
        with pytest.warns(RuntimeWarning, match='is stale'):
            assert data.read('A', 'price', origin, **kwargs) is None
    else:
        assert data.read('A', 'price', origin, **kwargs) is None
