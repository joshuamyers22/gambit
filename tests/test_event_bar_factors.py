"""Actual mapped reuse binds fixed-point bar provenance and causal row identity."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import polars as pl
import pytest

from gambit.event_bar_factors import event_bar_vwap_factor_node
from gambit.event_bars import bars_to_frame
from gambit.factor_cache import MappedFloat64Column
from gambit.factor_dag import FactorCacheAdmissionPolicy, PolarsFactorDagExecutor
from test_event_bars import config, streamed, trades

pytestmark = pytest.mark.integration


def node(frame, cfg):
    return event_bar_vwap_factor_node(frame, cfg, source_id="owned-tiny-v1", source_sha256="a"*64)


def test_cache_keys_bind_source_configuration_and_exact_availability_axis():
    cfg = config()
    bars, _ = streamed(trades(), cfg)
    table = bars_to_frame(bars)
    original = node(table, cfg)
    delayed = table.with_columns((pl.col("available_at_ns")+1000).alias("available_at_ns"))
    assert node(delayed, cfg).identity.node_key != original.identity.node_key
    source = table.with_columns(pl.lit("b"*64).alias("source_sha256"))
    changed = event_bar_vwap_factor_node(source, cfg, source_id="owned-tiny-v1", source_sha256="b"*64)
    assert changed.identity.node_key != original.identity.node_key
    cfg2 = replace(cfg, max_pending_bars=99)
    table2 = bars_to_frame(streamed(trades(), cfg2)[0])
    assert node(table2, cfg2).identity.node_key != original.identity.node_key
    snapshot = original.identity.snapshot()
    assert snapshot["row_ordering"] == ["emission_index"]
    assert snapshot["inputs"]["availability_axis"]


def test_vwap_projection_uses_existing_mapped_cache_and_preserves_exact_external_timestamps(tmp_path):
    if MappedFloat64Column is None:
        pytest.skip("native mapped cache unavailable")
    cfg = config()
    table = bars_to_frame(streamed(trades(), cfg)[0])
    timestamps = table["available_at_ns"].to_list()
    factor = node(table, cfg)
    executor = PolarsFactorDagExecutor(tmp_path, FactorCacheAdmissionPolicy.always())
    with executor.execute((factor,)) as first:
        assert first.telemetry.nodes_computed == 1
        assert first[factor.identity.node_key]["vwap"].to_list() == table["vwap"].to_list()
    with executor.execute((factor,)) as second:
        assert second.telemetry.nodes_reused == 1 and second.telemetry.nodes_computed == 0
        assert second[factor.identity.node_key]["vwap"].to_list() == table["vwap"].to_list()
    assert table["available_at_ns"].to_list() == timestamps
    assert table.schema["available_at_ns"] == pl.Int64


def test_factor_compute_snapshot_survives_caller_numpy_buffer_mutation():
    cfg = config()
    table = bars_to_frame(streamed(trades(), cfg)[0])
    values = table["vwap"].to_numpy().copy()
    expected = values.copy()
    borrowed = table.with_columns(pl.Series("vwap", values))
    factor = node(borrowed, cfg)
    key = factor.identity.node_key
    values[:] = 999.
    np.testing.assert_array_equal(factor.compute({})["vwap"].to_numpy(), expected)
    assert factor.identity.node_key == key


@pytest.mark.parametrize("kind", ["null", "source", "availability", "value", "order"])
def test_unsupported_or_forged_factor_projection_fails_instead_of_changing_rows(kind):
    cfg = config()
    table = bars_to_frame(streamed(trades(), cfg)[0])
    if kind == "null":
        table = table.with_columns(pl.lit(None, dtype=pl.Float64).alias("vwap"))
    elif kind == "source":
        table = table.with_columns(pl.lit("b"*64).alias("source_sha256"))
    elif kind == "availability":
        table = table.with_columns((pl.col("close_time_ns")-1).alias("available_at_ns"))
    elif kind == "value":
        table = table.with_columns(pl.lit(999.).alias("vwap"))
    else:
        table = table.reverse()
    with pytest.raises(ValueError):
        node(table, cfg)
