# SP-02: affected-state rollback journaling — 2026-12-30

Implemented locally and retained after the declared correctness, failure,
resource and control checks. At 500 streamed fills, complete admission fell
from **235.806 to 25.158 ms** (89.33% less wall time); admission high-water RSS
fell from **324.844 to 72.695 MiB** (77.62% less). Candidate-only runs through
8,000 fills completed under the unchanged 512 MiB watchdog. This qualifies the
declared local workload, not arbitrary account sizes or production use.

## Implementation and boundary

`Account.add_trades` now prepares an affected-state journal rather than copying
all account registries, trade/date histories, caches and affected contract
ledgers. Undo retains original lengths for appended histories and group lists,
new symbol identities, prior FIFO lot arrays/scalar flags, and first-touch
values for overwritten or invalidated ordered entries. Date-bucket undo is
captured immediately before publication. Every undo allocation precedes the
mutation it protects. The account catches `BaseException` and always detaches
the active journal after commit or rollback.

Ordered journals remember their original maximum key. Appends beyond that
frontier need no individual undo entry; rollback removes the appended suffix.
Chronology validation means only the first trade timestamp can overwrite the
previous trade frontier, so that capture occurs once per contract batch.
Net/account cache invalidation uses ordered suffix removal rather than scanning
all retained timestamps. Existing full-snapshot diagnostics remain available
for tests; admission no longer calls them.

FIFO computation, numeric validation, stable SP-01 grouping, detached
trade/order/property snapshots and defensive open-lot copies remain intact.
Lot copies still scale with open positions, and invalidation still scales with
the affected suffix. This is not a universal linear-time FIFO or memory claim.

Valuation reads through `Account.calc/equity` enlist any previously untouched
existing ledger before caching values, so those reads also roll back. Nested
`Account.add_trades` on the same account now raises `RuntimeError`; if uncaught
by the price callback, it rolls back the outer admission. The API docstring and
changelog document this behavior. Callback-owned external effects and direct
mutation of accounting internals remain outside the owned-state guarantee.

Two subtle failure cases are handled explicitly:

- Equal NumPy timestamps can hash differently across units; at the epoch they
  can also hash equally despite different units. Undo preserves the actual
  original key and removes the matching indexed entry, restoring key units as
  well as values. Removing an arbitrary equal-time entry is insufficient.
- A sorted-index insertion can fail before its dictionary write or before the
  index updates its size. On rollback, block metadata detects a partial index;
  only that exceptional case rebuilds the index from the authoritative dict.
  Normal admission never scans/copies old keys. The failure-only rebuild is
  O(history) in keys and depends on the locked SortedContainers 2.4.0 internals;
  dedicated fault tests guard that dependency. Recoverable one-shot failures
  are tested; continued allocation failure during rollback is not a recovery
  guarantee.

## Plan, provenance and method

The [verification record](rollback_journal_2026-12-30/verification.md) declares
the objective, financial invariants, guardrails, resource ceilings, stopping
rules and control investigation. It follows the production project template's
agentic verification loop and Python engineering guide.

Starting revision was `9c550bd`, branch `production-io-admission`, with existing
uncommitted work including SP-01. The baseline is that actual checkout, not a
clean HEAD omitting existing improvements. Both measured variants use the same
native extension, dependencies, workload and public Account path. Frozen
Account/ContractPNL modules are installed under their canonical import names;
Strategy's Account binding is updated as well for the AAPL parity run.

Environment: macOS 15.5 ARM64, CPython 3.10.20, NumPy 2.2.6, Polars 1.44.1,
SortedContainers 2.4.0. Source SHA-256 identities:

| File | Before | Final after |
|---|---|---|
| `account.py` | `a3ece2af3409429f47b5db1bf3cc193af543b20de3cf46c5270abde8b7dccb47` | `e6b6a5fa8161ef85b6fe2c8291ea5afafc9239df60ff991c2a5a79ba2872c1a1` |
| `contract_pnl.py` | `a0c91603e980540fe1d52422823eee158442ceb8dd976029bce57f5579d7af9f` | `5a964da89dc61bcb95fb97583581d16dd83c5d991db180e3b909e6778c38bfb5` |
| `account_rollback.py` | Absent | `217b34d45e690727995c6a137a236fa7314db9dbf9eef3db9c2bbcb56115ba75` |

Retained artifacts:

- [Final plan/environment/native identity](rollback_journal_2026-12-30/plan.json),
  [all final results](rollback_journal_2026-12-30/results.json),
  [harness](rollback_journal_2026-12-30/benchmark.py) and
  [SP-02-only implementation patch](rollback_journal_2026-12-30/implementation.patch).
- [Initial candidate plan](rollback_journal_2026-12-30/initial-plan.json),
  [all initial results](rollback_journal_2026-12-30/initial-results.json) and
  [initial patch](rollback_journal_2026-12-30/initial-implementation.patch).
