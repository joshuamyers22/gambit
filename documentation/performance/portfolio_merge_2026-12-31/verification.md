# SP-07 verification plan — 2026-12-31

Owner task: implement sparse portfolio grid merging only if representative
complete-workload benefit is material. Start clean `production-io-admission`
`3de98630fb3cd876d81ebba4384d204137cf75e5`. Use production project template bounded
verification guidance. Implementation by agent under owner task authority;
independent financial/release review and source-matched CI remain separate.

## Invariants and scope

Replace dense union/per-strategy cross indexes with stable heap/cursor events;
compare an aligned-grid direct loop for shared grids. Preserve public interfaces,
selected order/deduplication, all selected strategy preparation before dispatch,
every in-range heartbeat (including no-rule/open-order/valuation heartbeats),
existing inclusive dispatch bounds and Strategy's separate rule-mask semantics,
exceptions, final account calculation even with no dispatched events, and exact
financial outputs/input provenance. Do not reuse or skip strategy callbacks.
The private `_generate_order_iterations` may return streamed `(strategy,index)`
events instead of the old dense tuple; update its internal consumer/doctest and
private fixture explicitly. No public result API or single-strategy algorithm
change. Keep all notebook marker lines. Common-unit normalization must support
mixed datetime units without mutating inputs; report any O(total input) mixed-unit
normalization storage separately from O(strategy count) heap state.

## Correctness and evidence

Independent sorted-event oracle over shuffled selected strategies; disjoint,
overlapped, equal/aligned, single and mixed-unit grids, bounds before/after/in
between, no events, duplicate selections and invalid/empty selection errors.
Capture preparation/dispatch/final-account order and injected failures. Real
lagged/open-order and fee/multiplier cases must preserve callback/valuation
sequences, detached tables, input/configuration provenance and terminal state.
Full frozen packages differ only in portfolio.py; assert module digests in every
worker, compare full portfolio outputs and trace hashes, preserve native identity.

## Predeclared performance campaign

First profile untouched source: sparse disjoint 32 strategies x 512 timestamps,
partly overlapping 32 x 512, aligned 32 x 512, and single 1 x 4,096. Record setup,
complete run time/CPU, callback count, union/index cost and dense index bytes.

Then one 10-pair alternating fresh-worker campaign of these six workloads:
32x512 disjoint, 64x1,024 disjoint, 32x512 partially overlapping (four groups share
a grid), 32x512 aligned, single 1x4,096, and 32x512 disjoint with narrow date bounds.
Each worker constructs one real portfolio (outside run timer), times complete
`Portfolio.run` including indicators/signals/preparation/all heartbeats/final
accounting, and exports/hashes full per-strategy tables/provenance and independent
expected trace after timing. Real intermittent alternating market fills,
multiplier 10, fee/commission and lag 1; no-rule heartbeats still observable.
Measure setup separately, wall/CPU, peak whole-process RSS and scheduler storage.
Fixed one Polars/OpenBLAS thread; normal GC. Six cases x ten pairs =120 workers.

Adopt only if primary 32x512 disjoint full run improves >=20%, large sparse
scheduler index memory is eliminated, parity holds and no >5% median full-run
wall/CPU/RSS control regression remains unexplained. Setup threshold 10% for
small construction measurements. Retain any adverse results. At most one bounded,
predeclared follow-up per unresolved control; never replace main observations.

## Limits, gates and stop

Sequential workers <=60 seconds/512 MiB aggregate RSS; campaign <=300 seconds.
Baseline profiles/focused tests <=60 seconds/512 MiB. At most two substantive
production corrections after initial candidate; stop on pass, retained rejection,
ceiling, diminishing returns or domain authority. No concurrent builds/checks
while measuring. Full `make check`, artifact/wheel source and behavior checks,
maintained report, project plan/changelog, commit/push under standing instruction.

Separately inspect the user-linked audit and newly observed prior-push CI failures.
Keep diagnoses/remediation distinct from timed source changes; never suppress
advisories or describe local SP-07 adoption as release qualification. Runtime
changes, if needed, must be separately evidenced and not mixed into paired timing.

## Preflight before the main comparison

Original and candidate pass the same 49 independent-event/sparse-strategy tests;
candidate passes 57 focused tests and the complete 2,474-test quality gate.
The one old private dense-shape fixture now explicitly expects streamed events.
Real profile fixtures match full outputs/trace hashes in disjoint/overlap/aligned/
single cases. Fixture registry sharing/signal preparation were corrected during
unit-test preflight; no production correction was needed. The worker disables
optional portfolio INFO logging at logger `pq` equally for both variants (the
initial baseline profile still includes its INFO logging). Profiles diagnose
cost/allocation and are not the paired speed comparison. All builds/checks finish
before the main timing campaign. Record callback traces inside both run timers;
include their observation overhead in the complete-run figures.

## Exit — 2026-12-31

Local adoption rubric passes on the initial candidate, without production
corrections or a confirmation campaign. 120 paired workers/90.86 s; complete
primary/large sparse time reductions 79.39%/89.49%; large RSS reduction 20.25%.
All controls improve wall/CPU and stay within RSS/setup tolerances. Every output,
provenance and heartbeat trace hash matches. Retained scheduler allocation drops
from 4,332,568 to 8,784 traced bytes in the primary scheduler-only probe.

Initial complete gate: 2,474 tests, all 10 financial mutations and all build/docs/
warning/artifact checks pass. Independent wheel: 57 tests and disjoint/aligned
complete-portfolio output/provenance parity. Marker lines and patch reconstruction
are checked. Private helper return shape changes explicitly; public behavior does not.

Separate post-measurement audit remediation updates only Soup Sieve/Tornado
package names, with interpreter-compatible locked branches. Modern 3.11/3.12
strict audits report one unresolved Bleach advisory (no patched release); 3.10
retains eight total findings. No ignored advisories or support-policy change.
The existing CI job now explicitly audits all three supported Python lines;
functional stand-in checks prove all-pass and first/middle/last failure behavior
without hiding later version checks. Trusted HTML/selector/event-loop smokes pass
on 3.10 and 3.12. These updates are excluded from performance attribution.

Final frozen gate: 2,448 passed/26 optional replay tests skipped after sync removed
unlocked PyArrow. The same 26 separately pass with PyArrow 25.0.1; no runtime extra
or test suppression is added. All other final quality/mutation/build gates pass.
Known starting-revision Linux tick-factor SIGSEGVs are retained as separate
native/release blockers, not waived by local portfolio results. Hosted retest,
independent financial review and remaining dependency resolution stay open.
Durable findings/disposition are recorded in the maintained report and plan.
