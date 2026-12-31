Experimental strategy randomization
====================================

QP-01 provides one explicit return-based research experiment through
``StrategyRandomizationRunner``. Declare the input history, eligibility and
availability, then choose ``LaggedSignReturnStrategy`` and a fixed trial budget.

Declared strategy, null and statistic
-------------------------------------

The owned strategy holds the sign of the previous simple return, weighted by
``1 / declared_asset_count``. The first row of every block is flat; positions
reset between blocks. Each trial recomputes positions, entry/flip turnover and
terminal liquidation costs. ``cost_bps`` is the charge per unit turnover in
basis points. The statistic is the arithmetic mean of net simple period returns,
with a one-sided ``greater`` alternative.

The null assumes that whole cross-asset return rows are exchangeable inside each
predeclared contiguous block, conditional on the time grid and eligibility.
All assets move together under a uniform block permutation, preserving their
contemporaneous dependence. Within-block ordering is randomized. Eligibility
must be constant inside each block. Callers must justify block exchangeability
and choose blocks/eligibility independently of the tested outcomes; timestamp
validation cannot prove semantic exogeneity.

This reruns the declared return rule and costs. It does not fit models, execute
arbitrary callbacks, or simulate the general Strategy order/account engine.
Interpret results only for this predeclared strategy/null/statistic. A selected
optimizer winner or strategy family needs the separate QP-02 work.
Keep an untouched held-out evaluation outside design/null tuning; this API does
not manage that partition.

Explicit input boundary
------------------------

``RandomizationData`` owns detached arrays and requires:

* Strict, unique, non-NaT datetime64 timestamps on an exactly representable
  nanosecond grid. A timestamp closes a return interval.
* A finite real ``(rows, assets)`` return matrix, unique symbol names and one
  contiguous block label per row. Eligible simple returns cannot be below -1.
* A boolean eligibility matrix constant within each block.
* ``return_available_at`` matching each interval close exactly, and explicit
  ``eligibility_available_at`` / ``block_available_at`` known by block start.

The current rule uses a zero-publication-delay close convention. Its position
for the next interval uses only the previous available return. The first row is
flat. Randomized rows form synthetic histories on the fixed clock; they are
not new historical observations. The public array properties return copies.
Inputs are limited to 100,000 rows, 128 assets and 32 MiB of owned numeric arrays.

Deterministic trials and inference
----------------------------------

``RandomizationConfig(trials=999, seed=...)`` draws that many null permutations
with replacement; identity draws are allowed. Each trial has a stable ID and
SHA-256-derived uint64 seed, using a separate NumPy PCG64 generator. Worker
count and extending the trial count do not change an earlier trial's seed or
path. Global NumPy/Python random states are untouched. Replay retains the NumPy
version and implementation/environment identities.

``trials=None`` enumerates the complete product permutation group, subject to
``max_trials`` checked before constructing it. Repeated data values retain group
multiplicity. Trial zero is the observed identity in both modes. For complete
runs, ties count as exceedances and the p-value is::

   (1 + number_of_null_statistics_at_least_observed) / (1 + null_trial_count)

In exact mode this is the full-group proportion. In Monte Carlo mode it is the
finite-sample correction, including the observed case. The separately reported
``tail_probability_bound_95`` is a conservative Hoeffding bound around the sampled
tail fraction under independent uniform Monte Carlo draws, with radius
``sqrt(log(40) / (2 * null_trial_count))``. It is not a confidence interval for
economic profitability or an adjustment for strategy selection.

Bounded execution and complete failures
---------------------------------------

``ResearchExecutionLimits`` caps startup, task and total deadlines, task count,
sampled aggregate owned-worker RSS and termination grace. Runs use persistent
spawned POSIX workers, including the one-worker case. The same worker path is
available to a finite, non-adaptive ``Optimizer.run(limits=...)``; default
optimizer scheduling is unchanged. Bounded optimizer suggestions are detached
before scheduling and its function must be picklable.

Workers have at most one in-flight job each. RSS is sampled using local process
inspection; transient overshoot between samples is possible. Input/scratch
preflight provides an additional estimate. The RSS cap covers owned workers,
not parent-process serialization or a general security sandbox. Trusted task
source iteration and initial pickling are outside the preemptible job boundary.
Deadline/cancellation response includes the polling interval, process-inspection
timeout and bounded termination/join grace.

Pass a parent ``threading.Event`` as ``run(cancel_event=event)`` to cancel.
Every planned trial remains in the result as completed, failed, cancelled or
not run, with stable ID/seed and bounded error details. A completed trial also
records its actual permutation/path hashes and statistic. Any incomplete trial
suppresses the inferential p-value and uncertainty bound for the whole run.
Unavailable process inspection is recorded as an incomplete run. Invalid input
or configuration fails before planning trials.

Persistence and offline example
--------------------------------

``result.save(path)`` publishes a separate version-1 evidence file exclusively
and atomically; existing destinations are refused. ``RandomizationResult.load``
validates a bounded ZIP_STORED container, strict/checksummed canonical JSON,
numeric NPY schemas/headers/sizes/hashes, original input identities and complete
trial/summary reconciliation. It neither extracts archive paths nor loads pickle
or executable model objects. Complete, failed and cancelled runs are persistable.
Publication failure removes its temporary file.

The bundle retains input snapshots, source/symbol/block identities, strategy,
null/statistic definitions, all configuration/limits, environment and source
hashes, every trial and its outcome. ``design_sha256`` describes the mathematical
experiment; ``configuration_sha256`` includes scheduling/resource choices;
``execution_sha256`` binds those to the environment. ``results_sha256`` binds
the design and complete outcomes independently of worker count. Integrity hashes
do not authenticate an external author or re-execute a loaded experiment.

Run the owned two-asset/two-block synthetic example from the repository::

   python examples/research/strategy_randomization.py --trials 99 --workers 2 --output /tmp/example.qp01

It saves a complete replayable bundle and prints its summary and identities.
Use a new output path for each run. Research implementation/engineering evidence
does not grant statistical validity for an arbitrary real strategy; quant/domain
review of the null interpretation and the existing production gates remain open.
