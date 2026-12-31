# SP-07: stream sparse portfolio heartbeats — 2026-12-31

**Implemented and retained locally.** Complete portfolio runs improve **79.39%**
for 32 disjoint strategies and **89.49%** for 64; peak process RSS falls **20.25%**
in the larger case. Overlapping, aligned, single-strategy and narrow-window
controls also improve. All financial tables, input/configuration provenance,
terminal state and heartbeat traces agree across 120 paired workers.
These synthetic local results do not qualify production or clear existing CI/
dependency release blockers.

## Implementation and preserved behavior

`Portfolio._generate_order_iterations` prepares every selected strategy, then
returns a stream of `(strategy, original_index)` events. A heap holds one next
heartbeat per active strategy, ordered by timestamp and selected-strategy rank.
Equal timestamps therefore preserve selected order. Identical grids use a direct
shared-index loop, including the single-strategy case. `run_rules` consumes the
stream directly, removing both repeated unions/dense cross-grid indexes and the
scan of every inactive strategy at each union timestamp.

All selected grid heartbeats inside the inclusive dispatch window remain
observable, including those with no rule bucket. This preserves pending-order
fills, callbacks and valuation. Strategy preparation still completes before the
first dispatch; date validation, selected-name deduplication, stage-graph
validation, exception propagation and final account-calculation order remain.
The existing Strategy rule-mask convention at an exact end boundary is untouched.
Portfolio still performs its final account calculation even if no heartbeat was
dispatched or a strategy's `run_final_calc` flag is false.

Public methods/signatures/results are unchanged. The **private**
`_generate_order_iterations` return contract intentionally changes from a dense
`(union, per_strategy_indexes)` tuple to an event iterator; its consumer,
doctest and one direct private fixture are updated explicitly. No single-strategy
execution, FIFO, return aggregation, native/GIL or result-bundle code changes.
Notebook marker lines are preserved byte for byte.

Heap state is O(strategy count) rather than O(strategies × union timestamps),
with O(events log strategies) dispatch. Common-unit grids use integer views of
existing read-only timestamps. Mixed units use NumPy's common datetime dtype and
may allocate O(total input timestamps) conversion storage; this remains separate
from the heap and avoids dense cross-grid storage. Aligned-grid equality checks
can use a temporary array proportional to a grid's length. No constant-memory
claim is made for that comparison or mixed-unit normalization.

## Baseline profile and scheduler memory

The original 32 × 512 disjoint profile spends 0.313 s of a 0.490 s profiled run
inside `Portfolio.run_rules` itself, predominantly testing inactive strategies.
The material opportunity is complete scheduling/dispatch, not just union setup.
Profiles include observation/cProfile overhead and are not the paired speed
comparison below. Initial baseline profiles include portfolio INFO logging;
main campaign workers disable it equally at logger `pq`.

A separate tracemalloc probe uses the actual scheduler with no-op strategy
preparation, measures retained storage before consuming events, then checks the
heartbeat count. It separates scheduler allocation from strategy/account state.

| Grid | Original dense union/index bytes | Retained traced bytes before → after |
|---|---:|---:|
| 32 × 512 disjoint | 4,325,376 | 4,332,568 → 8,784 |
| 32 × 512 partially overlapping | 540,672 | 547,864 → 8,784 |
| 32 × 512 aligned | 135,168 | 142,360 → 912 |
| 1 × 4,096 | 65,536 | 66,352 → 616 |

The candidate allocates no dense union/index arrays. For the 64 × 1,024 disjoint
fixture, the old array dimensions imply 32.5 MiB of such arrays (a size derivation,
not an extra allocation trial); complete measured RSS falls by 31.21 MiB.
See [scheduler-memory results](portfolio_merge_2026-12-31/scheduler-memory.json)
and the compressed before/after profile logs.

## Complete portfolio measurements

Starting revision: clean `production-io-admission` at
`3de98630fb3cd876d81ebba4384d204137cf75e5`. The
[verification plan](portfolio_merge_2026-12-31/verification.md) declared the
rubric and ceilings using the production project template's bounded verification
guidance. Implementation is under owner task authority; independent financial
review and existing release approvals remain separate.

