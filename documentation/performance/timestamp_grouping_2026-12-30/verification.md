# SP-01 verification record

Declared 2026-12-30 before implementation, using the production project
template's `templates/AGENTIC_VERIFICATION_LOOP.md` and Python engineering guide.

Requirement: `PRODUCTION_READINESS_PLAN.md`, SP-01. Objective: eliminate repeated
batch scans and reduce complete `Account.add_trades` time for sorted multi-time
batches. Owner: implementing agent under the repository owner's task authority;
financial/release approval remains with the existing domain/release owners.
Starting revision: `9c550bd`, branch `production-io-admission`, with existing
uncommitted work. That work is outside this change. Frozen pre-change
`contract_pnl.py` SHA-256:
`5b89e858863fa27dd5e73f22d23793cf75172c312ac7719859300d2bcd72c58b`.

## Blocking rubric

- Complexity: timestamp reads grow linearly for unique-time batches; regression
  must fail on the frozen implementation and pass on the candidate.
- Correctness: independent FIFO prefix reconciliation; stable repeated-time
  order, mixed datetime units, interleaved symbols, multipliers, signed costs,
  same-time subsequent admissions, chronology rejection, and empty batches.
- Failure integrity: late multi-symbol callback errors, interruption and numeric
  overflow restore lots, ledgers, caches, registrations and trade histories.
- Performance: paired fresh workers, same workload and interpreter. Complete
  1,024-fill admission median must improve at least 20%; investigate a >5%
  regression in streamed controls or peak RSS before retaining the change.
  Preserve failures. No isolated kernel timing substitutes for admission time.
- Maintainability: frozen lock, lint, typing, full tests/coverage, financial
  mutation gate, native warnings, docs/notebooks and packaging checks.

## Scope and budget

Keep public validation, timestamp normalization, FIFO calculations and rollback
snapshots intact. SP-02 journaling and native optimizations are excluded.
At most three implementation corrections; stop when the rubric passes, or
report unresolved findings on resource exhaustion. Benchmark workers: 60 seconds
and 512 MiB aggregate RSS each; campaign: 300 seconds, sequential workers.
Bulk sizes 128/256/512/1,024; streamed controls 125/250/500. Each worker makes
three admissions on fresh accounts; setup precedes the timer. Ten balanced
pairs for bulk 1,024, five balanced pairs for each other size. Alternate variant
order deterministically. Peak RSS covers the worker including setup and all
three repetitions; also report CPU time. Match complete exported accounting
frames outside timing. Repeat the bundled AAPL replay as a broader parity check.
Profiling is separate from ordinary timings. Do not increase the prior survey's
memory ceiling or retry its aborted 1,000-fill streamed case.

Rollback condition: any accounting difference, weakened failure atomicity, or
unexplained resource/control regression. Remaining supported-platform CI and
human financial/release review are explicitly outside local completion.

## Evidence and exit

Control follow-up declared after the main campaign, before further measurement:
all workload medians passed the 5% guardrail, but streamed-500 pair 3's worker
median rose 5.87% (236.81 to 250.71 ms); its CPU time rose as well, so elapsed
scheduling alone does not explain it. Retain that pair. Run exactly ten fresh
balanced streamed-500 pairs with the same three repetitions and limits in a
separate `control-confirmation/` evidence directory. Require its median regression
to remain below 5%; otherwise report the unresolved control and reject/adjust
the candidate. No selective replacement or repeat-until-pass.

Results, findings, gate outcomes and limitations are recorded in
`../timestamp_grouping_2026-12-30.md`; raw benchmark records and the reproducible
harness are retained beside this record.

Exit: **passed locally**. Primary reduction 93.92%; streamed-control confirmation
regression 0.46%; memory guardrail and complete-frame parity passed. Baseline
regression, candidate financial/fault tests, full gates, primary measurement and
the declared control follow-up provide distinct evidence. Stop after one source
implementation and the bounded confirmation; no blocking local finding remains.
Platform CI and independent domain/release approval retain their existing owners
and requirements. Durable results are linked from SP-01 in the project plan and
the changelog; no new release or financial policy was introduced.
