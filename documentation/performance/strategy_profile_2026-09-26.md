# General Strategy backtest profile — 2026-09-26

Diagnosis complete; no engine optimization or promotion. The strongest next engine
candidate is deduplicating implementation-source inspection within a single
provenance capture. The original native source and binary remain unchanged.

## Workload and measurement

Used the existing [AAPL example factory](../../examples/notebooks/build_example_strategy.py)
with default overnight-entry, stop and end-of-day exit rules. The entire bundled
`AAPL.csv.gz` contains 7,410 minute bars from 2023-01-03 09:31 through
2023-01-30 16:00. Parameters: `stop_pct=-0.002`, `ret_threshold=0.002`,
starting equity 1,000,000, trade lag 1. Existing trade logging remains enabled.
This exercises the general Python `Strategy.run()` path, distinct from native FIFO.

Five baseline and three cProfile workers ran in fresh processes in the predeclared
order baseline/profile/baseline/profile/baseline/profile/baseline/baseline.
Existing stage telemetry plus two coarse timers measured provenance and result
construction. Imports, output hashing and evidence writes are outside the timers.
Factory time includes file discovery, CSV decoding, feature preparation, lookup
structures and strategy construction. Host: Apple M4, macOS 15.5, Python 3.10.20,
NumPy 2.2.6, Polars 1.44.1. This small example is diagnostic evidence, not an owned
production workload or controlled performance qualification; no cold-cache,
tail-latency, independence or speedup claim is made.

## Baseline wall time

| Boundary | Median, ms | Min–max, ms |
|---|---:|---:|
| Factory load and preparation | 80.779 | 79.466–372.110 |
| Complete `Strategy.run()` | 66.999 | 65.931–72.959 |
| Factory plus run, measured per worker | 147.267 | 146.465–438.041 |
| Provenance capture, inside run | 35.668 | 34.962–37.325 |
| Rules, execution and accounting, inside run | 29.584 | 28.727–33.403 |
| Result construction, inside run | 1.895 | 1.697–2.124 |
| Validation, inside run | 0.027 | 0.024–0.035 |
| Indicators, inside run | 0.018 | 0.017–0.034 |
| Signals, inside run | 0.039 | 0.035–0.047 |

Combined times are calculated within each worker, not by adding stage medians.
The slow first factory observation is retained. Baseline median peak RSS is
106,774,528 bytes. Indicators and signals are cheap inside run because this
example prepares their arrays in the factory; their full cost is not zero.

## Attribution

Provenance consumes approximately 53% of baseline run time. A separate inspection
pass records **30 source-inspection attempts for 12 distinct target objects**:
17 successful reads and 13 expected failures for opaque builtin/NumPy types.
Repeated targets include `PriceFuncDict` five times and `VectorSignal` three times.
The instrumented provenance manifest exactly matches the ordinary manifest.
Source inspection and its source/AST scanning dominate the profiled capture.

A separate factory profile attributes 80.306 ms of 95.395 ms to recursive
`find_in_subdir(".", "AAPL.csv.gz")`, including 4,969 `scandir` calls; CSV decoding
itself takes 3.554 ms. These are perturbed diagnostic times, not baseline estimates.
An explicit path relative to the example file is a separate setup candidate.
Directory-search cost depends on the local repository contents.

The three cProfile runs have a median complete run time of **132.387 ms**, versus
66.999 ms without cProfile. Use these to locate work, not estimate savings.
Cumulative times overlap: nested rows must not be added together.

| Function | Calls/run | Median profiled cumulative time, ms |
|---|---:|---:|
| `Strategy.run_rules` | 1 | 60.997 |
| `Strategy._sim_market` | 7,410 | 37.062 |
| `SimpleMarketSimulator.__call__` | 7,410 | 4.996 |
| `Strategy._get_orders` | 2,005 | 8.939 |
| `Account.position` | 2,005 | 6.026 |
| `Strategy._update_current_orders` | 16,825 | 4.241 |
| `Account.add_trades` | 20 | 3.967 |
| `Account.calc` | 11 | 0.779 |
| `PriceFuncDict.__call__` | 40 | 0.141 |

## Next candidates

1. Deduplicate source inspection/hash lookup by implementation target within each
   provenance capture, while describing current parameters, registrations and
   unresolved values as before. Do not cache a complete run manifest. Verify exact
   identity parity, changed-component behavior and exception handling; screen
   complete backtest time before retaining anything. Savings remain unmeasured.
2. Replace recursive discovery in this example with an explicit input path. This
   addresses example setup, not a general engine bottleneck.
3. Investigate repeated idle simulation and pending-order work: 7,410 simulation
   calls produce only 20 trades. Arbitrary callbacks may observe empty order lists
   or update state, so skipping them requires a supported contract or a safe path
   limited to known builtins. Preserve expiry, trade lag and failure semantics.

Result construction and direct trade accounting are lower priorities here.
Provenance is largely setup work: its 53% share on this short example must not be
extrapolated to a million-event or dense-fill backtest.

## Verification and evidence

All eight workers produced identical IPC digests and exact values/schema/order for
all nine result frames (72 frame comparisons), identical non-timing telemetry,
20 proposed/accepted/filled orders and 20 trades. No orders remain open, cancelled
or rejected. Terminal position is zero; net P&L is 2,833.1859999998906 and equity
1,002,833.1859999999. A separate sum of signed trade cash flows reconciles both
within an absolute 1e-8 tolerance. This checks profiler transparency and accounting
reconciliation, not an independent oracle for the strategy's trading decisions.
All 66 recorded source, binary, dependency-lock and input identities remain unchanged.

The [evidence manifest](strategy_profile_2026-09-26/manifest.json) covers
[analysis](strategy_profile_2026-09-26/analysis.json),
[verification](strategy_profile_2026-09-26/verification.json), diagnostic scripts,
and an archive of worker records, frames, profiles, logs and source snapshots.
Original evidence: `/Users/jkm0607/Projects/gambit-evidence/strategy-profile-2026-09-26`.
Input and native binary are referenced by digest rather than duplicated.
