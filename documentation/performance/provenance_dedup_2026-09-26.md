# Provenance source-inspection deduplication — 2026-09-26

**Retained after the local screen.** Complete `Strategy.run()` improves by a paired
median 25.53%; factory plus run improves by 11.50% on the bundled AAPL example.
All result frames and provenance identities remain identical. This completes the
next candidate from the [general Strategy profile](strategy_profile_2026-09-26.md).
It does not change the native FIFO engine or LAT-09 qualification status.

## Change and correctness boundary

[Execution identity](../../src/gambit/execution_identity.py) now keeps an
implementation-source digest cache shared by all component descriptions within
one [provenance capture](../../src/gambit/strategy.py). Targets are retained and
keyed by object identity, avoiding user-defined hash/equality hooks or collisions
between different implementations with the same qualified name. Each capture
creates a fresh cache; there is no global or cross-run cache.

Only source digests and expected source-unavailability outcomes are reused.
Current dataclass parameters, registration order, description budgets, cycle
detection and unresolved paths are still evaluated for each description.
Unexpected inspection exceptions propagate. The cache does not retain entire
component descriptions or suppress provenance capture. As before, code/parameter
mutation during capture is not an atomic supported snapshot mechanism.

Supplemental measurements confirm **30 → 12** source-inspection attempts with an
exactly identical manifest. A second capture performs its own inspections again.
Six regression cases cover parameter distinction, both expected inspection errors,
fresh captures, source changes, unexpected errors, and identity-safe lookup.

## Fixed local performance screen

Thirty pairs (60 fresh processes), alternating baseline/candidate then
candidate/baseline, used separate source copies of the original and candidate.
The original example factory and AAPL input are unchanged: 7,410 minute bars,
20 trades, default parameters, trade lag 1, logging enabled. Each worker measures
factory preparation and complete `Strategy.run()` separately. Two coarse timers
record provenance and result construction in both variants. Imports, result
verification and evidence writes are outside the timers; no cProfile is active.

| Boundary | Baseline median | Candidate median | Paired median improvement | Bootstrap 95% interval |
|---|---:|---:|---:|---:|
| Complete `Strategy.run()` | 66.572 ms | 49.661 ms | 25.53% | 24.79–26.03% |
| Factory plus run | 146.947 ms | 130.041 ms | 11.50% | 10.65–11.81% |
| Provenance capture | 35.162 ms | 18.055 ms | 48.63% | 48.05–48.90% |
| Factory preparation | 80.110 ms | 80.237 ms | −0.01% | −0.89–1.14% |

Paired improvements are medians of within-pair ratios, not ratios of group medians.
Factory plus run is calculated within each worker. Observed run p95 improves
70.924 → 57.771 ms (18.54%); combined p95 improves 160.626 → 150.180 ms (6.50%).
Maximum peak RSS changes 105,971,712 → 106,774,528 bytes (+0.76%). All screen gates
pass: ≥10% run improvement, positive uncertainty interval, positive combined-time
improvement, and ≤5% observed p95 and maximum-RSS regression.

Bootstrap: 20,000 paired resamples, seed 260926. Intervals assume independent pairs.
This is a short local screen on an AC-powered M4, not controlled production or
tail qualification. The setup-heavy example does not establish a 25% improvement
on long or dense backtests. No selective trial removal or extension was used.
An initial two-worker harness preflight wrongly compared capture timestamps;
those records are retained separately. The fixed campaign compares every
provenance field except `captured_at`, which is also excluded from run identity.

## Parity, validation and evidence

All 60 workers match all nine result frames byte-for-byte and through 540 exact
frame comparisons, including schema and row order. Execution manifests, run
fingerprints, configuration, input identities, non-timing telemetry and terminal
P&L match. Each run fills 20 orders with 20 trades, ends flat, and reports net P&L
2,833.1859999998906. Signed trade cash flow reconciles within 1e-8. This is baseline
parity and cash reconciliation, not an independent strategy-decision oracle.

Only `execution_identity.py` and `strategy.py` change among recorded production
source/input identities. Native binary and data digests are unchanged. Existing
accounting, execution and callback validation remain in place.

Validation: 30 focused tests and the complete 2,351-test suite pass. All repository
check targets pass: lock, lint, typing, coverage floors, 10/10 financial mutation
checks, native warnings, documentation, notebook cleanliness, and wheel/sdist
build and artifact verification. The first build attempt failed on sandbox PyPI
DNS access; rerunning the build target with network access passed. No native
implementation changed, so no additional sanitizer campaign was required.

The [evidence manifest](provenance_dedup_2026-09-26/manifest.json) covers the
[predeclared plan](provenance_dedup_2026-09-26/plan.json),
[analysis](provenance_dedup_2026-09-26/analysis.json), validation logs, source patch,
diagnostic scripts, and archived raw worker output/source snapshots. External
working evidence: `/Users/jkm0607/Projects/gambit-evidence/provenance_dedup_2026-09-26`.

Rollback is limited to the two production-file changes; unrelated LAT work and
new regression tests remain separate. Next independent candidate: replace
recursive input discovery in the example factory with an explicit path. Re-profile
longer backtests before extrapolating these setup savings to event processing.
