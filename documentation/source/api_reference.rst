API reference
=============

The supported convenience namespace is listed in :data:`gambit.__all__`.
Domain modules remain the clearest source for complete signatures and related
types.

Strategy construction
---------------------

.. automodule:: gambit.strategy
   :members:
   :show-inheritance:

.. automodule:: gambit.strategy_builder
   :members:
   :show-inheritance:

.. automodule:: gambit.strategy_components
   :members:
   :show-inheritance:

Instruments, orders, and accounting
-----------------------------------

.. automodule:: gambit.instruments
   :members:

.. automodule:: gambit.universe
   :members:

.. automodule:: gambit.pq_types
   :members:
   :show-inheritance:

.. automodule:: gambit.account
   :members:
   :show-inheritance:

Execution and risk
------------------

.. automodule:: gambit.execution_costs
   :members:

.. automodule:: gambit.cost_diagnostics
   :members:

.. automodule:: gambit.cost_sensitivity
   :members:

.. automodule:: gambit.target_positions
   :members:

.. automodule:: gambit.risk
   :members:

.. automodule:: gambit.risk_measures
   :members:

.. automodule:: gambit.risk_reporting
   :members:

.. automodule:: gambit.covariance_risk
   :members:

.. automodule:: gambit.currency
   :members:

.. automodule:: gambit.position_sizing
   :members:

.. automodule:: gambit.control_plane
   :members:

.. automodule:: gambit.var_risk
   :members:

Market data and calendars
-------------------------

.. automodule:: gambit.market_data
   :members:

.. automodule:: gambit.holiday_calendars
   :members:

Results, evaluation, and optimization
-------------------------------------

.. automodule:: gambit.backtest_result
   :members:

.. automodule:: gambit.evaluator
   :members:

.. automodule:: gambit.optimize
   :members:

Experimental strategy randomization
------------------------------------

See :doc:`strategy_randomization` for the declared strategy/null, assumptions,
execution limits and evidence format.

.. automodule:: gambit.randomization
   :members: RandomizationData, LaggedSignReturnStrategy, RandomizationConfig, RandomizationTrial, RandomizationResult, StrategyRandomizationRunner

.. autoclass:: gambit.ResearchExecutionLimits
   :members:

.. autoclass:: gambit.RandomizationResultError

Experimental strategy-family correction
----------------------------------------

See :doc:`strategy_family_randomization` for family declaration, selection,
exchangeability, Holm correction, held-out and evidence requirements.

.. automodule:: gambit.family_randomization
   :members: StrategyFamilyCandidate, FamilyResearchContext, FamilyCandidateOutcome, FamilyRandomizationTrial, FamilyRandomizationResult, StrategyFamilyRandomizationRunner, holm_adjusted_pvalues

.. autoclass:: gambit.FamilyRandomizationResultError

Experimental regression diagnostics
------------------------------------

See :doc:`regression_diagnostics` for the Statsmodels-only inference engine,
feature/label clocks, training boundary, covariance assumptions and evidence.

.. automodule:: gambit.regression_diagnostics
   :members: RegressionDiagnosticSchema, RegressionDiagnosticData, RegressionDiagnosticConfig, RegressionDiagnosticRunner, RegressionDiagnosticResult

.. autoclass:: gambit.RegressionDiagnosticResultError

Experimental streaming event bars
----------------------------------

See :doc:`event_bars` for fixed-point input, threshold/tail/order policies,
availability, bounded backpressure and factor-cache integration.

.. automodule:: gambit.event_bars
   :members: EventBarConfig, EventBarTrade, EventBar, StreamingEventBarBuilder, EventBarCapacityError, EventBarBatchError, bars_to_frame

.. autofunction:: gambit.build_event_bars

Offline quote/trade replay (experimental)
-----------------------------------------

See :doc:`quote_replay` for journal, clock, continuity, completion and bounds.

.. automodule:: gambit.quote_replay
   :members:

.. autofunction:: gambit.write_quote_trade_corpus

.. autofunction:: gambit.event_bar_vwap_factor_node

Configuration and stages
------------------------

.. automodule:: gambit.configuration
   :members:

.. automodule:: gambit.stages
   :members:

Factor research
---------------

.. automodule:: gambit.factor_identity
   :members:

.. automodule:: gambit.factor_dag
   :members:

.. automodule:: gambit.factor_cache
   :members:

.. automodule:: gambit.factor_operations
   :members:

Experimental option pricing
---------------------------

See :doc:`options_pricing` for domain, units and numerical qualification.

.. autofunction:: gambit.black_scholes_greeks
