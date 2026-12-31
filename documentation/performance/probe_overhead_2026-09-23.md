# Full-volume instrumentation-overhead follow-up — 2026-09-22–23

**Disposition: resolve the acceptance blocker through the contract's diagnostic
separation fallback. The numerical ≤1% probe target remains inconclusive.**
Candidate `bb069b8c93bccd7e83d867bae9e2a65a827dfc89` uses explicit
`acceptance-v1` measurements without optional per-batch stage clocks, retaining
all ordinary watchdogs, RSS checks, hashes and compulsory execution timers.
This is not a rounded statistical pass, a relaxed threshold or promotion.

## Question and first candidate

The [previous full-volume experiment](qualification_followup_2026-09-21.md)
measured +0.718689% median execution overhead with a 95% paired-bootstrap
interval of +0.406544% to +1.024613%. That interval crossed the unchanged
`LATENCY_BUDGET.md` target of at most 1%. The old result remains inconclusive;
it is retained separately and is not pooled with this new campaign.

The retained full-volume Python profile attributed 0.169475 seconds to 28,909
protocol emissions. Candidate `8db690605fa35092be50083642f102caf93ccd40`, based on
release candidate `126451b`, specializes serialization of the two fixed,
integer-only batch messages. It writes valid JSON directly and flushes each
message immediately. Rich lifecycle/error messages retain the general JSON
encoder. This avoids constructing a dictionary and running the general encoder
twice for each chunk. It does not batch, sample or drop watchdog messages.

Both batch-entry and completion messages retain their phase, monotonic timestamp
and confirmed processed count. The parent still observes native entry before the
call, applies its five-second batch deadline, clears that phase after completion,
polls RSS, and supervises cancellation and process-group cleanup. Native timing
boundaries, stage probes, worker per-batch RSS checks, input/result hashes and
ledger checks are unchanged. Detailed LAT-08 histograms remain disabled. The
original ring, legacy input generator and native binary are unchanged.

Nine alternating 100,000-message formatting/write/flush comparisons to
`/dev/null` measured a 65.63% median reduction in that isolated operation. This
excludes parent pipe handling and is only a mechanism check, not the execution
overhead gate or a whole-replay speedup claim.

## Fixed full-volume experiment

Before timing, the candidate was committed in a clean isolated checkout and the
experiment recorded its source hashes, native build attestation, host, conditions,
sample size and decision rule. Unrelated working-checkout changes were preserved.

- Exactly 30 alternating `timers_only` / `full` pairs, 60 fresh workers.
- Every worker replays the complete 946,944,000-record primary workload, using
  65,521-record chunks, the approved policy, seed and disposable warm-up.
- 56,816,640,000 records total; no shortened prefixes or prior trials pooled in.
- Reference Apple M4 Mac, 10 logical CPUs, 24 GiB RAM, macOS 15.5 / build 24F74,
  CPython 3.10.20, NumPy 2.2.6. AC power and low-power mode off are recorded;
  sleep is inhibited for the campaign.
- Native SHA256 remains
  `9bb6074a0149a302edd4a1f8ab3063f3ae830b15418342738dcacfde450ffb39`.
- Exact source/host/native identity, canonical input/result controls, successful
  shutdown and resource checks are required for every worker.
- The metric is the median paired `full / timers_only - 1` execution effect.
  The unchanged analysis uses 10,000 bootstrap resamples, seed 20260920, and a
  two-sided 95% interval. Its upper bound must be at most 0.01 to pass.
- Every observation is retained. No slow rows are removed, no extra pairs are
  appended to obtain a pass, and no estimated overhead is subtracted.

The diagnostic control still retains compulsory native-call clocks, native
validation, hashing/reconciliation, parent RSS polling and outer supervision.
It omits the optional stage clocks, per-batch worker RSS calls and most protocol
messages, retaining one-second heartbeats. As documented in the original
experiment, this diagnostic-only mode has the outer progress watchdog rather
than the normal immediate native-batch watchdog. Normal acceptance runs retain
the full protections. This change does not move optional probes into the control
or make diagnostic trials eligible for qualification.

