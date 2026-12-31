# Gambit API stability policy

Gambit follows semantic versioning for the public Python API beginning with the
next published release. The supported root API is exactly the names listed in
`gambit.__all__`; public submodule APIs are documented in the generated API
reference. Other imported names, native implementation symbols, underscored
modules, and undocumented attributes are internal.

Compatibility is not a production-readiness claim. The canonical posture of
general, experimental, utility, and out-of-scope capabilities is defined in
[FEATURE_STATUS.md](FEATURE_STATUS.md). The distribution remains Beta until the
production-readiness plan's P0 gates are accepted.

## Compatibility

- Patch releases may fix defects and add optional parameters, but do not remove
  or reinterpret supported behavior.
- Minor releases may add APIs. A public API scheduled for removal first emits a
  `DeprecationWarning` for at least one minor release and is listed in the
  changelog with its replacement and earliest removal version.
- Major releases may remove deprecated APIs or deliberately change contracts.
- Financial correctness and security fixes may require an accelerated change.
  Such exceptions must be documented prominently with migration guidance.
- Persisted `BacktestResult` bundles have their own integer format version.
  Unsupported versions fail closed; migration must be explicit rather than
  silently interpreting an older schema.
  Writers now emit version 4; readers explicitly support versions 2 and 3 as
  well. Missing historical execution manifests and decision snapshots remain
  absent, not reconstructed from current registrations or terminal orders.
  The [data lifecycle and recovery contract](documentation/source/data_lifecycle.rst)
  defines schema ownership, migration, verified backup/restore, and corruption
  handling without expanding the supported format set.

## Experimental native APIs

QP-05's ``QuoteTrade*`` APIs, ``write_quote_trade_corpus`` and
``run_quote_trade_replay`` are experimental. Strict journal/manifest format 1
rejects unsupported schemas and requires explicit clocks/units. Synthetic
qualification does not approve an observed corpus, venue model or LAT-09.
See the [offline replay contract](documentation/source/quote_replay.rst).

`MappedFloat64Column`, `TickRing`, `TickFactorProcessor`, and the
`gambit.factor_store` generation API remain development prototypes. Native types
in the root namespace are convenient for discovery; this does not make their
storage layout, publication protocol, or concurrency contract stable. Production
promotion requires the correctness, sanitizer, crash-recovery, and performance
gates in `ADVERSARIAL_REVIEW_PLAN.md`.

`gambit.tick_backtest.TopOfBookBacktester`, its market/FIFO execution models and
book/queue record layouts are also experimental, not general Strategy backends.

## Experimental point-in-time data APIs

`PointInTimeMarketData`, `PointInTimeObservation`, `PointInTimePriceFunction`,
and `PointInTimeIndicator` are the P1.5 causal-data interfaces. They enforce
observation/publication cutoffs only for reads routed through those objects;
arbitrary callbacks and retained external arrays remain outside that boundary.
Production promotion requires representative owner-data qualification and
data/core-owner approval under `PRODUCTION_READINESS_PLAN.md`.

## Experimental walk-forward APIs

`WalkForwardConfig`, `WalkForwardInterval`, `WalkForwardFold`,
`WalkForwardSchedule`, `WalkForwardRunner`, `WalkForwardFoldResult`, and
`WalkForwardWindow` are the initial P1.6 experiment-evaluation boundary.
`WalkForwardTrialResult`, `WalkForwardTrialFailure`,
`WalkForwardOptimizationFoldResult`, and `WalkForwardExperimentResult` expose
detached in-memory optimization outcomes, including model/input SHA-256
identities and chronological out-of-sample equity.
`WalkForwardHeldoutEvaluation` binds held-out metrics to exact held-out equity
timestamps. `WalkForwardResultError` reports invalid separate-format artifacts.
`WalkForwardTrainingSet` provides cloned
warm-up/fit frames and training-only generic, covariance, and tail-risk fit
adapters. The runner owns a chronological frame and exposes only each callback's
permitted interval; optimized fitting additionally uses an exact column
allowlist and the existing `Optimizer` process scheduler. It does not inspect
the semantics of allowed precomputed columns or callback closures, freeze
arbitrary fitted objects against mutation, or serialize fitted model objects.
The versioned experiment manifest persists their caller-supplied identities,
not executable models. These APIs remain experimental until the remaining P1.6
acceptance work and quant/research-owner approval are complete.

## Experimental strategy-randomization APIs

