# QP-03: regression and feature diagnostics — 2026-12-31

QP-03's experimental research implementation is complete and locally verified.
It provides explicit point-in-time feature/forward-label inputs, training-only
preprocessing and pooled OLS, uncertainty/conditioning/influence diagnostics,
and versioned reproducible evidence. Baseline: `10f2e2f`. The owner's additional
instruction is implemented: **statsmodels is the sole statistics package**;
Polars and NumPy supply the table/matrix boundary. No dependency change is needed.

The work follows the local production-project-template's Python, quant,
statistical-analysis-plan and bounded verification guidance, adapted to Gambit's
existing supported runtime and experimental release boundary. See the
[owned analysis plan](qp03_regression_2026-12-31/analysis-plan.md),
[verification contract](qp03_regression_2026-12-31/verification.md) and
[architecture/review record](qp03_regression_2026-12-31/review.md).
Engineering completion does not grant actual-corpus statistical or production
approval.

## Data, fit and inference contract

`RegressionDiagnosticSchema/Data/Config/Runner/Result` declare ordered real
numeric features and units, UTC clocks, row/symbol/source/label identities,
feature publication, label horizon/publication, fit/analysis cutoffs and plan hash.
Late features and invalid label horizons fail validation. Labels are excluded
from the feature-only access method. Canonical snapshots retain every row,
including purged, missing, excluded, later-evaluation and unseen observations.

Only complete labels published by the fit cutoff enter equally weighted pooled
OLS with an explicit intercept. Scaling, feature-quantile bins and the mean-label
baseline fit on those rows alone; later observations use the frozen model and
only published labels are scored. Individual predictions and residuals remain
available. These are retrospective diagnostics, not an untouched final assessment
or an automatic replacement for P1.6 chronological fitting/selection discipline.

statsmodels supplies OLS, original-unit contrast tests/intervals, robust covariance,
VIF and classical OLS influence. Constant features are explicitly dropped;
singular estimates are nonunique and supply no coefficient inference. The report
retains rank, standardized/raw conditioning, VIF/correlations, leverage,
internally studentized residuals and Cook distance. Undefined values are null;
perfect fits at numerical precision do not invent influential-point statistics.
No observation is automatically removed and no per-row refit loop runs in the
implementation.