## Serializer-only result

All 60 workers completed with matching canonical controls, attested native build,
reference host and source identity. Maximum RSS was 223.17 MiB. The execution
target is **still inconclusive**: median paired overhead **+0.821256%**, with
95% interval **+0.151752% to +1.248456%**. Harness overhead was +0.136148%, with
interval −0.093299% to +0.494791%. No observation was excluded or added.

| Observation | Timers only | Full probes |
| --- | ---: | ---: |
| Execution p50 / p95 / maximum (s) | 4.038 / 4.097 / 4.101 | 4.072 / 4.112 / 4.112 |
| Harness p50 / p95 / maximum (s) | 55.839 / 56.233 / 56.308 | 56.119 / 56.522 / 56.562 |

Execution effects ranged from −1.525% to +3.331%. The first/second-half medians
were +1.089%/+0.673%, and timers-first/full-first medians +0.529%/+0.970%.
Those observations are retained rather than used to select a favorable subset.
Faster serialization in isolation did not demonstrate the required execution
overhead bound. This campaign remains separate from the next implementation's
experiment.

## Supervisor RSS cadence candidate

The supervisor previously called `memory_info()` after every selector wakeup.
Although the selector had a 20 ms timeout, batch messages woke it much sooner:
a separate 100-million-record parent-profile run recorded 3,076 RSS queries.
Candidate `ce10163012bdfca2cb67c471145da1b39fd79bdf` adds an independent 20 ms
RSS-sampling deadline. Protocol arrivals are still processed immediately; the
selector also wakes for the next RSS deadline even without messages. It no
longer performs another process-memory query for each batch message.

This preserves the existing nominal 20 ms sampling interval and every timeout
and memory threshold. The worker's per-batch RSS high-water checks, final
high-water report, cancellation, batch-entry/completion events and process-group
cleanup remain intact. The parent records its sampling interval and query count.
It is a supervised polling bound, not a hard real-time scheduling guarantee.

The corresponding profiled prefix made **301 RSS queries**, 90.21% fewer, with
identical complete prefix input/result controls. These cProfile runs are
diagnostic mechanism checks; their timings are excluded from all gate statistics.
A new regression exercises 1,000 progress messages and verifies that resource
queries remain paced independently. All **53 focused tests passed** before the
new campaign, including the unchanged failure-containment checks.

A second, separately predeclared campaign uses the same complete workload,
30 alternating pairs, unchanged 1% limit and bootstrap analysis above. It is a
comparison of this changed implementation's full versus timers-only modes, not
extra rows appended to the inconclusive serializer campaign. Both earlier
inconclusive campaigns remain retained.

## RSS-cadence result

All 60 workers passed with exact canonical controls and stable source/build
identity. Maximum RSS was 227.08 MiB. Median paired execution overhead was
**+0.590267%**, with a 95% interval of **−0.174719% to +1.242075%**. The numerical
target remains **inconclusive**. Harness overhead was +0.208704%, with interval
−0.065569% to +0.398891%. No trials were discarded or added.

| Observation | Timers only | Full probes |
| --- | ---: | ---: |
| Execution p50 / p95 / maximum (s) | 4.046 / 4.088 / 4.088 | 4.067 / 4.111 / 4.112 |
| Harness p50 / p95 / maximum (s) | 55.831 / 56.460 / 57.065 | 56.013 / 56.396 / 56.487 |
| Parent RSS queries per worker | 2,561–2,693 | 2,727–2,798 |

Execution effects ranged from −2.402% to +2.646%. First/second-half medians were
−0.126%/+0.727%; timers-first/full-first medians were +0.058%/+1.082%. These
order and session observations reinforce the need to retain the uncertainty.
The process-query reduction is demonstrated; a ≤1% execution effect is not.
Both new 30-pair campaigns remain separate and complete: 120 successful workers
and 113,633,280,000 records, with neither sample admitted to qualification.

## Final gate decision: separate diagnosis from acceptance