`RandomizationData`, `LaggedSignReturnStrategy`, `RandomizationConfig`,
`StrategyRandomizationRunner`, `RandomizationTrial`, `RandomizationResult`,
`RandomizationResultError` and `ResearchExecutionLimits` are the QP-01 research
boundary. One declared return rule and turnover cost model are recomputed on
synchronized within-block return-row permutations, with a mean-net-period-return
statistic and greater alternative. Explicit availability, constant block
eligibility and block exchangeability are required. Semantic exogeneity and null
interpretation need caller/domain review; this is not a generic refit or general
Strategy order-engine test, or a strategy-family/multiple-testing correction.

Trial IDs/seeds, input/model/configuration/environment identities and all outcomes
are retained. Any failed/cancelled/unstarted trial suppresses the p-value. The
versioned bounded evidence file contains only canonical JSON and numeric NPY
snapshots, with atomic exclusive publication and strict load reconciliation.
Sampled worker RSS/deadline supervision is also opt-in for finite non-adaptive
`Optimizer.run(limits=...)`; default optimization is unchanged. See the
[research contract](documentation/source/strategy_randomization.rst) for sampling,
deadline and replay limits. These APIs remain experimental.

## Experimental strategy-family correction

`StrategyFamilyCandidate`, `FamilyResearchContext`, `StrategyFamilyRandomizationRunner`,
`FamilyCandidateOutcome`, `FamilyRandomizationTrial`, `FamilyRandomizationResult`,
`FamilyRandomizationResultError` and `holm_adjusted_pvalues` implement QP-02's
declared finite family. Lag/direction/cost variants rerun on synchronized block
permutations. Holm-adjusted marginal p-values require valid individual nulls;
arbitrary between-member dependence is allowed. Any missing/failed evaluation
suppresses all family inference. Candidate ordering, fixed observed selection,
selection-evidence identity and an excluded final held-out boundary are retained
with all outcomes in a separate versioned atomic evidence format. Caller-provided
references cannot prove an external search was complete. See the
[family contract](documentation/source/strategy_family_randomization.rst).
These APIs remain experimental; actual-family/null review and production gates
remain open. QP-01's existing formats and behavior are unchanged.

## Experimental regression diagnostics

`RegressionDiagnosticSchema`, `RegressionDiagnosticData`,
`RegressionDiagnosticConfig`, `RegressionDiagnosticRunner`,
`RegressionDiagnosticResult` and `RegressionDiagnosticResultError` are QP-03's
experimental descriptive boundary. Polars owns explicit UTC feature/forward-label
tables and units; only published complete training rows fit preprocessing and
Statsmodels pooled OLS. Statsmodels is the sole statistics package. HC3/HAC/one-way
cluster uncertainty has explicit assumptions; unsupported or nonidentified
inference is suppressed. Full row decisions, frozen feature bins, original-unit
coefficients, conditioning/VIF and classical influence are persisted with plan,
input, training, configuration and source identities. Version-1 atomic evidence
contains bounded JSON/Arrow snapshots, never executable model pickles. See the
[diagnostic contract](documentation/source/regression_diagnostics.rst).
Retrospective evaluation and coefficient exploration do not grant final-assessment,
actual-corpus statistical, strategy-selection or production approval.

## Experimental streaming event bars

`EventBarConfig`, `EventBarTrade`, `EventBar`, `StreamingEventBarBuilder`,
`EventBarCapacityError`, `EventBarBatchError`, `bars_to_frame`, `build_event_bars`
and `event_bar_vwap_factor_node` are QP-04's first experimental slice. Tick-count
and whole-trade volume thresholds use integer ticks/lots and explicit source
publication nanoseconds. Crossing trades retain overshoot; no split or carry is
implied. Duplicate/late input and capacity/arithmetic violations fail explicitly;
chunks retain an accepted prefix. Tail emission needs explicit terminal time.
Registry/pending/frame budgets are enforced without silent output eviction.
Independent batch parity and actual mapped VWAP cache reuse bind source/config/
availability-axis identities; timestamps are never stored as float cache values.
See the [bar contract](documentation/source/event_bars.rst). Sampling does not
approve independence, predictive value, observed feed latency or production use.

## Experimental forecast APIs