Both frozen **full actual packages** differ only in `portfolio.py`; native
binaries, other Python modules and dependencies match. Each worker asserts that
module's digest. CPython 3.10.20, NumPy 2.2.6 and Polars 1.44.1 on arm64 macOS;
Polars/OpenBLAS thread counts are one, GC remains enabled, and optional trade/
portfolio logging is disabled equally.

| Source identity | SHA-256 |
|---|---|
| Original `portfolio.py` | `8e0c7f2b094d0c3cad65d6db0343fca52bf5d638be6b579590f3ffcb510f770f` |
| Candidate `portfolio.py` | `8a5466ef0f9bbaf5c7fae6ade5ef57b1316403028bcd80924c6ce8d523cc2607` |

[Before inventory](portfolio_merge_2026-12-31/identity-before.json),
[after inventory](portfolio_merge_2026-12-31/identity-after.json),
[original source](portfolio_merge_2026-12-31/original-portfolio.py.txt),
[minimal implementation patch](portfolio_merge_2026-12-31/implementation.patch)
and the [measurement lock](portfolio_merge_2026-12-31/measurement-uv.lock)
retain reproducibility. Separate dependency updates described below occur **after**
this campaign; they contribute no measured speed gain.

One main campaign: **ten alternating fresh-process pairs per six cases, 120
workers, 90.86 seconds**. Every worker stays within 60 seconds/512 MiB aggregate
RSS, and the campaign stays within 300 seconds. No confirmation or selective
replacement campaign was needed. Builds/checks finish before main timing.

Each worker builds a real portfolio outside the run timer, then times complete
`Portfolio.run`: indicators, signals, rule preparation, every heartbeat,
intermittent market fills, FIFO, fees/commission, valuation and final accounting.
Strategy construction and execution-provenance capture are separately timed.
A callback observer records every dispatched heartbeat inside the timer; this
observation overhead is included equally in both variants. Exports, independent
trace construction/checking and hashing happen after timing.

Each strategy uses multiplier 10, initial equity 10,000, lag 1, commission 0.01
and fee 0.005 per unit. Signals every 64 grid points alternate unit buys/sells;
fills occur on subsequent no-rule heartbeats. Expected trade counts, final flat
positions and equity reconcile independently. The bounded-window control has no
scheduled fills and still visits all its bounded heartbeats and calculates final
equity. Overlap groups of eight strategies share a grid; aligned grids all
share timestamps. The large sparse case dispatches 65,536 actual heartbeats.

All nine detached result frames per strategy, account P&L, roundtrips, combined
portfolio returns, indicator arrays, terminal states and complete input/
configuration/execution provenance snapshots match. Capture timestamps and
measured durations are outside equality. Portfolio implementation is bound by
the experiment's source inventory; current strategy provenance does not itself
fingerprint the enclosing Portfolio scheduler.

**Wall/CPU units are ms per complete portfolio.** RSS is process high-water through verification/hash export,
including imports, construction, callback traces and the complete run;
the final stdout JSON serialization follows that sample. The supervisor also
records sampled aggregate RSS over the full worker lifetime. Neither is an
incremental scheduler allocation measurement. Values are medians
of fresh-worker results; positive improvement means less wall time.

| Case | Wall before → after | Wall improvement | CPU before → after | Peak RSS MiB before → after |
|---|---:|---:|---:|---:|
| disjoint32 | 386.830 → 79.738 | 79.39% | 386.822 → 79.184 | 96.461 → 92.289 |
| disjoint64 | 2862.289 → 300.703 | 89.49% | 2861.716 → 300.696 | 154.094 → 122.883 |
| overlap32 | 118.897 → 80.773 | 32.07% | 118.889 → 80.767 | 92.141 → 93.281 |
| aligned32 | 89.072 → 75.847 | 14.85% | 89.072 → 75.847 | 92.305 → 91.617 |
| single | 21.847 → 18.940 | 13.31% | 21.846 → 18.940 | 81.836 → 82.000 |
| bounded32 | 15.928 → 3.171 | 80.09% | 15.928 → 3.171 | 84.195 → 83.883 |

