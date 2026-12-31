# QP-03 verification contract — 2026-12-31

Owner requests QP-03 regression/feature diagnostics and commit/push. Baseline:
10f2e2f (QP-02). Implementing agent owns this research/core slice under task
authority. Preserve all deferred stabilization content; no production or
quant/domain approval is implied by engineering completion.

Accept an owned Polars table with explicit numeric feature/label columns,
timestamp, symbol, unique row ID, feature publication columns, label horizon end
and publication time, plus source/label identities. Reject future features and
invalid horizons. Keep labels out of the feature-only access method. Retain all
row identities and missing/nonfinite/purge decisions. Canonicalize row order.

Fit equally weighted pooled OLS with an explicit intercept through lazy optional
statsmodels. Training rows must be observed and their labels published by the
declared fit cutoff. A separate analysis cutoff bounds retrospective evaluation.
Fit scaling and feature-quantile cutpoints only on admitted training rows; freeze
them for later rows. All feature bins and label associations are descriptive.
No outcome-derived strategy, out-of-sample profitability or factor-model claim.
Owner steering: statsmodels is the only statistics package; use NumPy/Polars for
the matrix/table boundary. Do not call SciPy or competing statistics APIs directly.
statsmodels supplies coefficient tests and confidence intervals, including its
normal/t references; its transitive numerical dependencies remain implementation
dependencies. Apply the local production-project-template as guidance.

Report original-unit coefficients, covariance method/assumptions, conditioning,
rank/constant-column decisions, VIF/correlations, predictions/residuals, leverage,
internal studentized residuals and classical Cook's distance. Constant features
are explicitly dropped; rank-deficient estimates are nonunique and have no
coefficient inference. Undefined diagnostics are null with a stated reason,
never JSON NaN/infinity. Avoid leave-one-out refits at production scale.

HC3 requires independent observations. Detect overlapping within-symbol label
intervals and suppress HC3 inference. HAC is restricted to a single regularly
sampled series with explicit Bartlett lag/correction and sufficient overlap
coverage. One-way cluster inference declares symbol/time groups, >=2 groups,
small-sample correction and t reference with groups-1 degrees of freedom;
time clustering cannot cover overlapping serial labels. Methods remain
conditional on caller/domain assumptions, not automated dependence proofs.

Persist a separate bounded atomic versioned artifact: normalized input snapshot,
schema/source/label/config/cutoff identities, preprocessing/cutpoints, all row
decisions, coefficient/feature/correlation/bin tables, environment/source hashes
and checksums. No statsmodels pickle or executable model loading. Strict load
schema, budget, table/inventory and identity reconciliation; loading must work
without importing optional statsmodels. Failed publication cleans temporary data.

Independent references: known analytic coefficients and normal equations,
QR/SVD/hat-matrix and leave-one-out Cook references, HC3 sandwich formula,
Bartlett HAC and one-way cluster sandwich calculations; statsmodels docs/API.
Acceptance covers constants/singularity, nonfinite/missing inputs, overlap and
uncertainty restrictions, late publication, horizon purging, future-mutation
and prefix invariance of fitted preprocessing/model, frozen bins, deterministic
reports and corrupt/interrupted persistence. Include an owned synthetic known-
coefficient example with a clearly identified influential row and portable plots.

Budgets: <=20,000 rows, <=32 features, <=20 bins, <=64 MiB input/table bytes;
artifact manifest <=4 MiB, complete bundle <=128 MiB. No unbounded callback or
refit loop. Verification <=120s per focused suite/experiment, <=10min full gate,
<=4 CPUs/4GiB disposable Linux container. Run Python 3.10–3.12, full regression,
type/lint/coverage/docs, example, and wheel/sdist checks. At most three distinct
fixes per failure class; stop after required passes. Actual corpus/inference
approval and deferred stabilization stay separate.
