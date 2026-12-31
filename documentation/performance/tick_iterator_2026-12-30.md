# SP-05: reuse the tick-factor map iterator — 2026-12-30

Implemented locally and retained after actual-extension parity, sanitizer,
quality and complete-pipeline measurement. At the primary eight-instrument
workload, complete replay time improved **3.55% direct** and **5.41% through the
original ring**. Loaded-input replay time improved **22.99%** and **12.34%**,
respectively. These are measured local factor-pipeline results, not the prior
extracted-loop prototype or a general strategy-backtest speedup.

## Implementation and preserved behavior

`TickFactorProcessor::process` in `tick_ring.cpp` updates `previous->second` on
a successful `find`; on a miss it calls `emplace`. This removes the second
`operator[]` lookup on hits. Previous nonzero-price return calculation still
precedes the price update. First observations and previous zero/negative-zero
prices retain the existing behavior. The map remains keyed by arbitrary
`uint32_t` IDs; there is no dense array, capacity restriction or C++17 requirement.

Arithmetic order, sequence/counter state, public bindings, C++11 support,
processor access locking, original SPSC ring, waits and capacity are unchanged.
The new regression cases are also included in the hosted ASan/UBSan job.

## Provenance and reproduction

Starting revision: clean `production-io-admission` at `950934e`. The
[verification record](tick_iterator_2026-12-30/verification.md) declared the
rubric, limits and control investigation using the production project template's
verification loop and Python/native engineering guidance.

Both isolated variants build the full actual `gambit._factor_cache` extension,
including mapped-column, tick-ring and top-of-book translation units, through
`benchmarks/build_handoff_variant.py`. Their compiler, include environment and
flags match: Apple Clang 17.0.0 (`clang-1700.0.13.5`), C++11, `-O3`, no fast-math,
host ISA specialization or sanitizer flags. Only `tick_ring.cpp` differs between
their native sources. The ASan/UBSan build is separate (`-O1`) and is never timed.

| Identity | SHA-256 |
|---|---|
| Before `tick_ring.cpp` | `ca994a629890f22723dc040b342e4ec758d866333f6ec99ef6311280849a285e` |
| Candidate `tick_ring.cpp` | `4842465d9ee1942202793b2cf896016aafa2869f5b247994f2cecdcdc2d84bd9` |
| Unchanged `spsc_ring.hpp` | `23a5a570b9c315ef18b4ce516532ca5cf3570779902128d19dd0b89e907494a2` |
| Measured before extension | `a09301590e01ef9f9d13f6ba4741744564adb73d84b4fc5f62e9f9a7dc3df037` |
| Measured candidate extension | `402b9ba2f5419a8ce12c724568146864c4f772f56ba17d3a930c956a5bc9ced4` |
| Sanitized candidate extension | `398abbd286d05bb8162b39ab5f506217f37f924ebc0fad22d6784de8e3fea6b6` |

The active editable extension and packaged wheel were rebuilt/tested separately
from the same candidate source. Their binary hashes differ from the isolated
timing build; the [active identity](tick_iterator_2026-12-30/active-identity.json)
and [wheel record](tick_iterator_2026-12-30/wheel-smoke.json) retain that distinction.

Reproduction artifacts:

- [Main plan/build identities](tick_iterator_2026-12-30/plan.json),
  [all main results](tick_iterator_2026-12-30/results.json),
  [harness and input generator](tick_iterator_2026-12-30/benchmark.py),
  [minimal implementation patch](tick_iterator_2026-12-30/implementation.patch).
- Complete build commands/source inventories for
  [before](tick_iterator_2026-12-30/build-before.json),
  [after](tick_iterator_2026-12-30/build-after.json), and
  [ASan/UBSan](tick_iterator_2026-12-30/build-asan.json).
- Frozen input identities and independent sequential expected snapshots for
  [one](tick_iterator_2026-12-30/input-1.json),
  [eight](tick_iterator_2026-12-30/input-8.json), and
  [4,096 instruments](tick_iterator_2026-12-30/input-4096.json).
- [Sanitizer recipe](tick_iterator_2026-12-30/native_checks.py),
  [sanitizer outcomes](tick_iterator_2026-12-30/native-checks.json),
  [full gate log](tick_iterator_2026-12-30/make-check.log), and
  [packaged-wheel test recipe](tick_iterator_2026-12-30/wheel_smoke.py).

Frozen source packages, native binaries, 64 MiB synthetic input files, individual
worker outputs and logs remain in
`/Users/jkm0607/Projects/gambit-evidence/sp05-tick-iterator-2026-12-30/`.
The inputs regenerate deterministically; their raw files are not required in
Git. Reverse the patch in an isolated source copy to reconstruct the baseline.

## Measurement boundary

macOS 15.5 ARM64, CPython 3.10.20, NumPy 2.2.6. Each fresh worker loads one
1,048,576-record, 64 MiB warm-file input with 1/8/4,096 sparse instruments,
including zero/maximum IDs and zero-price transitions. The fixture uses finite
dyadic prices/quantities and safe signed timestamp differences. A chunked Python
oracle prepares all expected fields independently, once before the trials.
This is synthetic factor replay, not exchange-calibrated data or FIFO strategy
qualification.