- [Bulk-control diagnostic plan](rollback_journal_2026-12-30/bulk-diagnostic-plan.json),
  [before profile](rollback_journal_2026-12-30/bulk-profile-before.json) and
  [initial candidate profile](rollback_journal_2026-12-30/bulk-profile-after.json).
- Frozen sources, individual logs/JSONs and profiles remain under
  `/Users/jkm0607/Projects/gambit-evidence/sp02-rollback-journal-2026-12-30/`;
  `final/` holds the final campaign and gate. In an isolated source copy, reverse
  the relevant patch to reconstruct the baseline and check the retained hashes.

Each worker makes three repetitions on fresh accounts. Fills alternate +1/−1
at constant 100, zero costs, with a nanosecond grid spaced by one second and
starting equity 1,000,000. Setup precedes timing. Streamed timing covers the
whole loop of single-fill admissions; bulk timing covers one complete public
admission. The existing-ledger bulk control seeds 128 fills outside timing and
then admits 1,024 new fills. CPU uses the same boundary. Each repetition checks
trade count, position, equity and the expected zero realized/unrealized/cost
ledger. Four complete exported frames are hashed after the final repetition,
outside timing.

The fresh worker is the sampling unit: take its three-run median, then summarize
across workers. There are ten alternating worker pairs at streamed 500, five
at each control, and three candidate workers at each larger size. No GC
suppression, rollback removal or higher ceiling was used. Each campaign ran
sequential workers with 60 seconds/512 MiB aggregate RSS per worker and a
300-second campaign limit. The final 86-worker campaign completed in 38.13
seconds; the initial 86-worker campaign completed in 38.05 seconds. Neither hit
a ceiling. The historical aborted baseline at streamed 1,000 remains a failure
and was not rerun or assigned an invented timing.

## Final complete-admission wall time and CPU

Milliseconds. Ranges are min–max fresh-worker medians, not percentiles or
confidence intervals. Negative reductions are slowdowns.

| Mode / new fills | Before wall | After wall | Reduction | Before range | After range | Before CPU | After CPU |
|---|---:|---:|---:|---:|---:|---:|---:|
| Stream / 125 | 20.818 | 6.299 | 69.74% | 20.364–20.937 | 6.134–6.429 | 20.820 | 6.292 |
| Stream / 250 | 66.525 | 12.754 | 80.83% | 65.600–68.292 | 12.706–12.841 | 66.527 | 12.757 |
| Stream / 500 | 235.806 | 25.158 | 89.33% | 234.060–238.190 | 24.457–25.898 | 235.800 | 25.159 |
| Bulk / 128 | 3.793 | 3.868 | −1.97% | 3.609–4.009 | 3.694–3.966 | 3.793 | 3.870 |
| Bulk / 1,024 | 29.562 | 30.032 | −1.59% | 29.150–29.776 | 29.672–30.310 | 29.564 | 30.035 |
| Bulk into 128-fill ledger / 1,024 | 30.313 | 31.311 | −3.29% | 30.028–30.431 | 30.710–31.534 | 30.315 | 31.314 |

The primary time and RSS reductions exceed their declared 20% minima. Bulk
controls retain a small journal overhead within the 5% median guardrail; this
optimization is selected for streamed scaling, not a bulk speedup. Separate
streamed-500 profiles measured 278.56 → 44.33 ms. Baseline full snapshotting took
173.08 ms; final journal preparation took 2.49 ms. Profiled times are excluded
from the table above.

## Final memory

MiB (2²⁰ bytes), before → after. Admission high-water RSS covers interpreter,
imports, setup and all three repetitions, sampled before final dataframe
exports. It is not isolated per-call allocation or retained ledger size.
Whole-worker peak includes exports. These separate scopes explain the larger
whole-worker values.

| Mode / new fills | Median admission high-water RSS | Median worker peak | Maximum worker peak |
|---|---:|---:|---:|
| Stream / 125 | 84.797 → 69.016 | 103.656 → 88.141 | 105.312 → 89.891 |
| Stream / 250 | 132.875 → 70.188 | 152.609 → 89.969 | 153.328 → 90.141 |
| Stream / 500 | 324.844 → 72.695 | 345.672 → 93.406 | 346.000 → 94.250 |
| Bulk / 128 | 68.984 → 68.875 | 88.172 → 87.984 | 88.500 → 88.891 |
| Bulk / 1,024 | 74.156 → 74.594 | 96.844 → 97.375 | 97.766 → 97.781 |
| Bulk into 128-fill ledger / 1,024 | 75.094 → 75.375 | 98.406 → 99.125 | 99.000 → 99.250 |

## Candidate growth beyond the diagnostic sizes

These are candidate-only completed results. There is no completed baseline
comparison above 500 fills under this ceiling. All positions, costs and P&L
reconciled to the declared constant-price case, with 1,000,000 ending equity.

