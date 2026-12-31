# QP-01 first-slice verification — 2026-12-31

Owner requested completion of QP-01. Implementing agent owns the research/core
slice under task authority. Baseline: 9f0ca9724bca55b8e7a8e68df34211d623353eff.
Preserve all 14 deferred stabilization files. No QP-02 family correction or
production statistical approval is implied.

One owned strategy: equally weighted one-bar-lag sign of the previous simple
return, flat on the first row of every declared block, constant block eligibility,
entry/flip/terminal liquidation costs in basis points per unit turnover.
One statistic: arithmetic mean net simple period return, one-sided greater.
One null: entire cross-asset return rows are exchangeable within each predeclared
contiguous block, conditional on the fixed time grid, blocks and eligibility.
Uniform independent block permutations preserve contemporaneous asset dependence,
but assume within-block exchangeability, not arbitrary serial dependence.
Rerun the owned rule and all costs on each synthetic path; no fixed-position
substitution, model fitting, optimized strategy selection or full order-engine claim.

Require explicit return, eligibility and block-availability timestamps. Original
strategy positions use only previous available returns; predeclared blocks and
eligibility must be known at block start and eligibility constant within block.
Semantic exogeneity remains a caller/domain-review obligation, not something
availability timestamps can prove. Test prefix invariance and reject late inputs.

Monte Carlo draws with replacement, including possible identity, use independent
PCG64 instances seeded from master seed/design/trial ID without touching global
random state. P=(1+#null>=observed)/(B+1), including ties. Exact mode enumerates
the full product permutation group including identity once; preserve multiplicity
for repeated values and cap enumeration before constructing it. No inferential
p-value after any failed, timed-out, cancelled or unstarted planned trial.

Integrate an optional bounded research worker path into Optimizer; reuse its
spawn configuration and finite suggestion interface without changing defaults.
Bound tasks/pending work/process count, per-task and total deadlines, sampled
aggregate owned-worker RSS, input/scratch bytes, and termination/join grace.
A worker is not a sandbox; limit scope is declared, including polling/OS overhead.
All trials including observed, failed and unstarted have stable IDs, seeds,
transformation/input identities and structured status. Cancellation must return
complete inventory. Test deliberate worker exception, exit, hang and RSS excess
in disposable bounded processes; never change production settings to pass.

Persist a separate versioned atomic bundle with canonical/checksummed manifest,
complete trial inventory, strategy/null/statistic/configuration/environment IDs,
array identities and numeric input snapshots. Validate file/aggregate budgets,
strict JSON schemas and duplicate keys, no pickle/object arrays or path traversal,
shape/dtype/size/hash agreement, and summary reconciliation. No executable model
loading or reconstructed missing historical evidence. Round-trip and corruption,
interrupted publication, input/result mutation and failed-run persistence tests.

Use independently enumerable tiny two-/three-row examples with hand-computed
costs and p-values, seeded MC correction and uncertainty checks, same-ID sequential/
process equality and deterministic prefix replay. Report Monte Carlo uncertainty
separately from its finite-sample corrected p-value. Include one reproducible
owned offline example and evidence bundle. Run focused Python 3.10–3.12, full
local quality/component gates, documentation and wheel/sdist checks.

Bounds: focused subprocesses <=30 seconds/512 MiB, whole experiment <=120 seconds,
workers <=4 for verification; focused suites <=180 seconds, full gate <=10 minutes.
At most three distinct substantive fixes per discovered failure class; stop on
all required passes, a proved unsupported requirement or diminishing returns.
Give concise progress during long operations. Hosted stabilization stays deferred.
