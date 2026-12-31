# QP-04 bounded verification and review

Authority: owner requests the first streaming tick-count/volume-bar slice.
Baseline b995b00. Implementing agent owns experimental data/core implementation.
The production-template guidance informs units/clocks, pure policy, ownership,
independent references, bounded work and retained unfavorable performance results.
This review does not supply independent market-data, statistical or production
approval. The verification contract declares acceptance and resource/stop limits.

## Blocking rubric

| Dimension | Pass requirement | Evidence |
| --- | --- | --- |
| Bar semantics | Hand/Fraction OHLC/quantity/VWAP, explicit zero/overshoot/no-split/tail behavior | Tiny references and owned example |
| Causality | No open-bar output; explicit close/terminal publication; future/prefix invariance | Interleaving/equal-time and future mutation tests |
| Bounded integrity | Symbol/queue/chunk/frame caps; no loss on declared order/capacity/arithmetic rejection | Stress, overflow, retry and atomic-tail tests |
| Independent parity | Offline partition/reduce never calls online accumulator | Reference comparisons across modes/tails/chunk sizes |
| Existing-cache integration | Source/config/exact availability axis keys; immutable deferred values; actual mapped reuse | Cache invalidation/reuse and NumPy mutation regression |
| Pipeline/resource evidence | Identical complete pipelines, scoped CPU/wall/RSS, controlled paired repeats | Synthetic + verified local BTC 200k-event records |
| Delivery | Supported Python/Linux, full regressions, type/lint/docs, actual wheel/sdist | Retained logs and source/artifact identities |

## Findings and disposition

1. The initial boundary test supplied the reserved NaT sentinel while expecting
   an earlier-publication error. Corrected the test to use a valid timestamp
   before publication; both invalid cases already fail at their respective
   boundaries. No clock validation was weakened.
2. Exact VWAP uses one division of integer numerator by quantity*price_scale,
   avoiding two rounding steps. An independent Fraction case covers the choice.
   The offline reference also validates arithmetic budgets for dropped tails and
   caps partition output before appending beyond the declared maximum.
3. The benchmark's installed Polars iterator advertises stop in its documentation
   but exposes no public stop/close method. Removed the assumed call, exhaust the
   bounded source, and use the worker process/outer timeout as the error isolation
   boundary. The corrected smoke and complete pipelines pass. No unstable reader
   API is added to core bar processing.
4. The first three exploratory timing pairs overlapped other verification jobs.
   They are retained and excluded from qualifying timing claims. Two new paired
   repeats ran after all test/build/container jobs finished. Total five pairs per
   workload/mode respect the declared ceiling. No confidence/general-speed claim
   is based on these small samples.
5. The existing local Python 3.12 factor extension lacked TickBatchLease, causing
   the mapped-cache test to skip. Saved prior binary hashes/backups outside Git,
   rebuilt unchanged current native source, and reran the complete focused test.
   Actual mapped reuse passes on Python 3.12; no C++ source change is introduced.
6. A final caller-buffer mutation test proved that a Polars clone in the deferred
   VWAP factor computation could retain writable NumPy storage under a fixed
   cache key. Capture detached values at node creation; the test fails before
   the correction and passes afterward. Repeated final regression, supported-
   runtime, Linux and built-wheel gates cover this correction. It is outside the
   timed Parquet/bar/downstream-feature path; its three timed source files are
   unchanged, so qualifying aggregation measurements are retained without
   exceeding the repetition budget.

## Architecture and limits

event_bars.py owns immutable fixed-point inputs/config/output, bounded online
state, checked acceptance and publication. event_bar_reference.py groups and
reduces bounded offline records independently. event_bar_factors.py projects
validated VWAP into the existing immutable factor identity/executor/store, keeping
exact axes external to float storage. No duplicate cache/storage framework,
native algorithm, source downloader, statistical inference or silent repair is
introduced. The example composes these boundaries; the benchmark records the
supported full pipeline rather than timing only an inner accumulator.

The builder is single-owner, not a sandbox or transaction against allocator/OS
failure. Drained output and source decoders remain caller-owned. Actual source
publication, unit/session conventions, venue truth and downstream predictive value
are not established by aggregation parity. Trade-only real-sample publication
uses an explicitly declared analytic convention, not observed receive latency.

Exit: all requested engineering thresholds pass. Keep the experimental boundary,
retain the measured memory benefit and CPU cost, preserve deferred stabilization,
and stop. Actual data-owner and production/replay approvals remain separate.
