# QP-03 owned synthetic analysis plan — 2026-12-31

Adapted from production-project-template's STATISTICAL_ANALYSIS_PLAN and Python/
quant guidance. This is a software qualification experiment, not an approved
financial research or deployment decision. Owner: implementing agent under the
repository owner's QP-03 request. Independent actual-corpus approval remains open.

Decision: verify that the declared diagnostic can recover known coefficients,
respect information cutoffs, expose an influential observation, and retain
auditable evidence. Population: an explicitly synthetic single-symbol regular
daily grid of 60 observations. Estimand: equally weighted pooled linear response
projection with intercept. No trading action or economic-significance claim.

Features x1/x2 are dimensionless and available at their observation timestamps.
The dimensionless forward response has one-day horizon and publication at horizon
end. UTC-naive nanosecond timestamps are required. Known clean response:
`1 + 2*x1 - 0.5*x2`. A separately declared contaminated fixture adds deterministic
small cosine residuals and a +20 response shock to row 17, whose x1 is 12.
There is no stochastic simulation or seed. Inputs and plan are hashed.

Cutoffs: fit at observation 40; only observations 0–39 have published labels and
enter the fit. Observation 40 is purged. Later available rows form retrospective
evaluation; analysis time is 2026-04-01. No final untouched assessment is supplied
or consumed. Evaluation here is a method fixture, not held-out model selection.

Model: statsmodels OLS, explicit intercept, equal row weights, no fixed effects,
interactions or model search. Preserve ordered Float64 design and row identities
at the Polars/NumPy boundary. statsmodels is the sole statistics package; NumPy
handles owned arrays, scaling, linear algebra references and feature cutpoints.
Fit mean/std (ddof=0) and five feature-quantile bins only on training rows. No
imputation, winsorization, outcome-derived bins or future preprocessing. Missing
training values follow the explicit drop policy; retain all exclusion decisions.
Baseline: training-only mean response, with individual evaluation predictions
and residuals retained alongside the OLS predictions.

Primary covariance: HC3, normal reference, alpha .05, conditional on independent
observations and valid linear projection assumptions. Overlap suppresses HC3
inference. Additional implementation qualification covers explicit Bartlett HAC
and one-way corrected cluster/t inference against independent sandwich matrices;
these are not fitted competing specifications selected on this example.
P-values are descriptive coefficient diagnostics, not strategy-family tests;
QP-02 and actual-search review remain separate. Bayesian fields: not applicable.

Diagnostics: rank, constants, standardized/raw conditioning, VIF/correlation,
residuals, leverage, internally studentized residuals and classical Cook distance.
An influential point is visible if row 17 has maximum Cook distance and exceeds
the descriptive 4/n screening line; that line is not a hypothesis test. No row
is automatically removed. Show contaminated versus known coefficient values.

Acceptance: clean coefficients within 1e-10 absolute/relative tolerance;
independent coefficient/covariance/influence references within documented
1e-9–1e-10 tolerance; exact row/column/cutoff/fingerprint invariants; future-row
mutations leave training/preprocessing/fit identities unchanged; deterministic
same-runtime artifacts; all required regression and serialization checks pass.
Real-data assumptions, dependence, stability, practical utility and independent
statistical review are unassessed. No production promotion, monitoring/refit or
rollback decision applies to this synthetic diagnostic artifact.

Retain environment and source/plan/input identities, full row decisions and
predictions, coefficient uncertainty, preprocessing, tables and a portable plot.
Stop on required passes or the verification contract's resource/fix ceiling.
Changing the model to hide the influential point, fitting future distributions,
silently dropping failures, or treating exploration as final assessment falsifies
the qualification and requires a new reviewed plan.