Every complete-run wall/CPU median improves. The largest median RSS increase is
1.14 MiB (1.24%) in overlapping grids; all memory controls meet the declared 5%
tolerance. Construction/setup changes range from 0.75% faster to 2.16% slower,
within the declared 10% setup threshold. The primary disjoint full run exceeds
the 20% adoption threshold, so the candidate is retained. These six bounded
fixtures are not a universal portfolio capacity or latency guarantee.

[Campaign identities](portfolio_merge_2026-12-31/campaign/campaign.json),
[all compact observations](portfolio_merge_2026-12-31/campaign/rows.json),
[summary](portfolio_merge_2026-12-31/campaign/summary.json), and
[harness](portfolio_merge_2026-12-31/benchmark.py) retain complete results.
All 120 raw worker outputs and eight profiles are **losslessly gzip-compressed**;
[compression identities](portfolio_merge_2026-12-31/compression.json) bind their
decoded bytes and the final manifest binds stored artifacts. Full synthetic
outputs are retained in each compressed log without duplicating them in rows.json.

Reproduce using the frozen measurement environment and fresh output paths:

```sh
python documentation/performance/portfolio_merge_2026-12-31/snapshot.py --baseline documentation/performance/portfolio_merge_2026-12-31/original-portfolio.py.txt --output /tmp/sp07
python documentation/performance/portfolio_merge_2026-12-31/benchmark.py --before /tmp/sp07/before --after /tmp/sp07/after --output /tmp/sp07/results
python -m pytest tests/test_portfolio.py tests/test_portfolio_merge.py tests/test_sparse_strategy.py
make check
```

## Correctness and release artifacts

- **36 new acceptance cases** compare against independently sorted events across
  200 seeded grid/window combinations, including pre-epoch, mixed-unit,
  disjoint/overlap/aligned/single grids and shuffled selected order. Additional
  cases verify lagged fills with no rule bucket, fees/multipliers, partial/no-event
  windows, final calculation despite `run_final_calc=False`, duplicate-name tie
  order, invalid/empty selections, preparation MemoryError and dispatch failure.
- Both original and candidate pass the same **49 independent-event/sparse-strategy
  tests**. Candidate passes **57 focused portfolio tests**. The one pre-existing
  private dense-return fixture intentionally changes with the private helper;
  public behavioral comparisons work against either representation.
- Before dependency updates, full `make check` passes **2,474 tests**. After them,
  the frozen gate passes **2,448 with 26 optional PyArrow tests skipped**, plus
  coverage policy, all **10/10 financial mutations**, lint/types, native warnings,
  Sphinx, notebook/source cleanliness, build, Twine and artifact inventory.
  Frozen sync removes previously manual PyArrow, so the 26 optional replay tests
  separately **pass all 26** with the same PyArrow 25.0.1, without adding a runtime extra.
- The wheel independently passes the **57 focused tests** and full disjoint/aligned
  portfolio fixtures; their outputs/provenance match the campaign. Wheel and
  sdist `portfolio.py` match the measured source; the later typing-only fix is
  recorded below. No native algorithm changes in
  SP-07, so no new native sanitizer qualification is claimed.

See [original-package tests](portfolio_merge_2026-12-31/baseline-tests.log),
[focused tests](portfolio_merge_2026-12-31/focused-tests.log),
[initial gate](portfolio_merge_2026-12-31/make-check.log),
[final gate](portfolio_merge_2026-12-31/make-check-final.log),
[optional replay tests](portfolio_merge_2026-12-31/optional-replay-tests.log),
[wheel identity/results](portfolio_merge_2026-12-31/wheel-smoke.json), and
[wheel tests](portfolio_merge_2026-12-31/wheel-tests.log).

## Separate audit remediation and remaining CI blockers