`ForecastScaleCap`, `ForecastScalarEstimator`, `FittedForecastScalars`,
`ForecastCombinationEstimator`, `FittedForecastCombination`,
`FixedForecastCombiner`, `ForecastCombinationResult`, and
`ForecastCombinationResultError`, and `MissingForecastPolicy` are the P2.3
rule-forecast boundary. They accept
long-form Polars rows keyed by timestamp, symbol, and rule; retain detached
raw/scaled/capped/contribution evidence; and emit combined `raw_forecast` rows
compatible with the existing risk sizers. Scalars may be fixed inputs or fitted
from wide historical rule columns through a declared cutoff and minimum-history
requirement. Inverse-volatility weights, empirical correlation, and a bounded
diversification multiplier can likewise be fitted from complete historical rule
rows. ``WalkForwardTrainingSet.fit_forecast_scalars`` and
``fit_forecast_combination`` confine both fits to the permitted training
interval. Missing rules use an explicit fail, zero, or renormalize policy.
``ForecastCombinationResult.save`` atomically persists combined forecasts and
their full contribution ledger in a separate versioned manifest plus two
checksummed Arrow tables; ``load`` verifies schemas and reconciliation before
returning detached evidence. Quant/research-owner approval remains outside this
experimental boundary.

## Experimental cost-diagnostic APIs

``CostTurnoverAnalyzer``, ``CostTurnoverReport``, and ``CostPeriod`` are the
initial P2.4 reporting boundary. They aggregate explicitly attributed,
incremental gross/net P&L and executed trades by calendar period, instrument,
and rule. The analyzer reconciles ledger cost drag to signed fee and commission
fields and treats slippage already embedded in execution prices as part of gross
P&L, not a second charge. ``ExecutionPriceDiagnostic`` is the immutable fill
boundary for raw reference, modeled slippage/impact, rounding, execution price,
and model identity. Built-in simple simulation produces it; account and callback
ingestion revalidate it, and reports expose model-separated monetary effects plus
missing-evidence counts. These reporting APIs do not infer rule ownership for
shared positions.

``CostSensitivityCase``, ``CostSensitivityRunner``,
``CostSensitivityResult``, and ``CostSensitivityVariant`` are the experimental
repeatability boundary for P2.4 sweeps. Each independently evaluated case keeps
canonical immutable assumptions, a seed, input/strategy/case SHA-256 identities,
and a buffered/unbuffered label. Results require the same finite metric names and
retain long-form rows in declared case order. Paired comparisons report observed
differences only. The runner does not implement the P1.7 target buffer or prove
that a callback applied its declared assumptions; representative evidence is
still required.

## Experimental executable-target APIs

``ExecutableTargetBuilder``, ``ExecutableTargetResult``,
``ExecutableTargetInputs``, ``ExecutableTargetRule``, ``TradableUnitRule``, and
``TargetRounding`` form the P1.7 conversion and Strategy-adapter boundary. They
translate base-currency exposure targets through point-in-time
positive local prices, contract multipliers, and explicit FX into deterministic
whole-lot targets. Each unit rule may declare an inclusive symmetric
base-currency no-trade band around its rounded target. Diagnostics retain the
unbuffered quantity, buffer decision, achieved exposure, and actual tracking
error; incremental proposals account for current holdings and all still-open
orders. The result exposes a detached standard exposure table for the
post-rounding/post-buffer state and can calculate the existing point-in-time risk
measures over that achieved state. Optional risk policies admit each nonzero
proposal through the same ``decide_order`` boundary used by ``Strategy`` while
including caller-supplied pending orders and earlier accepted target orders.
Detached decisions preserve rejected proposals; returned orders and achieved
risk include accepted quantities only. A rule returning these orders to
``Strategy`` still receives admission against then-current engine state. The
long-only and maximum-position policies may identify a buffered proposal as a
required reduction; that proposal bypasses the band but still must pass ordinary
admission. Custom policies can opt into the same behavior with a non-mutating
``requires_reduction(order, context) -> bool`` method. The builder does not
submit orders.

An ``ExecutableTargetRule`` input provider receives the current timestamp,
account, and strategy context and returns explicitly timestamped inputs. The
adapter automatically supplies Strategy's open orders to the builder and retains
the latest detached result. Returned orders still pass Strategy validation and
final policy admission. Applications must register equivalent policies on the
adapter and Strategy; the adapter cannot mutate Strategy configuration.

## Internal scheduling and debugging storage

Simulator-result order membership and engine-applied fill aggregation use
batch-local identity indexes. Trade order, whole-unit validation, fill bounds,
remaining quantities and scoped rollback are unchanged. The two bookkeeping
steps take linear work in eligible orders plus returned fills and temporary
storage proportional to the current batch, without indexing retained history.
Accounting, callbacks and other execution stages have separate costs; this does
not make the complete engine linear or bounded-memory.