HC3 uses a normal reference under independent-observation assumptions; detected
overlapping serial labels suppress that inference. Bartlett HAC requires one
regular training series, explicit lags covering declared horizon overlap and a
justified broader bandwidth. One-way CRV1 cluster inference declares symbol/time
groups, independence across clusters, sample/group corrections and a Student-t
reference with groups-1 degrees of freedom. Time clusters cannot cover overlapping
serial labels; few groups are flagged. These checks expose unsupported uses;
they cannot prove independence, stationarity or model adequacy on real data.
See the primary [statsmodels OLS](https://www.statsmodels.org/stable/generated/statsmodels.regression.linear_model.OLS.html),
[covariance](https://www.statsmodels.org/stable/generated/statsmodels.regression.linear_model.RegressionResults.get_robustcov_results.html)
and [influence](https://www.statsmodels.org/stable/generated/statsmodels.stats.outliers_influence.OLSInfluence.html)
references.

Feature-bin label summaries are descriptive. Coefficient exploration is not a
strategy-family significance test, out-of-sample profitability result or automatic
QP-02 selection correction. Actual estimand, dependence, missingness, stability
and independent quant/research review remain separate gates.

## Persistence and reproducibility

Version-1 evidence uses a separate atomically and exclusively published file
with canonical/checksummed JSON and six uncompressed Arrow snapshots: original
normalized inputs and five diagnostic tables. It retains all row decisions,
preprocessing/cutpoints, coefficients, uncertainty, plan/configuration/input/
training/source identities and runtime versions. Source and built-wheel example
result identities agree exactly on the same runtime.

Loading checks file/manifest/row/column/primitive-schema budgets, checksums,
admission/summary/model inventories and identities, without importing statsmodels,
extracting archive paths or reconstructing an executable model. Unknown,
duplicate/compressed/encrypted members and corrupt or partial artifacts are
rejected; publication failure cleans temporary files. Hashes provide integrity,
not external author authentication or statistical re-execution.

The [guide](../source/regression_diagnostics.rst) documents supported inputs,
methods and limits: 20,000 rows, 32 features, 20 bins, 64 MiB input/output tables,
4 MiB manifest and 128 MiB bundle. These bounds do not claim process sandboxing
or a hard wall-time/RSS guarantee. Numerical failures raise before publishing a
successful fit.

## Verification

| Check | Result |
| --- | --- |
| macOS arm64 Python 3.10, full suite | 2,764 passed, 26 optional skips; 86% aggregate coverage; required component floors pass |
| macOS Python 3.11 and 3.12, diagnostic/public API | 50 passed on each |
| Linux x86_64 Python 3.12.14, diagnostic/public API | 50 passed; statsmodels 0.15.0; compatibility Polars runtime |
| Built macOS cp310 wheel, diagnostic/public API | 50 passed outside the source checkout |
| Explicit new-module/full mypy; Ruff | Pass |
| Strict Sphinx on Python 3.12; notebook cleanliness; native warnings; frozen lock | Pass |
| Wheel/sdist, Twine, artifact verifier | Pass; all four changed/new package modules match current source bytes |

Two expected statsmodels singular-design warnings are retained. Independent
references include exact known coefficients; original-unit HC3, Bartlett HAC and
cluster sandwich matrices; QR leverage; and leave-one-out Cook distance. Tests
also cover constants/singularity, label overlap, cluster/HAC restrictions,
nonfinite/missing data, future publication and mutation, training-only frozen
preprocessing/bins, deterministic row ordering/reports and hostile/interrupted
persistence. Loading succeeds with statsmodels imports blocked.

Linux additionally loads the macOS bundle and reproduces coefficients/covariance
within 1e-10 absolute and 1e-9 relative tolerances, with identical row decisions.
Its regenerated input/fit/result hashes may differ because platform/library
floating arithmetic differs; no cross-platform bit-identity claim is made.
The initial Linux harness's final nullable-sort assertion failed after numerical
parity checks; filtering fitted rows corrected the harness. Initial and final
records are retained. Product code and expectations were not changed for it.
Linux evidence comes from a bounded disposable local amd64 container under
emulation, not hosted CI or a portable release qualification campaign.

## Owned known-coefficient and influence example

The [offline example](../../examples/research/regression_diagnostics.py) uses
60 synthetic single-symbol daily observations with dimensionless features and
one-day labels. The clean response is `1 + 2*x1 - 0.5*x2`. The declared contaminated
fixture adds small deterministic residuals and a +20 response shock to row 17,
whose x1 is 12. Forty published observations fit the model, one is purged and
19 receive later diagnostic evaluation. No final assessment is supplied or read.

The clean coefficients recover `(1, 2, -0.5)` within 1e-10. In the contaminated
fit they are approximately `(1.9921, 3.3579, -0.5786)`. Row `synthetic-17` has
maximum Cook distance `81.1688`, visibly above the descriptive 4/n screen.
The point is retained. This is a method qualification fixture, not a traded-
strategy significance or economic-value claim.

Retained artifacts: [self-contained interactive plot](qp03_regression_2026-12-31/example/influence.html),
[clean bundle](qp03_regression_2026-12-31/example/clean.qp03),
[influential bundle](qp03_regression_2026-12-31/example/influential.qp03),
[coefficients/uncertainty](qp03_regression_2026-12-31/example/influential-coefficients.csv)
and [all row decisions/predictions](qp03_regression_2026-12-31/example/influential-observations.csv).

| macOS influential-case identity | SHA-256 |
| --- | --- |
| Input | `186675e03789e9f1eedf30bab598b77753c592ec5f34a9cf186ed664f4e8a675` |
| Fitted training/preprocessing/model | `e9ba4c3f3028e315ac3fa22ae49def3e441ed32a653883e2d1f20ebd1b7cbb28` |
| Complete result | `877c54fa541df5356b5a053e9063108ce8497c94b44dd6e41c7530d5e40f678c` |

The [evidence manifest](qp03_regression_2026-12-31/manifest.json) records retained
logs, bundles, scripts, guidance, implementation and artifact hashes. All deferred
stabilization content is preserved and excluded from this task's commit; see the
[preservation record](qp03_regression_2026-12-31/preservation.json). Stabilization
and existing production gates remain deferred. QP-04's tick-count/volume event-bar
reference slice is the next unstarted item on the data/native track; financing-
dependent strategy work still prioritizes QP-07 under its existing trigger.