The contract provides a fallback of reporting instrumented diagnosis separately
from acceptance if the instrumentation target is exceeded. Since the upper
bound still crosses 1%, this follow-up conservatively adopts that separation
instead of claiming success or extending the sample until it passes.

The ordinary runner now records `measurement_profile="acceptance-v1"` in both
the worker and supervisor reports. It disables optional per-batch generation,
load/decode and input-hash clocks; those three stage fields are **null**, not
fabricated zeros. The underlying generation, I/O and hashing still execute
inside the unchanged harness boundary. Initialization, native-call and result
materialization clocks remain in the execution sum, and coarse per-run timing
and resource observations remain available.

Acceptance retains the full per-batch entry/completion protocol, worker RSS
high-water checks, paced parent RSS polling, cancellation, five-second batch
watchdog, outer deadlines and bounded process-group cleanup. It is **not** the
weaker diagnostic `timers_only` mode. Safety supervision and compulsory clocks
remain part of observed, unadjusted acceptance times; no claim is made that their
own cost has been proven below 1%.

Explicit diagnostic requests keep the detailed stage probes or requested
profiling/histograms and are marked `measurement_profile="diagnostic"`.
Qualification rejects those reports, mixed profiles, and historical reports
without an explicit acceptance marker. The five-second/p95, maximum-time,
memory, session-count and correctness thresholds are unchanged. This resolves
the instrumentation disposition through the existing fallback, **not** through
a numerical ≤1% pass. Future changes must preserve or revalidate this separation.

Candidate `bb069b8` passed **96 focused tests**, including acceptance/diagnostic
byte-control parity, missing/diagnostic-profile rejection, storage and input
comparisons, plus an injected hang in the actual ordinary acceptance worker.
That worker retained immediate batch-timeout detection and forced cleanup.
Repository lint and document/link checks passed.

A fresh, source-identified acceptance validation replayed the full primary
946,944,000 records and both complete 1m/2m dense controls. Every canonical
input/result hash, order/fill count and ledger check matched; all workers exited
normally with the three optional batch-stage fields null. The primary observed
4.033 seconds execution, 55.386 seconds harness and 202.83 MiB peak RSS. These
are correctness/measurement-profile checks, not a qualified timing distribution;
the aggregation correctly reports them **ineligible** for the 200-trial gate.

The [evidence bundle](probe_overhead_2026-09-23/) includes both complete campaigns,
their predeclared rules, unchanged bootstrap analysis and automated recomputation,
parent profiles, all three candidate diffs, native build attestation, regression
logs and the acceptance validation. The [decision record](probe_overhead_2026-09-23/decision.json)
distinguishes the resolved fallback from the inconclusive numerical target.
The [artifact hashes](probe_overhead_2026-09-23/SHA256.json) cover the retained files.
Original evidence directories retain their start dates; the cadence campaign
completed at 2026-09-23 04:10 UTC (00:10 America/Indiana/Indianapolis).

## Correctness, provenance and remaining qualification

The serializer-only focused suite passed **52 tests** before its campaign. Added checks verify
the exact parsed batch payload and immediate flush at zero, ordinary and final
primary counts, and exercise a worker that emits the optimized protocol then
hangs while ignoring SIGTERM. The parent retains the last confirmed count,
reports a native-batch timeout, kills the process group and reaps the worker.
Existing tests cover mode/hash parity, diagnostic ineligibility, storage
mutation, timeout/cancellation/RSS failures and statistical boundary decisions.

These measurements address the instrumentation gate only. They are not the
four-session 200-trial performance campaign, independent production-trace
validation or Joshua Myers's release review. The candidate's Python runner
differs from the earlier release-tested commit; prior CI is not represented as
same-commit validation of this change. Native sources and binary are unchanged,
so the preserved native evidence is identified by content rather than claimed
as a newly run sanitizer or full-volume independent trace campaign.

The next qualifying campaign must use a reviewed, content-matched `bb069b8` candidate
with the required platform checks, contemporaneous session evidence and a
separate session-correlation review. Gambit remains experimental.