`Strategy.orders_iter` and `Strategy.trades_iter` are internal, fixed-length
sparse sequences, not concrete lists. Indexed bucket reads and list-like bucket
mutations remain available; reading an empty bucket does not retain storage.
The outer sequence does not support adding, removing, or replacing timestamp
slots. Explicit outer slices materialize a list of live bucket views, so avoid
full slices of large timelines. Use `Account.trades()` for canonical trade
history; `trades_iter` remains a legacy debugging aid and is not populated by
execution. This storage change does not introduce a bounded-history policy or
skip idle timestamps in the execution loop.

## Execution provenance

`Strategy.capture_execution_provenance()` snapshots current runtime options,
ordered component descriptions and the stage graph. `run()` calls it before
execution. Registration alone does not finalize a snapshot; recapture after edits.
Source hashes and dataclass parameters do not capture arbitrary callback state,
closures, globals, external data or transitive dependencies. The manifest lists
unresolved scope and must not be treated as a complete reproducibility certificate.
Result provenance is detached from later registrations or parameter changes.
Use [HISTORICAL_OUTPUT_DISPOSITION.md](HISTORICAL_OUTPUT_DISPOSITION.md) to
classify pre-correction bundles and downstream reports. Missing provenance is
not evidence that an older result is unaffected.

Invalid option types and duplicate YAML keys now fail at the configuration
boundary. Before-run changes to the existing runtime lag/log/final-calculation
attributes are validated and captured. Accounting initialization cannot be
changed in place. Detected mid-run option/provenance/registration drift prevents
result publication; this does not roll back all earlier callback/account effects.
Use a fresh strategy after a failed run. Arbitrary custom callback mutation of
its own state is unresolved, not prohibited by this check.

## VWAP pricing causality

Construction, rule admission and built-in VWAP execution now share execution-
window validation: submission/end timestamps must be NumPy datetime scalars,
non-NaT, and end must not precede submission. Rule admission rejects an invalid
window before any new risk decisions. `VWAPMarketSimulator` checks all VWAP
windows before pricing or filling any order in that invocation, including direct
calls and orders changed after admission. Invalid windows can no longer trigger
immediate backup-price fills. Fix invalid terms and rerun affected backtests.
Zero-duration windows, equivalent NumPy timestamp units and valid end-time edits
remain supported. This does not freeze window fields, impose custom-simulator
policy or expand callback rollback guarantees.

`VWAPMarketSimulator` now excludes observations after the fill timestamp, including
when its calendar-day boundary trigger executes before the requested VWAP end.
Affected historical backtests must be rerun: the old calculation could use future
prices/volumes and change P&L. Available observations still use the existing
positive-price/positive-volume filter, submission-time lower bound and requested
end-time/stop rules; an empty observed window uses the existing current-heartbeat
backup or fails when none is configured. Trigger timing and fill quantities are
unchanged. This is not an exchange-session calendar, streaming VWAP optimization,
or a guarantee that user-supplied indicators themselves are free of look-ahead.

## VWAP stop inputs

`VWAPOrder.vwap_stop` must be a finite real number or floating NaN (the explicit
no-stop sentinel). Construction, rule admission and built-in simulator preflight
share this policy. Positive/negative infinity no longer silently disable the
stop; booleans, strings, arrays and other non-real values are rejected. Use NaN
instead of infinity to intentionally disable a stop, and rerun affected backtests.
Finite negative/zero and NumPy scalar stops remain supported. The existing buy
`price <= stop`, sell `price >= stop`, elapsed-window prorating and cancellation
rules are unchanged. Invalid rule batches stop before risk evaluation; invalid
built-in execution batches stop before any fills/cancellations. Stop terms remain
mutable and outside scoped callback rollback; this does not change standalone
risk-policy or custom/native simulator behavior.

## Simple simulator limit validation

`SimpleMarketSimulator` rechecks the current limit price as a finite real number
at the marketability comparison, after price/slippage callbacks and rounding.
NaN/Inf, booleans, strings and other invalid terms now raise instead of bypassing
the limit comparison or depending on NumPy coercion. This applies to direct calls
and post-admission mutations; finite negative/zero limits remain valid. Missing
market prices still defer execution without reaching this check. Invalid limits
abort candidate construction before the simulator applies any batch fills.
Limit terms and arbitrary callback side effects are not rolled back, and custom
simulators retain responsibility for their own execution policy.

## Strategy roll identity

Roll legs expanded through `Strategy` receive matching private
`_gambit_roll_id` metadata derived from the number of previously recorded order
legs/proposals and the command position in the current callback batch. Identical
submission sequences produce identical IDs without memory addresses; separate
rolls, including repeated submissions of one source command, get separate pairs.
Risk-rejected orders still count toward subsequent submission positions.
IDs are scoped to one strategy, not globally unique across accounts or runs.
Source commands remain unchanged. Standalone `RollOrder.legs()` and rule
validation without a strategy prefix retain their existing process-local
identity; do not treat those IDs as stable replay identifiers. User metadata,
callback state and timing telemetry may still differ across runs.

