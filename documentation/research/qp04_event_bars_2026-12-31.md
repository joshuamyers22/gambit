# QP-04: bounded streaming event bars — 2026-12-31

QP-04's requested first slice is implemented and locally verified: tick-count
and whole-trade volume bars, independent batch parity, integer nanosecond
publication, bounded online state/output, existing-cache integration and measured
pipeline tradeoffs. Baseline: `b995b00`. The owner's task supplies implementation
authority; actual source/publication assumptions and production/replay promotion
remain separate. See the [verification contract](qp04_event_bars_2026-12-31/verification.md),
[review/findings](qp04_event_bars_2026-12-31/review.md) and
[API guide](../source/event_bars.rst). Existing time resampling is unchanged.

## Declared first-slice policies

| Policy | Implemented behavior |
| --- | --- |
| Threshold | Tick count of valid records or exact integer quantity lots, independently per symbol |
| Overshoot/splitting | Retain the complete crossing trade; no trade splitting or carry; at most one completed bar per input |
| Zero quantity | Counts and affects OHLC in tick bars; null VWAP if volume is zero. Ignored for volume aggregation while advancing source order |
| Partial tail | Explicitly drop with count/volume accounting, or emit incomplete only at terminal `finish(as_of_ns)` |
| Empty/session interval | No synthetic empty bars or implicit session reset |
| Duplicate/late record | Reject nonincreasing global sequence, decreasing event time or decreasing publication; no reorder/drop policy |
| Equal event times | Preserve strictly increasing source sequence |
| Availability | Complete bars at closing declared publication; incomplete tails at explicit terminal time, never opening time |
| Arithmetic | Positive Int64 price ticks, nonnegative UInt64 quantity lots, declared scales, exact 38-digit-capped notional, one rounded rational VWAP division |

`EventBarTrade` and `EventBarConfig` establish the input/unit boundary. Source ID
and SHA-256 attest a corpus/manifest revision; the builder does not verify an
external file or recover missing observed publication times. One ordered source
uses globally increasing UInt64 physical ordinals, nondecreasing UTC Int64
event/publication nanoseconds and publication >= event. Gaps do not prove source
completeness. Int64 minimum is rejected as NaT. Float/bool/invalid quantities,
timestamps and scales fail explicitly.

`StreamingEventBarBuilder` holds one aggregate per registered symbol and a bounded
pending-output queue, without a source-history list or an unbounded duplicate-ID
set. It caps all seen symbols, including those without open bars, preventing
churn from silently resetting state. Closing into a full queue rejects the trade
before mutation; draining permits exact retry. Chunks expose their accepted
prefix through `EventBarBatchError.accepted_rows`. Finish preflights every tail
without partial finalization. Unexpected allocator/process failure is outside
that declared failure-atomic contract. Caller-held input/drained outputs and
external readers have their own memory responsibilities.

Hard caps are 4,096 registered symbols, 65,536 pending bars, 65,536 rows per input
chunk, and 65,536 rows/64 MiB per materialized bar frame. The independent offline
reference caps source rows at 200,000. Counters and aggregate integer widths are
checked; `metrics` retains conservation totals and state/queue high-water marks.
No open OHLC values are returned before a threshold closure or explicit finish.

## Reference, causality and cache use

`build_event_bars` groups validated source records per symbol, partitions thresholds
independently, then reduces partitions. It never calls the online accumulator.
Hand OHLC/volume/notional and Fraction VWAP cases supplement common value-object
validation. Streaming/reference output agrees across modes, zero/large trades,
interleaving, equal timestamps, tail policies and chunk sizes. Prefix/future
mutation tests preserve already published values. A 10,000-record stress check
demonstrates bounded pending/registry high-water state and complete conservation.

`bars_to_frame` retains exact integer axes/prices/volume, Decimal(38,0) notional,
source/configuration identities and nullable physical VWAP. Global emission
order and per-symbol bar numbering are explicit; terminal tails follow completed
bars in last-contributing-sequence order.

`event_bar_vwap_factor_node` reuses `FactorNodeIdentity`, `PolarsFactorNode` and
the existing mapped executor/store. Cache keys bind source, full configuration/
policy, complete bar fingerprint and exact ordered availability axis. Mapped
values contain only nonnull Float64 VWAP. Integer nanosecond timestamps and
symbols remain external; zero-volume/null projection is rejected without invented
zero values or silent row removal. Actual first-write/second-read mapped reuse
and source/configuration/publication invalidation are verified.

A caller NumPy-buffer mutation regression identified a deferred-computation alias
under a fixed key. The projection now captures detached values; the regression
fails before and passes after correction. The final full/platform/wheel checks
include this ownership boundary. General concurrent caller mutation remains
outside the single-owner contract.

## Verification

| Check | Result |
| --- | --- |
| macOS arm64 Python 3.10 full suite | 2,796 passed, 26 optional skips; 86% coverage; required component floors pass |
| macOS Python 3.10 event bars/cache/factor/public subset | 67 passed |
| macOS Python 3.11 and 3.12 event bars/cache/public subset | 36 passed each; actual mapped reuse included |
| Linux x86_64 Python 3.12.14 event bars/cache/factor/public subset | 67 passed |
| Final built macOS cp310 wheel event bars/cache/public subset | 36 passed outside checkout |
| Explicit three-module/full mypy; Ruff | Pass |
| Strict Python 3.12 Sphinx; notebook cleanliness; native warnings; frozen lock | Pass |
| Final wheel/sdist, Twine and artifact verifier | Pass; four changed/new package module bytes match current source |

