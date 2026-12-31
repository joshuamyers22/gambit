# SP-06: fuse causal point-in-time queries — 2026-12-31

**Implemented and retained locally.** Fifty prior reads improve **33.33% at
1,000 rows** and **36.22% at 10,000 rows**. Complete 24-heartbeat traded strategies
improve **9.90% and 12.76%**, respectively. All compared read results, nine
strategy result tables, indicators, counters and input/configuration identities
agree. No median wall/CPU/RSS control regresses beyond the declared tolerance.
These are local synthetic-workload results, not a universal backtest speedup or
production approval.

## Implementation and ordering

`PointInTimeMarketData._eligible` now constructs a single lazy
filter → sort → ordered unique → collect query. Sorting by observation,
availability and revision before `keep="last"` still chooses each observation's
latest causally available publication. Surviving rows retain observation order,
so the second observation sort is redundant. Ordered duplicate removal preserves
input row order under the documented
[Polars `unique` contract](https://docs.polars.io/api/python/stable/reference/lazyframe/api/polars.LazyFrame.unique.html),
and independent tests verify it on shuffled/chunked revision inputs.

Prior reads pass an internal unbounded lower endpoint instead of querying the
dataset-wide minimum on every call. Omitting a lower bound includes exactly the
same possible rows; public exact/window reads retain their bounds. Public
signatures, inclusive publication/windows, latest-revision semantics, schema,
validation/errors/warnings, stale-age calculation, detached frame ownership and
dataset fingerprints are unchanged. There is no mutable cache, index, future
revision precomputation, native/GIL change or new public API.

Actual native Polars collection counts per 50 public calls:

| Read | Before | After |
|---|---:|---:|
| Exact | 200 | 50 |
| Prior | 250 | 50 |
| Window | 200 | 50 |

The counter uses cProfile's `PyLazyFrame.collect` calls outside timing. Polars
1.44.1's eager path bypasses public `LazyFrame.collect`, so monkeypatching only
that public method would miss baseline work. The retained harness counts the
native operations and asserts the counter exists.

## Provenance and reproducibility

Work started Dec 30 and completed Dec 31 in America/Indiana/Indianapolis. Artifacts
retain the starting-date directory. Starting revision:
`0769ce4432fa39c7ab9d3d6298c2dbe770c5d904`, clean `production-io-admission`.
The [predeclared verification plan](point_in_time_2026-12-30/verification.md)
uses the production project template's bounded verification loop and causal-data
guidance. Implementation is under the repository owner's task authority;
independent financial/release review remains separate.

Both variants freeze the **full actual package**, with identical native binaries,
Python modules and dependencies except `market_data.py`. Each worker asserts
that module's SHA-256. Inventories are retained for
[before](point_in_time_2026-12-30/identity-before.json) and
[after](point_in_time_2026-12-30/identity-after.json), together with the
[original source](point_in_time_2026-12-30/original-market_data.py.txt) and
[implementation patch](point_in_time_2026-12-30/implementation.patch).

| Identity | SHA-256 |
|---|---|
| Original `market_data.py` | `f712adcb015feb4457663ce95df01c81a8d30a7ec88313b54e69c20cf3daa551` |
| Candidate `market_data.py` | `29062c0b36cfd7cb15d79ee4c49c07664e0e50e68e280d3e8a17e42493f35d17` |

Measurements use CPython 3.10.20, Polars 1.44.1 and NumPy 2.2.6 on arm64 macOS.
Polars and OpenBLAS thread counts are fixed to one in both variants; GC is left
enabled. Synthetic data has ten symbols, two fields, two publication revisions
per observation, shuffled rows and occasional 30-second initial-publication
lags. Corrected publications arrive three minutes later. Queries vary symbol,
field and heartbeat in a deterministic non-monotonic order.

Input/configuration provenance is identical. Complete execution provenance is
also retained for every strategy worker: it **correctly changes** the
`PointInTimeMarketData` class-source digest and resulting run fingerprint.
Comparison permits precisely that expected implementation digest change; it
does not suppress unexpected provenance differences or claim identical code
identity. Capture timestamps and measured stage durations are naturally outside
financial output equality.

To reproduce in a frozen development environment using fresh output paths:

```sh
python documentation/performance/point_in_time_2026-12-30/snapshot.py --output /tmp/sp06 --baseline documentation/performance/point_in_time_2026-12-30/original-market_data.py.txt
python documentation/performance/point_in_time_2026-12-30/benchmark.py --before /tmp/sp06/before --after /tmp/sp06/after --output /tmp/sp06/results
python -m pytest tests/test_point_in_time_data.py tests/test_point_in_time_query.py
make check
```

## Complete-read and full-strategy measurements

One campaign, **160 fresh workers**, ten alternating pairs per eight cases,
**38.28 seconds**. All workers remain within 60 seconds/512 MiB aggregate RSS;
the campaign remains within 300 seconds. No confirmation rerun or selective
replacement was needed. Harness preflight failures are retained separately and
are not observations from the main campaign.

Each read worker times five complete 50-call loops and reports its median;
output serialization and the separate profile run occur after timing. Each
strategy worker times two fresh **24-heartbeat `Strategy.run` calls**, including
causal indicator evaluation, signals/rules, 24 real simulated fills, FIFO,
valuation and detached result creation. Price adapter and indicator both use
prior reads with a two-minute maximum age. The contract multiplier is 10 and
commission is 0.01 per unit, with alternating unit buy/sell orders and optional
trade logging disabled equally. Independent expected prices, final flat
position and equity reconcile. The last run's nine full result tables,
indicators, counters and provenance are exported/hashed after timing.

Dataset construction, strategy setup and fixture generation precede these
operation timers. Dataset construction and strategy setup are recorded
separately. RSS is **whole-process peak**, including imports, fixture/dataset,
operations, separate profiling and output export; it is not incremental lookup
storage. Values below are medians of worker medians; wall/CPU units are **ms per
50 reads or per complete strategy run**, and RSS is MiB.

| Case | Wall before → after | Wall improvement | CPU before → after | Peak RSS before → after |
|---|---:|---:|---:|---:|
| exact_1000 | 6.731 → 5.964 | 11.40% | 7.411 → 6.235 | 76.992 → 77.102 |
| exact_10000 | 7.312 → 6.259 | 14.41% | 7.951 → 6.550 | 79.734 → 80.047 |
| prior_1000 | 7.823 → 5.216 | 33.33% | 8.507 → 5.544 | 77.602 → 77.844 |
| prior_10000 | 9.111 → 5.810 | 36.22% | 9.798 → 6.148 | 82.086 → 82.344 |
| window_1000 | 6.181 → 5.506 | 10.93% | 6.870 → 5.828 | 77.648 → 77.734 |
| window_10000 | 7.119 → 6.121 | 14.02% | 7.805 → 6.473 | 80.383 → 80.500 |
| strategy_1000 | 32.812 → 29.565 | 9.90% | 33.664 → 30.009 | 82.633 → 82.719 |
| strategy_10000 | 34.503 → 30.101 | 12.76% | 35.354 → 30.533 | 85.383 → 85.383 |

Every wall/CPU operation median improves. The largest median RSS increase is
**0.313 MiB (0.392%)**, on exact 10,000-row reads. Dataset construction changes
range from 1.17% faster to 2.75% slower; strategy setup changes from approximately
0.674 to 0.675 ms at 1,000 rows and 0.671 to 0.673 ms at 10,000 rows. Setup controls
stay well within the declared 10% investigation threshold.

The primary prior-read improvement exceeds the declared 25% threshold at both
sizes, native collection count is one/read, and no wall/CPU/RSS operation control
regresses beyond 5%. Fusion therefore satisfies the rubric; an immutable index
or bounded adapter cache is **deferred until an owned larger workload justifies
it**. The implementation still scans/filter/sorts eligible rows, so this does
not establish constant-time lookups or a large-data capacity guarantee. Earlier
survey absolute timings used a different diagnostic; compare only these matched
before/after packages for the adoption claim.

[Campaign and frozen identities](point_in_time_2026-12-30/campaign/campaign.json),
[all observations and outputs](point_in_time_2026-12-30/campaign/rows.json),
[summary](point_in_time_2026-12-30/campaign/summary.json),
[strategy setup summary](point_in_time_2026-12-30/strategy-setup-summary.json),
[harness](point_in_time_2026-12-30/benchmark.py) and all 160 raw worker logs are
retained. Input/result hashes agree in every before/after worker.

## Correctness and artifact checks

Both actual packages pass the same **33 causal tests**. Eleven new cases use a
plain-Python publication-selection oracle on empty/single/multiple-observation
frames, pre-epoch and modern timestamps, multiple symbols/fields, shuffled and
chunked rows, three differently labelled revisions, delayed publications,
missing reads, exact/prior/window queries, inclusive age limits and all stale
policies. Forward/backward/repeated requests, future-first queries and future
publication perturbations cannot change earlier selections. Mutating constructor
or returned frames cannot change subsequent results or dataset fingerprints.
Existing tests cover delayed releases, missing policies, adapter baskets,
indicator stages, automatic input provenance and the executable example.

The final full `make check` passes **2,438 tests**, 10/10 financial mutation
controls, lint/types, coverage policy, native warning audit, Sphinx, source/
notebook cleanliness, wheel/sdist build, Twine and artifact inventory. The initial pass, CI-policy selector failure and final complete pass are all
retained; the final gate includes the CI prerequisite below. No native
algorithm changed in SP-06, so a new native sanitizer speed experiment is not
claimed. The packaged wheel passes the same 33 causal tests and the 10,000-row
full-strategy fixture; its complete outputs match the campaign. Both wheel and
sdist `market_data.py` match the candidate source.

See [baseline tests](point_in_time_2026-12-30/baseline-tests.log),
[initial gate](point_in_time_2026-12-30/make-check.log),
[intermediate policy failure](point_in_time_2026-12-30/make-check-final.log),
[complete final gate](point_in_time_2026-12-30/make-check-complete.log),
[wheel checks](point_in_time_2026-12-30/wheel-final-smoke.json) and
[wheel causal test log](point_in_time_2026-12-30/wheel-final-tests.log).

## Existing CI failures and bounded prerequisite

Reviewing the prior SP-04 push found a hosted FIFO fault-builder failure. A fresh
frozen Python 3.12 environment reproduced `ModuleNotFoundError: Cython`; both
Cython and setuptools were absent. Isolated package builds have build tools,
but that does not install them for the separately invoked diagnostic builder.
The development extra now declares both tools, locked to Cython 3.3.2 and
setuptools 84.2.1. **All pre-existing locked package versions are unchanged**;
no runtime dependency upgrade participates in the performance comparison.

The exact fresh-environment sanitizer build-and-run command now passes all ten
FIFO allocation/limit/rollback cases. CI retains its build/fault logs even after
failure. The existing NumPy evidence policy test now selects its named artifact
rather than assuming the first upload belongs to it. Its initial selector
failure is retained; no assertion or sanitizer gate is disabled. The local
Python 3.12 disposable build emits a Cython-generated unreachable-code warning
and a platform linker search-path warning; it completes all cases. These are
not project-owned C++ warning-audit exceptions or Linux sanitizer qualification.

[Prerequisite record](point_in_time_2026-12-30/ci-prerequisite.json),
[clean-environment failure](point_in_time_2026-12-30/clean-build-before.log),
[clean-environment sanitizer results](point_in_time_2026-12-30/clean-ci-allocation-check/results.json),
[build log](point_in_time_2026-12-30/clean-ci-allocation-check/build.log) and
[prior hosted failure](point_in_time_2026-12-30/prior-native-ci-failure.log)
retain the distinction between local reproduction and hosted retest.

The prior push also reports **12 dependency-audit advisories across bleach
6.4.0, soupsieve 2.9.2 and tornado 6.5.8**. This is an existing release blocker,
not a point-in-time regression. No suppression or unrelated runtime upgrade is
made here; dependency/release owners must resolve it. The
[observed audit failure](point_in_time_2026-12-30/prior-audit-ci-failure.log) is
retained. Current supported-platform CI, independent financial review and
existing production/release approval remain separate from local SP-06 adoption.

The [final audit](point_in_time_2026-12-30/final-audit.json) and
[artifact checksum inventory](point_in_time_2026-12-30/manifest.json) bind the
retained source, campaign, parity and diagnostic evidence.