Complete timing includes file loading, SHA-256 verification, processor creation,
direct replay or original-ring producer/consumer execution, ring close/drain,
all snapshot checks and compact JSON output persistence. It excludes imports,
one-time dataset/oracle preparation and final timing-report serialization.
Persistence is a closed buffered write, not an fsync/durability test. Input
generation, hashing and checks are never relabeled as native-kernel throughput.

The separate loaded-input timer covers the direct API call, or the concurrent
original-ring path including thread start/join, close/drain, metrics and batch-age
summary. These paths have different transport costs; compare before/after
within each path. Ring settings: capacity 65,536, producer/consumer maximum batch
4,096, spin 256, park 1 ms, backoff zero. The producer waits for capacity instead
of changing the drop policy. Every run pushes/pops all records, drops none,
ends empty/closed and has zero sequence errors.

Ten alternating fresh-worker pairs cover eight IDs per API; five pairs cover
each one/4,096-ID control. The **80-worker main campaign completed in 19.16 s**.
All 40 paired complete snapshots match exactly, with matching input identities.
The independent oracle uses the pre-existing 1e-12 absolute/relative tolerance;
no tolerance was relaxed. No worker exceeded 60 seconds/512 MiB aggregate RSS or
the 300-second campaign budget. No GC, capacity, wait or ceiling changes were used.

## Main complete-pipeline results

Medians across fresh workers. Throughput is millions of records/s; time is ms.
All repetitions, observed ranges and process/queue counters are retained in
the result JSON. These observations are not confidence intervals or a qualified
production throughput bound.

| API / instruments | Complete wall before → after | Wall reduction | Complete CPU before → after | Complete throughput before → after |
|---|---:|---:|---:|---:|
| Direct / 1 | 30.532 → 30.155 | 1.23% | 30.534 → 30.157 | 34.344 → 34.773 |
| Direct / 8 | 31.179 → 30.071 | 3.55% | 31.184 → 30.075 | 33.631 → 34.870 |
| Direct / 4,096 | 31.075 → 30.132 | 3.03% | 31.077 → 30.134 | 33.744 → 34.800 |
| Original ring / 1 | 49.441 → 50.989 | −3.13% | 60.355 → 66.063 | 21.209 → 20.565 |
| Original ring / 8 | 51.830 → 49.025 | 5.41% | 66.920 → 60.485 | 20.232 → 21.389 |
| Original ring / 4,096 | 52.854 → 49.449 | 6.44% | 67.562 → 60.401 | 19.839 → 21.205 |

The primary eight-ID actual-API and complete-pipeline benefits exceed the
declared 5% and 2% minima. The initial one-ID ring CPU/replay regression is
retained and investigated below; it is not silently replaced with a favorable
sample. The substantial fixed load/hash cost explains why complete direct gains
are smaller than loaded-input or extracted-loop gains.

## Loaded-input replay and memory

Time/CPU in ms; throughput in millions of records/s; peak RSS in MiB (2²⁰ bytes).
RSS is whole-worker high-water, including imports, loaded input, replay and
verification, not incremental processor/map allocation. No material memory
reduction is claimed.

| API / instruments | Replay wall before → after | Replay CPU before → after | Replay throughput before → after | Median RSS before → after | Maximum RSS before → after |
|---|---:|---:|---:|---:|---:|
| Direct / 1 | 4.035 → 3.586 | 4.037 → 3.587 | 259.865 → 292.429 | 132.094 → 132.172 | 132.188 → 132.750 |
| Direct / 8 | 4.614 → 3.553 | 4.616 → 3.557 | 227.280 → 295.147 | 132.125 → 131.914 | 132.219 → 132.219 |
| Direct / 4,096 | 4.442 → 3.658 | 4.444 → 3.660 | 236.037 → 286.640 | 131.922 → 132.063 | 132.203 → 132.297 |
| Original ring / 1 | 23.157 → 24.425 | 33.813 → 39.495 | 45.282 → 42.931 | 136.219 → 136.484 | 136.984 → 137.516 |
| Original ring / 8 | 25.494 → 22.348 | 40.567 → 33.823 | 41.139 → 46.927 | 136.266 → 136.148 | 136.500 → 136.609 |
| Original ring / 4,096 | 26.220 → 22.828 | 40.930 → 33.781 | 39.991 → 45.934 | 136.328 → 136.828 | 136.578 → 137.094 |

## Queue age

Each worker samples completion of all 256 producer batches. Age means the
producer batch's publication-start to completion of its last record, including
push/queue/service time. It is not pure residency, per-tick latency, or the
synthetic event-to-receive timestamp difference. Probe overhead is included in
both variants. Per-worker quantiles are retained; individual age samples are
not retained. Direct processing has no queue, so age is N/A.

