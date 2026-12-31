# QP-04 first-slice verification contract — 2026-12-31

Owner requests streaming tick-count and volume bars, policy definitions, batch
parity, causal availability, bounded state/output and pipeline measurements.
Baseline b995b00. Implementing agent owns this experimental data/core slice under
task authority. Preserve all deferred stabilization content. Production promotion,
native acceleration, venue truth and predictive-value claims are separate.
Apply the existing production-template guidance: explicit units/clocks/source
identity, independent references, bounded evidence-changing checks and stop rules.

Input: one declared ordered source of trades with globally increasing UInt64
sequence, nondecreasing Int64 event and publication nanoseconds, publication >=
event, symbol, positive Int64 price ticks and nonnegative UInt64 quantity lots.
UTC nanoseconds exclude the Int64 NaT sentinel. Config declares price/quantity
scales. Equal times use sequence order; gaps are allowed physical ordinals, not
an assertion of source completeness. Duplicate/backward sequence, late event or
backward publication is rejected, never reordered or silently dropped.

Tick bars count every valid input, including zero quantity; their zero-volume
VWAP is null. Volume bars ignore zero-quantity events for aggregation while
advancing source order. Whole trades are never split. A crossing trade completes
one bar including overshoot; no overshoot is carried into the next bar. Large
trades therefore emit at most one bar. OHLC follows input order; exact quantity
and integer price*quantity sums define VWAP. Aggregate volume/count use UInt64,
notional is capped at 38 decimal digits, and overflow fails before mutation.

No empty interval bars or automatic session resets. Partial tails are explicitly
dropped with accounting or emitted as incomplete only at terminal finish(as_of_ns).
Finish time must be >= last publication; emitted tails are available at finish,
never backdated to the last tick or bar open. Completed bars are available at the
closing trade's publication. Only completed or explicitly finalized bars leave
the builder. After finish, further input is rejected; finishing twice is invalid.

Bound all seen-symbol registry entries, pending output, chunk rows and frame
materialization. No eviction, lossy overflow or unbounded duplicate-ID set. A
trade that would exceed a capacity/arithmetic/order limit remains unconsumed;
accepted prefix state is unchanged by that trade and can be drained/retried.
Chunks retain a successful prefix on failure and report its accepted row count.
Finish must preflight queue capacity for all emitted tails atomically. No sink
callbacks or hidden retained history; caller owns drained outputs and input data.

Implement independent offline symbol partitioning/threshold reference builders,
not a second call into the streaming accumulator. Preserve identical output
ordering and values across arbitrary chunk boundaries, interleaved symbols and
equal times. Bind source/config/availability/row-axis identities into existing
FactorNodeIdentity keys and exercise actual mapped-cache reuse for a nonnull
VWAP projection. Keep integer timestamps/axes outside float-only mapped storage;
reject null VWAP projection instead of inventing zero or losing its row silently.

Independent evidence: hand OHLC/quantity/VWAP; exact Fraction/Decimal checks,
large/zero trades, overshoot/no-split, terminal tails, duplicate/late input,
overflow/capacity rollback/retry, symbol churn, input prefix/future mutation,
chunk invariance, and actual factor-cache invalidation/reuse. Use synthetic owned
fixtures with explicit generation/source hashes; inspect availability of existing
authorized local corpora before claiming real-data pipeline evidence.

Measure full input-adapter -> bars -> downstream summary pipelines for identical
semantics, including source checks, CPU/wall/RSS, output identities and stream
state high-water counts. Compare independent batch and streaming paths; no
predetermined speedup claim. Report unfavorable CPU/memory outcomes and exact
scope. Do not compare tick metrics to different bar semantics as equivalent work.

Ceilings: <=4,096 symbols, <=65,536 pending bars, <=65,536 rows per streaming
chunk, <=200,000 rows for bounded offline reference, <=65,536 rows/64 MiB per
materialized bar frame. Benchmark <=200,000 events/trial, <=5 paired repetitions,
<=120s per process and <=1GiB process RSS; Linux <=4 CPUs/4GiB. Full suite <=10min.
At most three substantive fixes per failure class; stop after required Python
3.10–3.12, Linux, full regression, type/lint/docs and wheel/sdist passes, or a
proved unsupported requirement. No optional advanced bars or C++ optimization.
