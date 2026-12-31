# Aggressor validation experiment — 2026-09-24

**Decision: retain the original native implementation.** Three equivalent forms of
the positive-trade aggressor check were evaluated after the
[native-loop profile](native_loop_profile_2026-09-24.md). The fastest form halved
sparse execution time but regressed dense execution beyond the approved 5% p95
guardrail. No performance change is retained. Seven additional invalid-input
boundary cases are retained in `tests/test_fifo_backtest.py`.

## Hypothesis and scope

The original check rejects a positive trade unless its aggressor is exactly `-1`
or `+1`. On the reference Apple M4, Clang emits two conditional branches. Native
sampling identified this region as a hotspot; samples are not cycle or branch-miss
measurements. The experiment changed only this predicate, preserving validation
order, zero-trade rules, exception behavior, and failed-engine state.

Each variant used the baseline compiler commands and C++11 release flags in a
private package. Source and binary hashes, compiler commands, dependencies and
host identity are preserved in the [evidence bundle](aggressor_optimization_2026-09-24/manifest.json).
This is development screening on macOS 15.5, CPython 3.10.20 and NumPy 2.2.6,
without a newly attested quiet interval. No Docker containers were paused in this
experiment. Private snapshots have no Git revision; exact content hashes identify
them. Existing unrelated workspace changes were preserved.

## Results

| Variant | Emitted check | Evidence | Decision |
|---|---|---|---|
| 1: unsigned add/mask | Add one, mask all bits except bit 1, branch if nonzero | Full sparse median paired execution reduction **49.97%**, bootstrap 95% interval **49.63–50.07%**; 2m dense p95 **+9.53%** | Reject: dense regression; primary maximum RSS also **+14.62%**, unexplained |
| 2: non-short-circuit comparisons | Compiler recreated the original two branches | Extracted instruction bytes of both `process_queue_batch` and `fill` exactly match baseline | Reject: no machine-code improvement; no timing campaign needed |
| 3: widened square | Signed 64-bit square, compare with one, branch if unequal | 2m dense median paired execution slowdown **3.81%**, 95% interval **2.36–6.27%**; p95 **+16.27%** | Reject at first dense control; subsequent screens not run |

The unsigned expression maps only `-1` and `+1` to zero after masking. The square
is safe for the complete signed 32-bit domain: even `INT32_MIN` squared fits in
signed 64 bits. Mathematical equivalence did not establish a performance benefit
across workloads. The compiler also changed nearby block layout; the evidence
does not establish the cause of the dense regressions.

Variant 1 completed four screens of 30 alternating baseline/candidate pairs each.
Variant 3 completed a separate 30-pair dense screen. Each trial used a fresh worker
and engine; acceptance timers exclude input generation and result hashing from
execution but retain those costs in full-harness time. Results below are empirical
screening quantiles, not qualified tail bounds.

| Screen | Baseline execution p50 / p95 | Candidate execution p50 / p95 |
|---|---|---|
| Variant 1, full 946,944,000-event sparse replay | 4.0303 / 4.0789 s | 2.0142 / 2.0662 s |
| Variant 1, 1m dense | 8.8557 / 9.9238 ms | 9.2241 / 10.1861 ms |
| Variant 3, 2m dense | 17.6777 / 20.7681 ms | 18.2840 / 24.1469 ms |

Variant 1 full-harness p50 was **55.1604 → 53.0498 s**. Halving the native
execution stage therefore did not halve user-visible completion time. Full sparse
maximum RSS was **229,982,208 → 263,602,176 bytes**; the paired helper's favorable
status checks RSS p95, so its `retention_signal` alone does not satisfy the plan's
peak-RSS gate. The [audited measurements](aggressor_optimization_2026-09-24/audit.json)
include every complete screen, quantiles, maxima and independently recomputed
paired bootstrap intervals. All complete-screen paired controls and identities
matched.

The 1,048,576-record chunk prefix screen stopped after three successful workers
when its second baseline worker exceeded the 512 MiB RSS limit (542,965,760 bytes).
The supervisor recorded bounded termination without a forced kill. That screen
is incomplete, and the failure is retained, not replaced by a successful retry.
There are **310 timed trial reports**: 300 in five completed screens, six in the
initial sparse pilot, three successful partial-screen trials, and one failure.
The pilot and incomplete screen are not pooled into the 30-pair estimates.
Supplemental direction controls were prepared but not executed after rejection.

## Correctness and restoration

- All three variants passed the same **148 focused FIFO, market-replay and parity
  tests**, including the expanded signed-boundary cases.
- Variant 1 additionally passed **2,337 repository tests**, Ruff, mypy, coverage
  policy, 10/10 financial mutations, C++11 warnings, documentation and notebook
  checks. Its build initially failed on sandbox DNS; the recorded build retry,
  Twine checks and release artifact inventory passed.
- Variant 1 passed **148 ASan/UBSan tests** and six independent full-volume parity
  cases: **3,475,416,000 events and 3,230 checkpoints**, covering three primary
  chunk sizes, the two-year control and both dense controls. This evidence belongs
  to variant 1; it is not sanitizer or full-volume evidence for variants 2 or 3.
- The restored baseline passed **148 focused tests** with the expanded boundary
  coverage. Release artifacts were rebuilt from restored source; the rejected
  artifacts are preserved separately in the external evidence directory.

Retained native source SHA-256:
`f105edf624b52419ce35d1951f3554842b9f0168eb83cbb0c857812f1eeaca37`.
Retained active extension SHA-256:
`9bb6074a0149a302edd4a1f8ab3063f3ae830b15418342738dcacfde450ffb39`.
Both match the pre-experiment snapshot. The cumulative native diff against Git
includes prior LAT work; this experiment contributes no retained native change.

## Evidence and next step

The [raw archive](aggressor_optimization_2026-09-24/raw-evidence.tar.gz) preserves
candidate source, exact patches, runner scripts, build logs, disassembly,
successful/failed trial reports and parity checkpoints. Its
[manifest](aggressor_optimization_2026-09-24/manifest.json) records per-file digests
and external binary/NPZ trace identities under
`/Users/jkm0607/Projects/gambit-evidence/aggressor-optimization-2026-09-24`.
Archive contents were verified against their hashes.

The plan's three-variant limit ends this hypothesis. Next, re-profile the unchanged
loop's repeated state/bounds work with sparse and dense controls before selecting
another optimization. The regressions and large-chunk RSS failure remain unresolved
observations. No new qualification campaign, release promotion or independent
Joshua Myers review is claimed; the LAT-09 disposition remains experimental.