Microseconds below are medians across workers of each worker's p50/p99/maximum.
They do not establish statistical tail qualification.

| Original-ring instruments | Batch-age p50 before → after | Batch-age p99 before → after | Batch-age maximum before → after |
|---|---:|---:|---:|
| 1 | 89.896 → 97.396 | 173.470 → 176.886 | 203.333 → 198.000 |
| 8 | 105.677 → 89.792 | 180.744 → 167.691 | 200.625 → 185.729 |
| 4,096 | 108.209 → 90.167 | 180.525 → 170.204 | 226.917 → 264.708 |

Primary p99 improves 7.22%. All median p99 controls stay inside the 10%
investigation guardrail; the 4,096-ID maximum rises and remains visible here.

## One-ID ring control follow-up

The initial five-pair one-ID ring control had +3.13% complete wall, +5.48%
loaded replay wall and **+9.46% complete CPU**, triggering investigation.
Spin/wait counters do not establish a cause. Before CPU values span
59.34–68.03 ms; after values span 62.35–66.54 ms.

A once-only follow-up was declared before measurement: exactly 20 alternating
fresh-worker pairs, unchanged binaries/input/waits/limits, with no replacement
of original records. See its [plan](tick_iterator_2026-12-30/confirmation-plan.json),
[all results](tick_iterator_2026-12-30/confirmation-results.json), and
[recipe](tick_iterator_2026-12-30/control_confirmation.py). It completed 40 workers
in 9.88 s with exact snapshot parity and no ceiling failure.

| Confirmation metric | Before median | After median | Change |
|---|---:|---:|---:|
| Complete wall, ms | 52.502 | 50.808 | −3.23% |
| Complete CPU, ms | 67.308 | 64.128 | −4.72% |
| Loaded replay wall, ms | 25.139 | 22.706 | −9.68% |
| Loaded replay CPU, ms | 39.560 | 36.833 | −6.89% |
| Whole-worker peak RSS, MiB | 136.367 | 136.328 | Comparable |
| Batch-age p99, µs | 182.257 | 174.744 | −4.12% |

Complete wall ranges were 48.357–75.323 ms before and 48.085–65.499 ms after;
CPU ranges were 59.293–111.712 and 58.251–93.569 ms. The initial regression was
not reproduced in this declared confirmation, which passes the control
guardrails. This does not prove its cause or erase observed variability. There
is no quiet-period/affinity attestation or formal performance-qualification claim.
No further unchanged-source campaign was run.

## Correctness, sanitizers and quality

`tests/test_tick_factor_iterator.py` adds 14 actual-API cases: independent prefix
snapshots, a complete hand-calculated snapshot, chunk/wrap behavior, 1/8/4,096
sparse instruments, zero/maximum IDs, map growth, zero/negative-zero/negative
prices, sequence gaps and uint64 wrap, safe extreme int64 timestamps, finite
price overflow preserving existing infinity behavior, and individual follow-up
probes that observe retained prices after rehashing. All fields and accounting
counters are checked; this does not introduce a new numeric-admission policy.

| Evidence-changing pass | Result |
|---|---|
| Baseline semantics | All 14 new cases pass, including the freshly built isolated baseline |
| Actual release candidate | 47 focused factor/ring/reference tests pass |
| ASan/UBSan actual factor extension | 47 pass, halt-on-error; 16 MiB quarantine; sampled process peak 187.70 MiB; [log](tick_iterator_2026-12-30/asan-tests.log) |
| TSan standalone original SPSC | 1,800,000 records, three capacities × three consumption modes, no diagnostics; [log](tick_iterator_2026-12-30/tsan-tests.log) |
| Full active release gate | `make check` passes: **2,418 tests**, 86% total coverage, coverage policy, lint/types, native warnings, docs/notebooks and wheel/sdist/Twine/inventory |
| Financial mutations | **10/10 killed** |
| Packaged source and built wheel | sdist C++ matches candidate; extracted wheel passes all 14 new direct/ring cases; [log](tick_iterator_2026-12-30/wheel-tests.log) |
| Main measurement | 80 workers, exact complete snapshot/input parity, primary benefit and memory/age guardrails pass; one control investigated |
| Declared confirmation | 40 workers, exact parity, one-ID control medians pass; initial adverse data retained |
| Final review | Source/header/build identities, workflow inclusion, patch reconstruction, artifact checksums and harness lint checked |

The ASan/UBSan build instruments the actual factor extension; other native
dependencies remain release builds. Local macOS leak detection is disabled,
not claimed passed. TSan covers the unchanged standalone SPSC primitive, not
the Python wrapper or unordered map. The wheel check uses locked installed
dependencies, not a fresh dependency installation. Hosted Linux/macOS/Python
matrix and independent review remain separate.

Exit: **local rubric passed; retain SP-05 and stop** after one implementation,
one primary campaign and the single predeclared control confirmation. The
original ring remains selected. This does not waive LAT-09 qualification,
production workload/calibration, release review or any experimental boundary.
