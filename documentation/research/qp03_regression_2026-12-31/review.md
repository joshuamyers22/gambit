# QP-03 bounded verification and architecture review

Requirement: PRODUCTION_READINESS_PLAN QP-03; owner asks implementation and
commit/push, with statsmodels as the only statistics package and the local
production-project-template as guidance. Baseline: 10f2e2f. Material research
numerical change; implementing agent owns software verification. This is not an
independent domain/statistical approval or release certification.

Guidance consulted: template README/AGENTS, PERSONAL_ENGINEERING_DEFAULTS,
PYTHON_ENGINEERING_GUIDE, QUANT_STATISTICAL_LEARNING_POINT_OF_VIEW,
STATISTICAL_ANALYSIS_PLAN, AGENTIC_VERIFICATION_LOOP and the quant archetype's
regression boundary. Adopted: explicit Polars/owned NumPy/statsmodels boundary,
units/UTC/ordered design, training-only learned steps, plan/input/code/environment
identity, a simple baseline, individual later predictions, immutable publication,
independent numerical references and bounded evidence-changing verification.
Gambit's existing runtime matrix, mypy, release posture and deferred stabilization
remain authoritative; no template governance or unrelated tooling was copied in.

## Blocking rubric and evidence

| Dimension | Required threshold | Evidence |
| --- | --- | --- |
| Declared research outcome | Known coefficients within 1e-10; visible planted influence; full explanatory tables | Analytic/tiny references and clean/influential example |
| Causality and sample integrity | No future feature publication; purge unavailable training labels; frozen preprocessing under future mutation; all row decisions retained | Temporal/missing/prefix tests |
| Numerical/statistical validity | Independent HC3/Bartlett/cluster matrices, QR and leave-one-out influence; explicit singular/undefined behavior | Numerical reference tests; covariance assumptions retained |
| Persistence and integrity | Atomic exclusive publication, complete inventory, bounded primitive schemas, no model execution at load | Round-trip, malformed/partial artifact and blocked-import tests |
| Compatibility and delivery | Supported Python/platform checks, full regressions, type/lint/docs and actual wheel/sdist | Retained verification logs and artifact identities |

All blocking engineering thresholds passed. Actual-corpus assumptions and
independent quant/research approval remain open. Verification ceilings and stop
rules are in verification.md; passing repeated unchanged checks is not counted
as new evidence.

## Observed findings and dispositions

1. statsmodels 0.15 caps auxiliary VIF R-squared below one, returning a finite
   value for an exactly collinear design. Separate linear-algebra identification
   now reports dependent columns as perfect collinearity; no finite cap is
   presented as identified variance inflation. Singular coefficient uncertainty
   is suppressed. Independent singular/tiny references pass.
2. Direct distribution calls were replaced before numerical qualification in
   response to owner steering. Statsmodels contrast tests now provide original-
   unit normal/t tests and confidence intervals. VIF and classical influence
   also use statsmodels; NumPy is the matrix/transformation/reference boundary.
3. Artifact parsing validates bounded primitive Arrow schema and row limits
   before materializing tables, then checks exact output schema, row admission,
   training/fit identities and complete-result hashes. Load works with statsmodels
   imports explicitly blocked. Integrity is not publisher authentication.
4. The first Linux harness ranked nullable Cook-distance rows without filtering
   fitted observations. Its final assertion saw null rows first, after all 50
   tests, macOS artifact loading and numerical parity had passed. Corrected only
   the disposable harness to select fit_used, as the example already does. The
   retained initial record and corrected final run disclose this harness failure.
5. Singular-design tests produce two expected statsmodels SingularMatrixWarnings.
   They are retained, not described as warning-free. The result also records
   nonidentification and suppresses coefficient inference.

## Architecture and limits

regression_diagnostics.py owns schemas, temporal admission, identities and detached
results. _regression_fit.py lazily imports statsmodels and performs the declared
numeric fit/diagnostics. regression_diagnostics_io.py owns bounded file parsing
and atomic publication. The example composes those APIs and optionally uses
existing Plotly visualization; no statistics package is substituted.

No arbitrary callback, repeated leave-one-out implementation, source fetching,
model pickle, implicit imputation, outlier deletion, adaptive search or final-
assessment management is introduced. Resource budgets constrain rows, columns,
bins and evidence; they are not a process sandbox or hard wall-time/RSS limit.
Cross-platform drift is assessed with declared tolerances, not a bit-identical
floating-point promise. The full existing research/financial suite remains the
regression safety net. No new dependency is added; the deferred manifest/lock
edits are preserved and excluded from the commit.

Disposition: complete the experimental engineering slice, retain actual-corpus
review as a separate gate, and stop after the required passes. No production,
security-policy or governance approval is inferred from this review.
