"""Availability-axis identity and existing mapped-cache adapter for event VWAP."""

from __future__ import annotations

import polars as pl

from gambit.configuration import fingerprint_polars_frame
from gambit.event_bars import BAR_SCHEMA, MAX_FRAME_BYTES, MAX_FRAME_ROWS, EventBar, EventBarConfig, _digest, _name
from gambit.factor_dag import PolarsFactorNode
from gambit.factor_identity import FactorColumnSchema, FactorNodeIdentity


def event_bar_vwap_factor_node(frame: pl.DataFrame, config: EventBarConfig, *, source_id: str,
                               source_sha256: str, expected_uses: int = 2) -> PolarsFactorNode:
    """Cache nonnull Float64 VWAP with an exact external causal row axis.

    Timestamps, integer quantities and symbols remain in the caller-owned bar
    table; their ordered fingerprint is part of the existing FactorNodeIdentity.
    Float-only mapped storage is never used for integer nanosecond timestamps.
    """
    if not isinstance(config, EventBarConfig):
        raise TypeError("config must be EventBarConfig")
    _name(source_id, 512, "source_id")
    _digest(source_sha256)
    if (not isinstance(frame, pl.DataFrame) or frame.schema != BAR_SCHEMA or frame.columns != list(BAR_SCHEMA)
            or not 1 <= frame.height <= MAX_FRAME_ROWS or frame.estimated_size() > MAX_FRAME_BYTES):
        raise ValueError("event-bar factor requires a nonempty bounded exact-schema bar table")
    if frame.null_count().sum_horizontal().item() or not frame["vwap"].is_finite().all():
        raise ValueError("mapped VWAP cannot represent zero-volume/null bars; choose an explicit supported projection")
    if (not frame["configuration_sha256"].eq(config.configuration_sha256).all()
            or not frame["source_id"].eq(source_id).all() or not frame["source_sha256"].eq(source_sha256).all()
            or not frame["price_scale"].eq(config.price_scale).all()
            or not frame["quantity_scale"].eq(config.quantity_scale).all()):
        raise ValueError("event-bar factor source/configuration identity mismatch")
    emissions = frame["emission_index"].to_list()
    if any(b <= a for a, b in zip(emissions[:-1], emissions[1:])):
        raise ValueError("event-bar factor axis must retain increasing emission order")
    if frame.select((pl.col("available_at_ns") < pl.col("close_time_ns")).any()).item():
        raise ValueError("event-bar factor cannot publish before the bar closes")
    publications = frame["available_at_ns"].to_list()
    if any(b < a for a, b in zip(publications[:-1], publications[1:])):
        raise ValueError("event-bar factor publication axis must not go backward")
    for row in frame.iter_rows(named=True):
        value = row.pop("vwap")
        row["notional_ticks_lots"] = int(row["notional_ticks_lots"])
        if EventBar(**row).vwap != value:
            raise ValueError("event-bar VWAP disagrees with its exact fixed-point numerator")
    axis = frame.select("emission_index", "symbol", "bar_number", "available_at_ns", "last_sequence", "complete")
    # A Polars clone can still share a caller's writable NumPy allocation.
    # Snapshot the deferred value computation before fixing its immutable key.
    owned_values = pl.DataFrame({"vwap": frame["vwap"].to_list()}, schema={"vwap": pl.Float64})
    identity = FactorNodeIdentity(
        transform="gambit.event_bar_vwap", transform_version="1",
        output_schema=(FactorColumnSchema("vwap", "float64"),), row_ordering=("emission_index",),
        input_fingerprints={"trades": source_sha256, "bars": fingerprint_polars_frame(frame),
                            "availability_axis": fingerprint_polars_frame(axis)},
        parameters=config.identity, research_context={"source_id": source_id,
                                                       "availability": "explicit-bar-publication-time-not-open-time"},
    )
    return PolarsFactorNode(identity, lambda _: owned_values.clone(), expected_uses=expected_uses)