| Streamed fills | Wall ms | Wall range ms | CPU ms | Median admission RSS MiB | Median worker peak MiB | Maximum worker peak MiB |
|---|---:|---:|---:|---:|---:|---:|
| 1,000 | 49.522 | 49.171–50.049 | 49.524 | 77.703 | 100.438 | 100.641 |
| 2,000 | 101.553 | 100.528–103.422 | 101.533 | 87.672 | 112.438 | 112.812 |
| 4,000 | 210.445 | 208.634–215.568 | 210.444 | 107.266 | 136.641 | 137.281 |
| 8,000 | 449.122 | 447.966–452.140 | 449.107 | 147.625 | 185.719 | 185.875 |

## Control investigation and corrections

The initial candidate improved streamed-500 time 89.27% and its admission RSS
substantially, but bulk-existing regressed **6.07%** (30.177 → 32.008 ms), outside
the investigation guardrail. That entire campaign remains retained. A declared
two-worker profile found 2,048 date conversions instead of 1,024 and 2,048
per-write journal calls; journal preparation alone took 0.935 ms profiled.

The final correction captures date undo once immediately before its publication,
and trade undo once at the validated contract frontier. Allocation failures
before/after date undo insertion are fault-tested. The same full campaign was
then rerun once on changed source in a separate directory. Bulk-existing now
regresses **3.29%**, within the declared 5% median guardrail; no unchanged
candidate was repeatedly measured until passing. Both results remain visible.
Its five paired slowdowns ranged 1.57–5.01%; the case-level median guardrail
passes, while the individual high pair remains in the raw results.

## Correctness and quality evidence

The 40 new regression cases in `tests/test_account_rollback_journal.py` compare
owned state directly, independently of the production undo machinery. They
cover multi-symbol batches, existing/new groups and date buckets, partial
fills, same-time overwrites, signed costs, detached terms, mixed key units,
expiry/final P&L, callback valuation reads into older gaps and previously
untouched symbols, and explicit nested-admission rejection. Six parameterized
model cases exercise 600 seeded traces with 30 ordered-map operations each,
including integer and mixed-unit datetime keys, and verify sorted-index integrity.

Faults include runtime errors, finite overflow, `MemoryError`, keyboard/custom
`BaseException` interruption, undo preparation/recording, native-kernel boundary,
registry/group insertion, date/history publication, trade/net ledger writes,
account/net cache invalidation, and partially completed sorted-index insertion.
After rollback, state, key units, histories, flags and caches reconcile; retry
proves usability. Persistent allocator failure during recovery is not simulated.

| Verification pass | Evidence / disposition |
|---|---|
| Frozen baseline regressions | 17 passed; ledger-copy, two prefix-read cases and nested-admission guard failed as expected; [log](rollback_journal_2026-12-30/baseline-regressions.log) |
| Prefix work | Baseline read 98/770 retained keys at 32/256 prior fills; final passes a constant bound of eight |
| Mixed-unit correction | Both epoch and ordinary-date regressions restored original key units |
| Partial sorted-index correction | Four injected failures reproduced invalid rollback before repair; [retained failure log](rollback_journal_2026-12-30/partial-index-regression.log); final cases pass |
| Final focused finance/rollback suite | 261 passed |
| Final full `make check` | **2,401 passed**, total coverage 86%, journal module coverage 98%, coverage policy passed |
| Financial mutation gate | **10/10 killed** |
| Lock/lint/types | Passed; mypy checked 59 files |
| Native warnings/docs/source cleanliness/notebooks | Passed |
| Wheel/sdist/Twine/artifact verification | Passed |
| Extracted final wheel | Source hashes matched checkout; isolated Python imported the wheel and passed cross-symbol admission/rollback; [smoke record](rollback_journal_2026-12-30/wheel-smoke.json), [reusable smoke](rollback_journal_2026-12-30/wheel_smoke.py) |
| Baseline/candidate output parity | All four accounting exports matched at every paired size, including existing-ledger control and profiles |
| Bundled AAPL replay | All nine frames matched; 20 trades each |
| Final review | Source identities, bounds, links, patches and artifact checksums verified; whitespace/harness lint passed |

The first sandboxed gate stopped on build-dependency DNS. The authorized
network-enabled gates then passed; the [final gate log](rollback_journal_2026-12-30/make-check.log)
records the final successful invocation. The wheel smoke uses locked installed
dependencies and the extracted wheel, not a fresh dependency installation or
the editable package. It does not replace clean-install CI.

Exit: **local rubric passed; retain SP-02 and stop** after the three declared
substantive corrections. Platform CI for Python 3.10–3.12/Linux/macOS,
independent financial review and release approval remain separate. No merge,
publication, production promotion or broader capacity claim follows from this
local result.
