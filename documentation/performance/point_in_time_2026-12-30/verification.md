# SP-06 verification plan — 2026-12-30

Requirement: project-plan SP-06; repository owner requests completion. Starting
revision `0769ce4432fa39c7ab9d3d6298c2dbe770c5d904`, clean worktree. Use the
production project template's bounded verification loop and causal-data guidance.
Implementation by agent under owner task authority; independent financial/release
review and supported-platform CI remain separate. No local project memory file.

## Scope and blocking invariants

First fuse `_eligible` filter/sort/revision resolution into one lazy collection
and verify the final observation sort is redundant after ordered unique.
Eliminate the per-prior-read global minimum query by representing an unbounded
lower endpoint internally. Preserve all public signatures, validation, revision
selection, inclusive publication/window boundaries, warning/error/skip policies,
frame schema/ordering/ownership, provenance and arbitrary query order. No global
newest cache, future-assisted precomputation, GIL/native change, index/cache or
new public API unless the bounded first experiment establishes a need.

Independent Python row-selection oracle must match exact/prior/window results
on shuffled multi-symbol/field, multiple/delayed revisions, pre-epoch timestamps,
empty/missing/stale cases and shuffled/backward/repeated query orders. Future
perturbation must leave earlier outputs unchanged; mutated constructor/returned
frames must not change subsequent reads or fingerprints. Keep existing adapter,
strategy, provenance and validation tests. Compare full traded strategy outputs
and causal indicator values with unchanged input/configuration identities.

## Outcome and predeclared measurements

- Profile 50 prior reads on 1,000/10,000 rows; count actual Polars collections
  outside timed loops. Target one collection per read, formerly five.
- Three read cases (exact, prior, window), each at 1,000 and 10,000 synthetic
  rows with ten symbols, two fields and two publications per observation.
  Each fresh worker times 50 deterministic out-of-order reads, five rounds;
  use its median complete loop wall/CPU. Construction is timed separately.
- Full strategy at each row count: two fresh 24-heartbeat traded strategies per
  worker, causal indicator and price adapter, real simulator/FIFO/valuation/
  result construction. Time `Strategy.run`, export/hash complete results and
  input provenance outside timing; construction/setup measured separately.
- Ten alternating fresh-worker pairs for each of eight cases: 160 workers in
  one campaign. Measure wall/CPU, process peak RSS, setup and output identities.
  Same fixed Polars/OpenBLAS thread counts (one), normal GC, frozen dependencies;
  source-exact isolated before/after packages, no concurrent builds/checks.
- Adoption: >=25% median reduction in repeated prior-read time at both sizes,
  one collection/read, full output/oracle parity, no >5% median wall/CPU/RSS
  control regression without a separately declared once-only investigation.
  Constructor/setup controls use a 10% investigation threshold for sub-ms noise.
  Report full strategy effect separately; never substitute a lookup gain for it.

## Bounds and stop

Workers sequential, <=60 seconds/512 MiB aggregate RSS; campaign <=300 seconds.
Focused oracle/profiles <=60 seconds/512 MiB, full gate under existing repository
bounds. At most two substantive corrections after the initial candidate.
Stop on rubric pass, retained rejection, diminishing returns, or ceiling.
If fusion meets the rubric, defer index/cache work to an owned larger workload;
no speculative second optimization. Retain every adverse result and follow-up.
Run the full quality gate and wheel/sdist checks, update plan/changelog and
maintained report, then commit/push under the standing instruction. No production
approval is inferred from local passes or implementing-agent review.

## Harness preflight, before the timed campaign

Both full packages pass the same 33 causal tests. Instrument the actual native
`PyLazyFrame.collect` via cProfile, because installed Polars 1.44.1's eager path
bypasses public `LazyFrame.collect`. Prior baseline/candidate counts are 250/50.
Preflight corrected benchmark JSON serialization and disabled optional trade
logging equally in both strategy fixtures; this is not a production change.
All result tables/indicators/counters and input/configuration identities agree.
Execution provenance intentionally fingerprints `PointInTimeMarketData` source:
retain both complete snapshots and permit exactly that class-source digest change
and its resulting run fingerprint; all other provenance fields must match.
Checks/builds have completed before the main campaign starts. Work began Dec 30;
completion and campaign occur Dec 31 in the configured local timezone.

## Exit — 2026-12-31

Passed the local rubric on the initial production candidate; no index/cache and
no further performance campaign. 160 workers/38.28 s; prior gains 33.33%/36.22%,
full traded strategy gains 9.90%/12.76%; all output identities agree, one native
collection/read and no adverse operation wall/CPU/RSS threshold crossing.

Later review of prior-push CI added a bounded prerequisite, outside the timed
comparison: a clean frozen Python 3.12 install reproduced missing Cython and
setuptools for the standalone FIFO builder. Declare/lock both developer tools;
all 174 pre-existing package/version identities remain unchanged. All ten
clean-environment sanitizer fault cases pass. Retain CI diagnostic artifacts.
The resulting delivery-policy selector failure was corrected by selecting its
named NumPy artifact; its assertions remain. Keep initial pass, intermediate
failure and final complete passing quality logs. Final gate: 2,438 tests and
10/10 mutation controls, plus lint/type/native warnings/docs/notebooks/build/
Twine/artifact checks. Final wheel repeats 33 causal tests and full-strategy parity.

Open: hosted retest and independent financial/release review; prior dependency
audit reports 12 advisories across three unchanged runtime packages. Do not
suppress them or describe local adoption as a green release. Durable decisions,
limits and evidence are promoted to the SP-06 report and project plan.
