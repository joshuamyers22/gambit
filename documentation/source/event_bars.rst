Experimental streaming event bars
==================================

QP-04 provides tick-count and whole-trade volume bars through
``StreamingEventBarBuilder`` and an independent bounded offline reference,
``build_event_bars``. Existing time resampling is unchanged. Signed, adaptive,
notional and session-reset modes are outside this first slice.

Declared units and ordering
----------------------------

``EventBarTrade`` requires a Python integer sequence, event/publication times in
UTC nanoseconds, a symbol, positive integer ``price_ticks`` and nonnegative
integer ``quantity_lots``. Int64 minimum is rejected as the NaT sentinel.
Publication cannot precede the event. ``EventBarConfig.price_scale`` and
``quantity_scale`` declare ticks/lots per physical price/quantity unit. Normalize
fractional source values exactly before this boundary; floats and booleans are
rejected. Symbols must share the declared scale convention.

One builder consumes one caller-declared ordered source. Its global sequence
must increase strictly; event and publication times must each be nondecreasing.
Equal event timestamps use sequence order. Gaps are allowed physical ordinals,
without proving source completeness. Duplicate/backward sequences, late events
and backward publication are rejected; there is no hidden sorting, dropping or
reorder buffer. Source ID and SHA-256 identify a caller-attested corpus/manifest
revision; the builder does not verify an external file or infer missing latency.

``push_frame`` accepts the exact ordered Polars schema::

   sequence: UInt64
   event_time_ns: Int64
   available_at_ns: Int64
   symbol: String
   price_ticks: Int64
   quantity_lots: UInt64

Bar policies
--------------

* Tick-count bars close on the configured number of valid records. Zero-quantity
  records count and affect OHLC; all-zero-volume bars have null VWAP.
* Volume thresholds are in integer lots. A complete crossing trade stays in its
  bar, including overshoot. Trades are never split; overshoot is not carried to
  the next bar. A large trade can close at most one bar. Zero-quantity records
  advance source order but do not enter a volume bar.
* OHLC follows each symbol's source order. Quantity and price-times-quantity sums
  are exact integers. Physical VWAP is the single rounded ratio
  ``notional_ticks_lots / (quantity_lots * price_scale)``. Its exact numerator,
  denominator and scales remain available for higher-precision audit.
* There are no empty-interval bars or implicit session resets. A gap in clock
  time alone does not close a bar.
* ``tail_policy="drop"`` records discarded tail counts/volume. ``"emit"`` emits
  explicitly incomplete tails only at terminal ``finish(as_of_ns)``. Finish must
  be at or after the last input publication; no further input is allowed.

Completed bars become available at the closing record's declared publication,
including nanoseconds beyond Float64's exact integer range. Open bars are never
returned. Emitted tails become available at the explicit finish time, not the
bar's open time or last tick. ``complete`` distinguishes them from threshold
closures. Global ``emission_index`` retains publication order; per-symbol bar
numbers are independent. Terminal tails follow completed bars and are ordered
by their last contributing sequence, even when finish equals last publication.
Use ``available_at_ns`` for point-in-time access; the opening timestamp does not
expose high/low/close early.

Bounded online use and failures
--------------------------------

Example::

   config = EventBarConfig(
       mode="volume", threshold=1000, price_scale=100, quantity_scale=100,
       tail_policy="emit", max_symbols=8, max_pending_bars=128
   )
   builder = StreamingEventBarBuilder(
       config, source_id="owned-source-v1", source_sha256=verified_source_sha256
   )
   for chunk in owned_fixed_point_chunks:
       size = min(config.max_chunk_rows, config.max_pending_bars)
       for bounded in chunk.iter_slices(size):
           builder.push_frame(bounded)
           consume(bars_to_frame(builder.drain()))
   builder.finish(explicit_end_of_input_ns)
   consume(bars_to_frame(builder.drain()))

The registry includes every seen symbol, including closed or zero-volume symbols;
no eviction silently resets bar numbering. At most one aggregate is retained per
registered symbol. The queue retains at most ``max_pending_bars``. Limits cap
4,096 registry entries, 65,536 pending bars and 65,536 rows per input chunk.
Counts/volume use UInt64 bounds; notional is capped at 38 decimal digits. Capacity,
ordering and arithmetic checks occur before committing an offending trade.

When a trade would close a bar into a full queue, ``EventBarCapacityError`` leaves
that trade unconsumed. Drain and retry it. The builder never silently loses output.
Chunks retain a successful prefix on failure; ``EventBarBatchError.accepted_rows``
identifies the retry offset and its cause retains the original error. Schema and
chunk-size errors occur before any row is consumed. This is not whole-chunk
rollback, concurrent mutation protection or recovery from process/allocator failure.

Finish preflights capacity for every tail without partially finalizing. Drain
completed output and retry finish if needed. Emitting-tail configurations require
queue capacity at least the registry limit so terminal emission can fit after a
drain. ``metrics`` exposes counts, conservation quantities, finalization time and
registry/queue high-water marks; it does not expose open OHLC values. Drained
objects and original input buffers belong to the caller and must also be bounded
by the consuming application. Builders have one owner and are not thread-safe.

Offline reference and existing factor cache
--------------------------------------------

``build_event_bars`` independently partitions bounded per-symbol source records,
then reduces each partition. It does not call the online accumulator. Its source
order, zero/overshoot/tail and arithmetic policies match streaming. It accepts at
most 200,000 input rows; output/materialization is capped at 65,536 bars and
64 MiB. Offline partitions retain source history; they are a reference rather
than the bounded-state streaming path.

``bars_to_frame`` retains exact integer timestamps/prices/quantities and a
Decimal(38,0) notional, with nullable Float64 physical VWAP. Each bar carries source,
configuration and scale identities. ``event_bar_vwap_factor_node`` creates the
existing ``PolarsFactorNode``/``FactorNodeIdentity`` for mapped VWAP reuse. Keys
bind the source SHA, full bar fingerprint, configuration/policies and the exact
ordered availability/symbol/emission axis. Actual cache admission/reuse remains
under the existing executor and policy.
The deferred projection captures detached values, so later caller NumPy-buffer
mutation cannot change the computation under an already constructed key.

Mapped storage contains only the nonnull Float64 VWAP projection. It never stores
nanosecond timestamps or integer axes as floats. Keep the original bar table and
its exact causal axis alongside cached values. A zero-volume/null VWAP projection
is rejected, without replacing it with zero or silently dropping its row. Any
explicit filtering changes the retained axis and cache key.

Owned example and performance evidence
---------------------------------------

Run the two-symbol fixed-point example into a new directory::

   python examples/research/event_bars.py --output /tmp/qp04-example

It persists synthetic input, exact CSV/Arrow bars, finish/configuration/source
identities, conservation metrics and exact independent-reference parity.

``benchmarks/event_bars.py`` compares whole supported fixed-point Parquet checksum/
decode -> validated bars -> causal-axis feature pipelines, including CPU/wall/RSS
and complete output fingerprints. The reference retains source history; streaming
has bounded core state and a caller-owned collected output for comparison.
Raw-archive conversion and cold-cache performance are separate. The benchmark's
Polars batch iterator is qualified at the recorded version, not a stable core
library dependency. Its worker-process timeout is the isolation boundary for
reader failures; this slice does not add a native streaming reader or cancellation
API. Read the retained QP-04 research report for scope and measured tradeoffs.

Alternative sampling alone does not establish independent observations,
predictive value, observed receive latency or production qualification. Actual
data/publication assumptions and downstream use still need owner review.
