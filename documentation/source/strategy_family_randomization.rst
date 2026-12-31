Experimental strategy-family correction
=======================================

QP-02 extends the QP-01 research boundary to a complete, predeclared family of
owned return rules. ``StrategyFamilyCandidate`` varies lag (1–64 intervals),
direction (+1 momentum or -1 contrarian) and turnover cost. Positions use the
sign of the lagged simple return divided by the total declared asset count.
All lag history and positions reset within each block; entry, flip and terminal
liquidation costs are recomputed on every path. No arbitrary strategy fitting
or general order/account-engine callback is accepted.

Declare the family and evaluation boundary
------------------------------------------

Pass a tuple of candidates with unique, bounded IDs to
``StrategyFamilyRandomizationRunner``. IDs are sorted canonically; distinct IDs
with identical models remain separate declared comparisons. The selection rule
is fixed: maximum observed mean net period return, breaking ties by lexical
candidate ID. Every declared member remains in the inventory after failure.
Do not feed only an optimizer winner or surviving candidates into this API.

``FamilyResearchContext`` requires the SHA-256 identity of the full selection
evidence, an untouched held-out identity and its explicit start timestamp. A
P1.6 walk-forward ``manifest.json`` can supply the selection evidence identity;
store the family bundle alongside that existing experiment. Preserve its full
trial and failure inventory and the mapping from those candidates to the
declared family. The reference is a caller attestation; this API does not prove
that an external search was complete, discover omitted candidates, or migrate
arbitrary P1.6 fitted models into these owned return rules.

The runner rejects input timestamps at or after the held-out start. Held-out
observations are not accepted by the API and do not enter winner selection,
null design or correction. Keep final evaluation untouched through all research
design choices; changing its identifier does not establish that discipline.

Shared null paths and marginal validity
----------------------------------------

Use QP-01's :doc:`strategy_randomization` input boundary: explicit return,
eligibility and block availability; constant block eligibility; finite arrays;
fixed clocks; predeclared contiguous blocks. Every trial permutes whole
cross-asset return rows within blocks once, then runs every candidate on that
same actual synthetic history. Contemporaneous cross-asset dependence is
preserved. Within-block ordering is randomized, requiring exchangeability for
each tested marginal null. Arbitrary serial dependence is not covered.

The shared seed namespace depends on master seed, input/null identities and
trial ID, independently of family membership, ordering, worker count or trial
budget. It deliberately differs from QP-01's per-strategy Monte Carlo namespace.
Exact single-member results match QP-01; a Monte Carlo single-member correction
equals its own unadjusted marginal p-value. Use independent PCG64 generators;
global NumPy/Python random states are untouched.

Exact mode enumerates the complete product permutation group, including identity
and repeated-value multiplicity. Monte Carlo draws uniformly with replacement.
Marginal p-values include ties and the observed identity::

   p_i = (1 + count(null_statistic_i >= observed_statistic_i)) / (1 + B)

Holm correction and supported claims
-------------------------------------

``holm_adjusted_pvalues`` sorts the complete marginal p-values increasingly.
For zero-based sorted rank ``r``, the adjusted value is the clipped cumulative
maximum of ``(m-r) * p[r]``, mapped back to candidate IDs. This is Holm's
sequential Bonferroni correction, independently checked against closed testing
over all Bonferroni intersection tests on tiny families.

Holm controls the family-wise probability of any false rejection when every
true-null marginal p-value is valid. It allows arbitrary between-test dependence
and does not require subset pivotality. Shared permutations do not make an
invalid marginal null valid. See the
`R stats p.adjust reference <https://stat.ethz.ch/R-manual/R-devel/library/stats/html/p.adjust.html>`_
and Holm (1979), *A Simple Sequentially Rejective Multiple Test Procedure*.
This implementation does not claim FDR control, economic profitability, validity
for undeclared adaptive searches, or production/domain approval.

For complete Monte Carlo runs, each member also has a simultaneous 95% Hoeffding
bound on its null tail probability, using radius ``sqrt(log(40*m)/(2*B))``.
The union bound covers all ``m`` declared members without independence across
members. These bounds concern Monte Carlo uncertainty; they are not intervals
for Holm-adjusted p-values or returns. Exact results have no Monte Carlo bound.

Complete evidence and execution limits
---------------------------------------

The shared QP-01 bounded worker supervisor enforces configured startup, task and
total deadlines, worker count, in-flight jobs, sampled aggregate owned-worker RSS
and termination grace. Its POSIX/platform, polling, parent serialization and
non-sandbox limitations remain the same. Additional family budgets cap 32
members and 50,000 total candidate/trial evaluations; existing input, null-trial
and scratch/import budgets still apply. Individual candidate failures are caught
without hiding successful peers. Worker failure/cancellation produces explicit
outcomes for every affected member and unstarted trial.

``FamilyRandomizationResult`` holds the complete rectangular inventory, including
observed, failed, cancelled and unstarted work. Missing members/trials and
inconsistent IDs/seeds/statuses fail validation. Any incomplete member in any
trial suppresses every marginal/adjusted p-value and uncertainty bound. Observed
selection is available only if all observed members completed; it supplies no
inference after later null failures.

``save/load`` publishes a separate version-1 evidence bundle atomically and
exclusively. It contains canonical/checksummed JSON plus seven numeric NPY input
snapshots. It retains all members, selection/held-out references, rule/null/
statistic definitions, limits, environment/source hashes, shared path and
permutation identities, and all member outcomes. Design, configuration, execution
and results have separate hashes. Loading reconciles inventories and summaries,
rejects unknown/duplicate/compressed/encrypted archive members and invalid
schemas/numeric headers/hashes, and never extracts paths or loads pickle.
Manifest/bundle limits are 64/112 MiB. Existing destinations are refused and
failed publication removes temporary files. Hashes establish integrity, not
author authentication or re-execution. QP-01's format is unchanged.

Run the synthetic offline example into a new directory::

   python examples/research/strategy_family_randomization.py --output /tmp/qp02-example

It writes the full predeclared selection declaration, a self-contained
``family.qp02`` bundle and a printed summary. No final held-out values are read.
Its results illustrate the method; they are not a significance claim about a
traded strategy. Quant/statistics review of an actual complete family and its
exchangeability assumptions remains necessary.
