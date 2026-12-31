# SP-02 verification plan — 2026-12-30

Declared before implementation using the production project template's agentic
verification loop and Python engineering guide. Requirement:
`PRODUCTION_READINESS_PLAN.md`, SP-02. This is high-consequence financial state
management; implementation authority is the repository owner's task. Local
verification does not confer independent financial or release approval.

Starting point: branch `production-io-admission`, revision `9c550bd`, with
existing uncommitted work including locally verified SP-01. Freeze the actual
pre-change `account.py` and `contract_pnl.py` outside the checkout; record all
measured identities in the benchmark plan. Preserve unrelated local changes.

## Objective and blocking invariants

- Journal affected state instead of copying complete account/contract histories.
  No retained-history copy or prefix scan in single-fill rollback preparation
  or cache invalidation. Preserve stable FIFO admission, mixed timestamp units,
  detached trade/order/property snapshots, numeric validation and SP-01.
- Undo appended trades/date buckets/groups, new registrations, overwritten
  same-time ledger entries, invalidated caches, lot arrays and scalar flags.
  Capture undo before mutation; rollback catches `BaseException`. Include cache
  changes made by valuation reads during a transaction. Reject nested admission
  explicitly rather than allowing a callback to replace an active journal.
- Test multi-symbol and same-time batches, expiry/final P&L, partial fills,
  finite overflow, callback errors/interruption, one-shot allocation failures
  before and after mutation at each publication layer, and recovery usability.
  Reconcile golden/property financial cases and complete baseline/candidate
  exports; no tolerance change or alternate FIFO implementation.
- Retain independent full-snapshot diagnostics for tests, but remove them from
  admission. Do not disable GC, remove defensive snapshots or raise limits.

## Measurement rubric

Primary: streamed 500-fill complete admission median must improve at least 20%
in wall time and admission high-water RSS versus the frozen SP-01 checkout.
Ten alternating fresh-worker pairs, three fresh-account repetitions per worker.
Controls: streamed 125/250 and bulk 128/1,024; five alternating pairs each.
Also compare bulk 1,024 into an existing 128-fill ledger (five pairs). Investigate
any >5% median time/RSS regression; retain every result and predeclare any
bounded confirmation before running it. Setup precedes wall/CPU timing; account
validation, detached snapshots, journaling, accounting and commit are included.
Export all accounting frames after the final repeat, outside timing.

Candidate-only growth: three fresh workers each at 1,000/2,000/4,000/8,000
streamed fills, three repetitions each, under the same limits. Do not rerun the
known-unsafe baseline above 500. Preserve the historical aborted 1,000-fill
baseline as a failure, never as a completed timing. Verify quantities/equity and
independent expected constant-price P&L at every growth size. Run separate
profiles at streamed 500 and bundled AAPL parity for all nine result frames.

Limits: sequential workers, 512 MiB aggregate RSS and 60 seconds per worker;
300 seconds per campaign. Stop growth on the first ceiling, retaining failure
and earlier results; do not increase limits to obtain a pass. Report admission
RSS separately from whole-worker peak including exports. CPU, all repetition
times, ranges, source identities, failures and frame hashes are retained.

## Verification loop and stop

1. Add behavioral/fault and no-history-copy/scan regressions; demonstrate the
   resource regressions fail against the frozen implementation.
2. Implement the journal, then run focused finance/rollback tests and static
   checks. At most three corrections for substantive implementation findings.
3. Run full `make check` (including financial mutation and packaging gates),
   then isolated measurements, and review the final delta and evidence.

Stop when all local blocking checks pass. Reject/adjust on any accounting or
atomicity difference. On unexplained control regression, resource ceiling or
unresolved financial authority, report the finding rather than repeating
unchanged evidence. Supported-platform CI and independent review remain with
existing project owners. Results and dispositions will be linked from the
maintained report and SP-02 plan row.

## Control investigation declared after the first campaign

The first candidate passed primary time/RSS and all correctness checks, but the
bulk-existing 1,024 control regressed 6.07% (30.177 to 32.008 ms). Retain its
entire campaign, frozen sources and outputs. Run one separately profiled worker
per variant for that case under the same watchdog. Inspect redundant date-key
preparation and per-write undo costs. A final correction may move date undo
capture immediately before publication, avoiding a second date-conversion pass
while still recording before mutation. Fault-test that capture, rerun the full
gate, and measure the same complete campaign once in a separate directory.
This is the third/final allowed substantive correction (the earlier corrections
preserved mixed-unit key identity and repaired interrupted sorted indexes).
Do not replace the first campaign's records or repeat unchanged candidates.

## Exit — passed locally

Final primary wall-time reduction 89.33%; admission high-water RSS reduction
77.62%. All final control medians pass the 5% guardrail (bulk-existing 3.29%
slower); the first campaign's 6.07% control regression and its profile remain
retained. Final 86-worker campaign completed in 38.13 seconds; growth through
8,000 fills completed within the unchanged limits. All paired accounting exports
and all nine AAPL frames matched. `make check` exited successfully: 2,401 tests,
10/10 financial mutants killed, lock/lint/types/coverage/native/docs/notebooks/
packaging passed. The extracted final wheel also passed admission/rollback.

Evidence-changing passes and finding dispositions are recorded in
`../rollback_journal_2026-12-30.md`. The three corrections addressed key-unit
identity, partial sorted-index allocation failure, and measured bulk-control
overhead. Stop on the local pass threshold; no further unchanged-source
measurement or review loop. Platform CI and independent financial/release
approval remain with existing owners. Durable results are linked from SP-02,
the API docstring and changelog; no release policy or production status changed.
