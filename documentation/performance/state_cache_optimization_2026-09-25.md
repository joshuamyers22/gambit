# State-cache optimization experiment — 2026-09-25

**Decision: reject both variants; retain the original native implementation.**
Following the [state/bounds profile](state_bounds_profile_2026-09-25.md), two
equivalent implementations were built and screened. Both failed the first dense
p95 guardrail, and neither showed a conclusive median execution improvement.
The working native source, active extension and release artifacts were never
replaced. Two additional cross-batch validation tests are retained.

## Candidates and generated code

1. **Processed count and previous receive time in locals.** FIFO traversal loads
   the two members at batch entry, passes local references to the inlined event
   processor and commits the successfully completed prefix both on normal exit
   and in the exception handler before poisoning the engine. The market path
   passes references to the original members. Clang keeps the processed count
   in `x28`, eliminating its per-event member reload/store, but spills the previous
   receive time to `[sp, #0x60]` each event for exception recovery.
2. **Processed count only.** Same counter-local approach, retaining the original
   per-event receive-time member behavior. Clang keeps the counter in `x27` and
   writes it back at normal/exception exit. This avoids the first variant's
   receive-time exception spill.

Both preserve aggressor validation, instrument bounds, all timestamp and overflow
checks, trade-before-book error priority, first-failing-event behavior, queue and
portfolio sequencing, and the existing mutex/GIL scope. No batch-wide input
prevalidation or skipped checks were introduced. Assembly observations explain
what changed, but do not establish the cause of measured tail differences.

Exact [patches](state_cache_optimization_2026-09-25/counter-and-time.patch),
[counter-only patch](state_cache_optimization_2026-09-25/counter-only.patch),
build manifests and disassembly are preserved. Baseline native/source identities
remain `9bb6074a0149a302edd4a1f8ab3063f3ae830b15418342738dcacfde450ffb39` and
`f105edf624b52419ce35d1951f3554842b9f0168eb83cbb0c857812f1eeaca37` respectively.
Candidate native identities are `eed9ac914ddadf09c1ce93b7681c2c503f430783b3c597772bc1d24e9977f36d`
and `a3bc4fff4a97313cf323cdec0451727304a8481ce7f391f2c0cd5c5fd0f28e41`.

## Fixed dense screens

Each candidate received a separate **30-pair alternating baseline/candidate**
screen of `fifo-2m-dense-v1`, using unchanged `acceptance-v1` measurement,
65,521-record chunks, rebalance interval 16 and fresh supervised workers/engines.
All **120 trials succeeded**, with matching paired workload, input/result controls
and stable per-variant source/native identity. Existing baseline C++11 release
compiler commands were reused in private package snapshots. The reference host
was Apple M4, macOS 15.5/24F74, Python 3.10.20 and NumPy 2.2.6.

| Metric | Counter and receive-time locals | Counter-only local |
|---|---:|---:|
| Execution p50, baseline → candidate | 17.679 → 17.205 ms | 17.522 → 17.204 ms |
| Median paired execution reduction | **0.59%** | **1.47%** |
| Paired bootstrap 95% interval for reduction | −3.57% to +3.43% | −1.84% to +3.54% |
| Execution p95, baseline → candidate | 20.092 → 21.854 ms | 18.959 → 22.280 ms |
| Execution p95 change | **+8.77%** | **+17.51%** |
| Maximum RSS change | **+6.38%** | −1.58% |

The reduction of paired ratios differs from the ratio of marginal medians. Both
paired intervals include no improvement. Both p95 ratios exceed the 5% control
guardrail; the first variant also has an unexplained peak-RSS increase beyond 5%.
The [audited decision](state_cache_optimization_2026-09-25/decision.json) contains
all distributions, exact counts and independently recomputed 10,000-resample
paired bootstrap intervals using seed 20260920.

These are development screens without a newly attested quiet interval. No Docker
containers were paused. Tails are empirical observations from 30 pairs, not
qualified bounds. Noise, allocator behavior and code layout could contribute;
the evidence does not establish a causal tail or memory regression. It also does
not justify accepting those unexplained observations or claiming an improvement.

The predeclared gate stopped each variant after the 2m dense control. The 1m
control, sparse pilot/full campaign, chunk controls, independent full-volume oracle,
sanitizers and release CI were **not run** for these rejected candidates. No
sparse speedup is claimed. Two variants were sufficient to reject this candidate
family; the plan's maximum of three variants is a ceiling, not a requirement to
spend another trial on an unsupported variation.

## Verification and retained changes

Each candidate passed **150 focused FIFO, market replay and parity tests**.
The unchanged baseline passed the same tests plus three latency document contract
tests: **153 passed**. Two new cases ensure that an empty batch and an intervening
result snapshot do not erase the sequence/receive-time state needed to reject a
malformed subsequent batch. They also check failed-engine poisoning. Existing
tests cover successful multi-chunk parity and error ordering.

Repository lint and documentation checks passed. Source/native hashes match the
pre-experiment baseline; all unrelated workspace changes were preserved. There
was no retained native change requiring a rebuild or promotion. Full-suite and
sanitizer results from earlier candidates are not reused as evidence for these
two builds.

The [manifest](state_cache_optimization_2026-09-25/manifest.json) inventories the
[raw archive](state_cache_optimization_2026-09-25/raw-evidence.tar.gz), including
every trial, candidate sources, compiler commands, logs, disassembly, plans and
test delta. Archive hashes were verified. Compiled binaries remain under
`/Users/jkm0607/Projects/gambit-evidence/state-cache-optimization-2026-09-25`
with exact hashes recorded in the manifest.

The next separate hypothesis is **checked monetary multiplication in dense fill
accounting**, identified by the earlier native profiles. Any such candidate must
retain negative-input rejection, overflow detection and exact fee/cash semantics,
with sparse replay as a regression control. These rejected experiments do not
change the existing LAT-09 experimental disposition or production-data gaps.
