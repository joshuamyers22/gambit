# QP-02 verification contract — 2026-12-31

Baseline: QP-01 commit 8269f3d. Owner requests QP-02 completion. Preserve deferred
stabilization content. Implementing agent owns this research/core implementation;
independent quant/domain approval and production qualification remain separate.

Declare the complete finite candidate family before execution. Owned candidates
vary lag, direction and turnover costs of the equal-asset lagged-sign return rule.
Use the QP-01 explicit input/availability/eligibility/block boundary. The statistic
is one-sided mean net simple return; rerun each rule and all costs on the actual
shared randomized path. Reset lags/positions inside each block and liquidate.
Select maximum observed statistic, with candidate-ID lexical tie breaking. No
survivor-only family or data-dependent candidate generation.

Use Holm (1979) adjusted marginal p-values: sort raw p-values ascending; compute
the clipped cumulative maximum of (m-rank)*p. This gives strong FWER control only
when every true-null marginal p-value is valid. No independence or subset-pivotality
assumption is needed by Holm. Marginal permutation validity still requires the
declared block-exchangeability null; arbitrary serial dependence is unsupported.
References: R stats p.adjust documentation and Holm's published procedure.

One trial permutes full cross-asset rows within blocks once, shared by all members.
Seeds depend on master/input/null/trial ID, never candidate order or family size.
Use existing exact/Monte Carlo transformation and bounded research supervision.
Retain complete member-by-trial outcomes, observed selection, all failures and
unstarted work. Any missing/failing member or trial suppresses all inferential
family output; no silently reduced comparison count. Preserve plus-one/ties.
Report simultaneous Hoeffding tail bounds separately from adjusted p-values.

Require a caller-provided selection-evidence identity (e.g. a P1.6 manifest hash)
and an explicit untouched held-out start/identity. Reject any input at/after that
boundary; held-out observations never enter selection or permutations. Persist
these references beside the entire declared family and selection rule. References
are caller attestations, not automatic verification of an external artifact.

Separate versioned atomic bounded evidence format with input numeric snapshots,
canonical checksummed manifest, source/config/environment/design identities,
full rectangular outcomes and reconciled summaries. Reuse QP-01 numeric parsing
and worker limits. No pickle or archive extraction. Preserve QP-01 v1 behavior.

Acceptance: independently enumerated tiny families; Holm references from closed
testing/Bonferroni intersections and optional installed statsmodels; ties, constant
statistics, single-member reduction, member/family/order invariance, monotonicity,
failed/missing inventory handling, candidate reruns, causal lags, deterministic
prefix/worker replay, global RNG isolation, cancellation/resource limits, and
round-trip/corrupt/partial persistence. Include a synthetic offline example and
retained evidence. Run Python 3.10–3.12, Linux, full regression/quality/docs and
wheel/sdist checks. Keep held-out evaluations outside all implementation tuning.

Verification limits: <=32 members, <=10,000 null trials and <=100,000 member/trial
evaluations; <=4 workers, <=512 MiB aggregate worker budget and <=120s experiment
deadline in examples. Focused suites <=180s and full suite <=10min. Stop after
required passes; at most three distinct fixes per discovered failure class.