The user-linked [prior audit](https://github.com/joshuamyers22/gambit/actions/runs/52906940314/job/163794991020)
reports 12 advisories in Bleach, Soup Sieve and Tornado. Targeted lock updates
change **only Soup Sieve and Tornado package names**; supported Python constraints
select compatible branches:

| Package | Older compatible branch | Modern branch |
|---|---|---|
| Soup Sieve | 2.9.2 → 2.10 below Python 3.11.5 | 4.1.6 at Python ≥3.11.5 |
| Tornado | 6.5.8 → 6.5.10 below Python 3.11 | 6.6.2 at Python ≥3.11 |

The audit remains **strict and failing**: Python 3.10 reports **eight** advisories;
current Python 3.11 and 3.12 each report **one**, Bleach
[GHSA-g75f-g53v-794x](https://github.com/mozilla/bleach/security/advisories/GHSA-g75f-g53v-794x).
Its upstream advisory lists no patched release. The older compatible branches
retain additional findings; selecting a newer incompatible release or dropping
supported Python versions is not silently substituted for a fix. The modern
patches address the
[Soup Sieve descendant-selector issue](https://github.com/facelessuser/soupsieve/security/advisories/GHSA-mmhr-3c5m-f64f)
and [Tornado redirect issue](https://github.com/tornadoweb/tornado/security/advisories/GHSA-5cjw-f85j-cv6r).

CI now audits all three supported Python lines explicitly, preserves the existing
`dependency-audit` job identity, and aggregates failures so the first failing
version cannot hide later results. `make audit AUDIT_PYTHON=3.10` (or 3.11/3.12)
selects the auditor interpreter explicitly; default is 3.12. No advisory is
ignored, no gate is disabled, and no platform-support policy is changed.
Trusted HTML export/selector/event-loop smokes pass on Python 3.10 and 3.12.
The actual CI shell command also passes all-pass and first/middle/last-failure
functional checks, verifying that every version runs and any failure propagates:
[audit-loop evidence](portfolio_merge_2026-12-31/audit-loop-smoke.json).
See [dependency disposition](portfolio_merge_2026-12-31/dependency-disposition.json),
[audit 3.10](portfolio_merge_2026-12-31/audit-explicit-310.log),
[audit 3.11](portfolio_merge_2026-12-31/audit-explicit-311.log),
[audit 3.12](portfolio_merge_2026-12-31/audit-explicit-312.log), and the dependency
smoke logs/harness. Dependency/release owners must resolve the remaining findings.

The starting SP-06 revision also has Linux native/integration SIGSEGV failures
in tick-factor processing, observed before this merge implementation. The
[prior integration trace](portfolio_merge_2026-12-31/prior-integration-failure.log)
and [native trace](portfolio_merge_2026-12-31/prior-native-failure.log) retain
that evidence. No tick/native source change or failure bypass is part of SP-07;
root cause and hosted retest remain native-owner work. Local passes cannot clear
those blockers. Source-matched CI, independent financial review and release
approval remain separate from the local SP-07 adoption decision.

The [final audit](portfolio_merge_2026-12-31/final-audit.json) verifies the patch,
source inventories, all decoded output hashes, resource/rubric results and
[stored artifact checksums](portfolio_merge_2026-12-31/manifest.json).

## Hosted typing follow-up — 2026-12-31

Hosted Python 3.11/3.12 checks found a missing type annotation for `times` that
local Python 3.10 typing did not require. The list now explicitly uses
`list[np.ndarray]`. Mypy passes all 59 source files under locked Python
3.10/3.11/3.12 environments; all 57 focused portfolio tests and Ruff pass.
Compiled runtime bytecode/constants/names/flags are identical before and after,
so no new performance campaign is warranted for this annotation-only change.
The original campaign, inventories, wheel and final-audit records remain evidence
for the measured source. Apply the
[typing follow-up patch](portfolio_merge_2026-12-31/typing-followup.patch) after
the implementation patch for the current source; the
[follow-up identity/check record](portfolio_merge_2026-12-31/typing-followup.json)
binds both hashes and the hosted failure evidence. Hosted retest remains separate.
