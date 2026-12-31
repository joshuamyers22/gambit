# SP-03 verification plan — 2026-12-30

Declared before implementation using the production project template's bounded
verification loop and Python guide. Requirement: project plan SP-03. Starting
revision `c387de4`, branch `production-io-admission`, clean worktree. Owner:
implementing agent under the repository owner's task authority. This is an
example-loader change; financial/release approval is not implied.

Scope: use `data/AAPL.csv.gz` relative to `build_example_strategy.py`, preserve
its public parameters, input contents, dataframe transformations and strategy
behavior. No optional override or other example's lookup changes are needed.
The helper is the sole factory definition; reporting/optimization notebooks
import it. Keep its existing generated-cell markers untouched and verify
notebook source cleanliness.

Blocking checks:

- Imported factory works independently of CWD; a misleading AAPL file in CWD
  must not replace the bundled input. No recursive lookup is called.
- Missing module-relative data raises `FileNotFoundError` identifying the
  intended path; no fallback to a CWD file or partial strategy construction.
- All nine complete result frames match the frozen implementation at default
  and two non-default parameter pairs. Bundled input SHA-256 remains unchanged.
- Ten alternating fresh-process pairs from repository root: median factory
  time improves at least 20%. Five pairs from the notebook directory form a
  small-tree control; investigate >10% median factory, engine or peak-RSS
  regression. Report setup, engine, total, CPU and memory separately. No claim
  of execution-engine acceleration follows from discovery savings.
- Additional parity workers cover two non-default parameter pairs and one
  candidate run from an unrelated directory containing a misleading file.
  Each worker executes one factory and run; imports precede timing. Root/control
  cases are paired at identical CWD and parameters. Preserve all raw results.
- Full repository quality gate plus explicit helper/harness lint and meaningful
  loader regressions. No unrelated production source changes.

Limits: 35 sequential workers, 60 seconds and 512 MiB aggregate RSS per worker,
300 seconds per campaign. Use the existing locked environment with ordinary GC.
At most two implementation corrections; retain failures and stop on ceiling or
an unexplained blocking difference. Stop when the rubric passes. No repeated
unchanged-source trial campaign. Platform CI remains separate.

The before source is frozen outside the checkout. The benchmark executes frozen
source with the helper's canonical `__file__` so the candidate resolves the real
bundled sibling data. Source/input identities and the reconstructible patch will
be retained with results. Gate and experiment outcomes are recorded in
`../example_input_2026-12-30.md` and linked from the project plan.

Exit: **passed locally** after one implementation and one 35-worker campaign.
Root setup median improved 83.79%, exceeding the 20% minimum. Notebook factory,
engine and peak-RSS controls passed the 10% median guardrails. All nine result
frames matched at default and two non-default parameter pairs, and from an
unrelated CWD. Missing-file/directory and shadow-file regressions passed; data
identity and canonical markers remained unchanged. Full `make check` passed
2,404 tests, 10/10 financial mutants, and every remaining local quality/package
gate. No source correction or repeated campaign was required. Stop on the pass
threshold; supported-platform CI and existing review/approval remain separate.