The full suite retains two existing expected singular-design warnings from
QP-03. A stale local Python 3.12 native extension initially lacked TickBatchLease
and skipped one cache check. Its prior hashes/binaries were saved outside Git;
rebuilding unchanged current native source allowed the complete test to pass.
No C++ source change or native bar algorithm is introduced. Local Linux evidence
uses a bounded disposable amd64 container under emulation; it is not hosted CI
or portable release qualification.

The [owned two-symbol example](../../examples/research/event_bars.py) retains
[synthetic trades](qp04_event_bars_2026-12-31/example/trades.csv),
[tick bars](qp04_event_bars_2026-12-31/example/tick_count.csv),
[volume bars](qp04_event_bars_2026-12-31/example/volume.csv), exact Arrow tables,
terminal/configuration/source identities and
[conservation/parity receipt](qp04_event_bars_2026-12-31/example/receipt.json).
macOS source, final wheel and Linux receipts agree exactly, including Arrow hashes
and bar values. These are synthetic method fixtures, not trading-performance claims.

## Owned whole-pipeline measurements

[Benchmark](../../benchmarks/event_bars.py) scope: fixed-point Parquet source
checksum/decode -> validated bars -> exact causal-axis VWAP-change feature and
complete output fingerprints. Offline reference and streaming use identical
semantics. Peak RSS includes interpreter/imports, source decoder and caller-owned
collected output; it is not merely accumulator memory. Source checks warm the
input cache; no cold-I/O claim is made. Full raw-archive verification/conversion
is a separately recorded preparation step, not included in these timings.

Workloads are a declared 200,000-event/four-symbol synthetic source and the first
200,000 BTCUSDT September 2025 trades from the existing authorized local corpus.
The original Parquet checksum matches its retained receipt:
`17bcd58a46ee3936ba65249221563e8e7b37ab12c32ca97415dd781658835058`.
Prices/quantities are normalized exactly through Decimal into cents and 1e-8 BTC
lots. The trade-only sample has no observed receive/publication column; its
publication equals event time under an explicitly declared zero-delay analytic
convention. It does not qualify observed latency, QP-05/FIFO or the full month.
Raw/normalized market data stays outside Git; only provenance hashes and aggregate
pipeline evidence are retained.

Qualifying results use two fresh-process pairs per dataset/mode, alternated
batch/stream and stream/batch, after other verification jobs finished.
POLARS_MAX_THREADS, OPENBLAS_NUM_THREADS and OMP_NUM_THREADS are one. Three earlier
exploratory pairs overlapped verification jobs and are retained but excluded from
qualifying claims. Total five pairs respect the declared ceiling. The two
controlled repeats are descriptive engineering measurements, not confidence
intervals, pinned-core/frequency-control evidence or general fleet guarantees.

| Workload | Bars | Batch wall/CPU (s) | Stream wall/CPU (s) | Batch peak MiB | Stream peak MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| Synthetic tick count 100 | 2,000 | 0.4166 / 0.3969 | 0.7162 / 0.7233 | 184.6 | 93.4 |
| Synthetic volume 400 lots | 2,130 | 0.4013 / 0.4016 | 0.7154 / 0.7226 | 180.1 | 94.2 |
| BTC sample tick count 100 | 2,000 | 0.3777 / 0.3776 | 0.7129 / 0.7199 | 190.4 | 94.3 |
| BTC sample volume 1 BTC | 893 | 0.3478 / 0.3481 | 0.6864 / 0.6934 | 185.2 | 89.4 |

All complete bar and downstream fingerprints match. Streaming reduces measured
peak RSS by about 48–52%, with 1.72–1.97x higher wall time. This slice adopts a
bounded-state interface and records that memory/CPU tradeoff; it does not claim
a throughput improvement or change existing resampling/cache defaults. The final
cache-ownership correction is outside the timed Parquet/bar/downstream path;
its timed source code and inputs remain unchanged.

See [controlled campaign](qp04_event_bars_2026-12-31/performance/campaign.json),
[input/provenance manifest](qp04_event_bars_2026-12-31/performance/input-manifest.json)
and [timing disposition](qp04_event_bars_2026-12-31/performance/run-disposition.json).
Each worker has a 120-second outer timeout and checks its peak RSS against 1 GiB;
the recorded maxima are below that ceiling. The optional benchmark reader uses
the recorded Polars collect_batches API and an isolated worker process because
that wrapper has no public stop/close method. No unstable reader dependency is
added to core bar processing.

The [evidence manifest](qp04_event_bars_2026-12-31/manifest.json) binds source,
test, example, script, log and built-artifact identities. All 14 deferred
stabilization files' original content is preserved; FEATURE_STATUS adds only
the task's research row on top of earlier research rows and that content. See
[preservation verification](qp04_event_bars_2026-12-31/preservation.json).
Stabilization, actual data-owner review, advanced modes, predictive-value claims
and production promotion remain separate. QP-05's quote/trade corpus and
deterministic replay clock remain the next unstarted data/native item.
