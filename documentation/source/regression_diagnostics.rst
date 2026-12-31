Experimental regression and feature diagnostics
================================================

QP-03 provides an explicit Polars-to-NumPy-to-statsmodels boundary for descriptive,
equally weighted pooled OLS. It retains information cutoffs, missing-data decisions,
preprocessing, uncertainty and row-level diagnostic evidence. It does not select a
trading strategy or approve a model for production.

statsmodels is the sole statistics package used by this API. NumPy owns the numeric
matrix and transformation boundary; Polars owns the tabular boundary. OLS,
coefficient tests/intervals, VIF and OLS influence come from statsmodels. Its
transitive numerical dependencies are not separate user-facing inference engines.
Install the existing ``research`` extra to run a fit. Loading a saved artifact
does not import statsmodels or reconstruct an executable fitted model.

Explicit input and information clocks
--------------------------------------

``RegressionDiagnosticSchema`` declares ordered feature columns, one feature
publication column per feature, feature/label units, and the timestamp, symbol,
row ID, forward label, horizon-end and label-publication columns. Names are
explicit; ``intercept`` is reserved for the model's constant term. Example::

   schema = RegressionDiagnosticSchema(
       features=("feature_a", "feature_b"),
       feature_available_at=("a_known", "b_known"),
       feature_units=("dimensionless", "dimensionless"),
       label_unit="simple_return",
   )
   data = RegressionDiagnosticData(
       frame, schema, source_id="owned-input-revision", label_id="declared-forward-return-v1"
   )
   config = RegressionDiagnosticConfig(
       fit_cutoff="2026-01-31", analysis_as_of="2026-03-01",
       analysis_plan_sha256=plan_sha256, covariance="HC3", missing="drop"
   )
   result = RegressionDiagnosticRunner(data, config).run()

All time columns must be nonnull, timezone-free Polars Datetime values exactly
representable in nanoseconds, declared as UTC (``schema.clock``). Normalize any
timezone-aware source to UTC before removing its timezone. Symbols and unique
row IDs are bounded strings; each timestamp/symbol pair is unique. Observations
are sorted canonically by timestamp, symbol and row ID. Features and labels are
real numeric Float64 snapshots; booleans, categories and object values are rejected.
Undeclared extra columns are excluded from the owned snapshot.

A feature must be published by its observation time. A forward label's horizon
must end after that time and publication cannot precede the horizon end. The
label definition/units and source identities are caller declarations; timestamps
cannot prove that a source's feature computation was causal or economically valid.

``data.features_as_of(time)`` returns only observed feature/identity/publication
columns, without labels or horizons. ``diagnostic_frame()`` explicitly returns a
detached retrospective input snapshot including forward labels. Keep that second
method outside causal strategy feature access.

Training and later diagnostic evaluation
-----------------------------------------

Only complete observations whose labels were published by ``fit_cutoff`` enter
the equally weighted fit. Rows observed by that cutoff with later label publication
are purged, including overlapping horizons or delayed publication. Other missing
or nonfinite training values follow the explicit ``drop`` or ``error`` policy;
no imputation occurs. Every input row remains in the outcome table with identity,
partition, reason and ``fit_used`` flag.

Later observations through ``analysis_as_of`` receive frozen-model predictions.
Residuals and label summaries use only labels published by that analysis time.
Unseen, purged and excluded rows are retained without invented predictions.
Missing later labels can retain a prediction while their residual is null. A
training-only mean-response baseline supplies separate predictions/residuals.
This is retrospective diagnostic evaluation, not an untouched final assessment.
Keep model selection and final assessment separate and use the existing P1.6
walk-forward boundary for a declared chronological refitting procedure.

Training-only mean/std scaling (ddof=0) is enabled by default. Feature-quantile
cutpoints also use only admitted training rows; duplicate/boundary cutpoints are
collapsed. Frozen bins apply to later rows using right insertion at an edge.
The artifact retains cutpoints, per-row bins and training/evaluation summaries.
Feature-bin label associations are descriptive. No outcome-based trading rule or
out-of-sample predictive claim follows from those associations.

Model, rank and diagnostics
-----------------------------

The design matrix contains an explicit intercept followed by active declared
features in order. Constant training columns are dropped explicitly, with null
VIF/correlations and a recorded constant status. statsmodels OLS uses its
pseudoinverse solve. Singular fits retain nonunique descriptive estimates and
suppress coefficient inference; standardized/raw conditioning and rank remain
visible. Original-unit coefficients and covariance account for fitted centering
and scaling. Estimates are not automatically screened by their p-values.