## Callback order ownership

`decide_order` validates the proposed quantity and every context order whose
`is_open()` is true before invoking any policy, including an empty policy list.
Quantities must be finite, nonzero whole units; fractional values, NaN/Inf,
booleans and numeric strings raise `ValueError` instead of producing a decision.
This preflight does not mutate orders or invoke account/policy callbacks. Filled
or cancelled context orders may retain zero remaining quantity. Valid signed
and NumPy quantities, unscheduled proposal timestamps, policy ordering and
first-rejection behavior remain supported. The scan is linear in context orders;
it does not index retained history. This is quantity validation, not full rule
admission, terminal-order replay prevention, or validation of policy parameters
and type-specific order terms. Direct policy `evaluate` calls bypass this
orchestrator boundary; use `decide_order` for validated pre-trade decisions.

Rule admission rechecks a real `Contract`, a NumPy datetime scalar and actual
`TimeInForce`/`OrderStatus` enums using the construction-time type policy.
Strings, integers and array-wrapped timestamps are not substitutes. A submitted
timestamp must be non-NaT and equal the current strategy heartbeat; equivalent
NumPy datetime units remain supported. Construction may still leave the default
NaT for an unscheduled order. Malformed batches fail before risk evaluation;
assign valid typed fields before returning orders. This does not add historical
replay protection, change standalone risk calls, or freeze shared contract data.

One rule-return batch may contain each order object only once and may not return
an order that was pending when the callback began, even after cancelling it.
Violations reject the whole batch before risk evaluation and restore protected
pending fields. Return a newly constructed order for a new submission; distinct
objects with identical values are supported. Identity checking is local to the
batch and captured pending set, not a persistent order-ID/replay registry or a
historical resubmission guarantee. It does not scan retained order history.

Rule-return admission rechecks non-roll order quantities as finite, nonzero whole
units and `LimitOrder.limit_price` as a finite real number. Booleans and numeric
strings are invalid. An invalid order rejects its entire callback batch before
risk decisions or execution; use valid numeric fields and rerun with a fresh
strategy. Valid edits before submission preserve object identity and metadata,
including finite negative/zero limit prices. This does not freeze numeric fields
after admission or extend validation to standalone risk-policy calls.

`RollOrder.legs()` revalidates contract types, distinct same-group contracts,
and finite nonzero whole quantities with opposite signs at expansion, not only
construction. Only an `OPEN` roll command can expand into fresh market legs.
Rules returning invalid rolls now fail before their batch reaches risk decisions
or accounting; fix the command and rerun with a fresh strategy. Unequal-sized
and valid pre-submission edits remain supported. This does not make roll terms
immutable or add all-or-none execution across custom simulators/risk policies.

Rule and simulator callbacks must preserve pending orders' contract reference,
submission timestamp (value and NumPy unit), and time-in-force. Rules may cancel
pending orders but not resize or fill them. Risk policies must preserve the
protected identity fields, quantities and statuses of proposed/pending orders.
Violations now fail closed; callback failure restores these five fields.
Custom metadata, order-type-specific terms and other external state remain
outside this scoped rollback contract; this is not global order immutability.

## Experimental fused option batch

`black_scholes_greeks(call, S, K, t, r, sigma, q=0.0)` returns detached NumPy-owned
float64 arrays named `price`, `delta`, `gamma`, `theta`, `vega`, and `rho`, with
NumPy broadcast shapes (zero-dimensional arrays for all-scalar input). Flags are
boolean; other terms are real numeric inputs. S/K/t/sigma must be positive and
finite, r/q finite. The endpoint rejects expiry, zero volatility, invalid shapes,
types and nonrepresentable results without returning partial outputs. Snapshots
precede GIL-released numerical work; input, output and cross-output buffers never
alias. Concurrent mutation during snapshot capture needs caller synchronization.
Theta is per day/365; vega/rho per percentage point. Existing individual APIs and
their legacy out-of-domain behavior are unchanged. This additive experimental
endpoint does not approve options settlement/lifecycle or production promotion.

## Deprecation implementation

Deprecations must include all of the following:

1. A `DeprecationWarning` with `stacklevel=2` at the old call site.
2. A documented replacement and earliest removal release.
3. Tests for both the warning and the replacement.
4. A changelog entry under a dedicated deprecations heading.