Tables include coefficients/intervals, VIF/correlations, predictions/residuals,
leverage, internally studentized residuals and classical Cook distance. Influence
uses the original OLS residual scale, independently of robust coefficient
uncertainty. No leave-one-out refit loop runs in the implementation. Perfect fits
at numerical precision and unit-leverage cases have undefined influence fields
represented as null; they do not become JSON NaN/infinity. The same rule applies
to undefined coefficient statistics. No observation is automatically deleted.

Choose uncertainty assumptions explicitly
------------------------------------------

``covariance="HC3"`` uses heteroskedasticity-robust uncertainty with a normal
reference, conditional on independent observations. Detected within-symbol
overlapping label intervals suppress HC3 inference. A positive horizon alone
does not establish independence when intervals do not overlap.

``covariance="HAC", hac_lags=L`` uses statsmodels Bartlett HAC with small-sample
correction and a normal reference. This slice requires one regularly sampled
training series after missing-data decisions. Lags are explicit, smaller than the
sample, and must cover the declared horizon overlap. Dependence beyond that
horizon still needs a justified bandwidth and domain review. Irregular samples
and pooled panels are rejected for this HAC endpoint.

``covariance="cluster", cluster_by="symbol"`` or ``"timestamp"`` uses one-way
CRV1 uncertainty, group/sample correction, and Student-t reference with
``groups-1`` degrees of freedom. At least two groups are required. Clusters must
be independent; this is not two-way clustering or generic panel HAC. Timestamp
clusters do not cover overlapping serial labels, so those cases suppress
inference. Symbol clusters allow within-symbol dependence but do not establish
independence across market instruments. Few groups receive an explicit warning;
having two groups does not establish a reliable asymptotic approximation.

For suppressed inference, estimates and descriptive evidence remain available
while covariance, coefficient standard errors, intervals and p-values are null.
The method, assumptions and suppression reasons are retained. See the
`statsmodels covariance reference <https://www.statsmodels.org/stable/generated/statsmodels.regression.linear_model.RegressionResults.get_robustcov_results.html>`_
and `OLS influence reference <https://www.statsmodels.org/stable/generated/statsmodels.stats.outliers_influence.OLSInfluence.html>`_.
Actual-corpus assumptions and repeated-search correction remain separate review
obligations; QP-02 is not implicitly applied to coefficient exploration.

Evidence and owned example
---------------------------

``result.report`` returns detached metadata. ``result.table(name)`` returns
detached ``coefficients``, ``observations``, ``features``, ``correlations`` or
``bins`` tables. Input, training/fit, configuration, complete result and execution
identities are distinct. Fitted identities exclude later inputs and the analysis
cutoff, so future mutations cannot silently refit preprocessing. The environment
retains library versions, source hashes and available base revision/lock identity;
source hashes identify uncommitted implementation bytes independently of the base
revision. An analysis-plan SHA-256 is required but is not proof of plan approval.

``save/load`` uses a separate version-1 atomic exclusive evidence bundle containing
canonical/checksummed JSON and six uncompressed Arrow tables: original normalized
inputs plus all diagnostic tables. Loading checks schemas, row/column/byte budgets,
hashes, admission inventories, summaries and identities. It rejects unknown or
duplicate/compressed/encrypted members, does not extract paths, and never loads
pickle or statsmodels model objects. Interrupted publication removes temporary
files; existing destinations are refused. Hashes establish integrity rather than
author authentication or independent statistical re-execution.

Budgets cap 20,000 rows, 32 features, 20 bins, 64 MiB input/output-table bytes,
4 MiB manifest and 128 MiB bundle. These bound supported work and evidence; they
are not a process sandbox or a hard wall-time/RSS guarantee. Numerical failures
raise explicitly instead of publishing a successful partial fit. Bit-identical
floating results across library/platform changes are not promised; retain
environments and validate numerical drift with declared tolerances.

Run the synthetic qualification into a new directory::

   python examples/research/regression_diagnostics.py --output /tmp/qp03-example --plot

The optional plot uses the existing visualization extra and writes self-contained
Plotly HTML. The example retains its analysis plan, clean/influential evidence,
CSV tables and row-level evaluation predictions. Its planted influential row is
visible through Cook distance and coefficient changes. The demonstration is
software qualification, not evidence for a traded strategy or production model.
