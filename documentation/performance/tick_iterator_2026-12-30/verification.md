# SP-05 verification plan — 2026-12-30

Declared before implementation using the production project template's bounded
verification loop and Python/native engineering guidance. Requirement: project
plan SP-05 and the owner's actual-extension/direct/original-ring task. Starting
revision `950934e`, clean `production-io-admission`. Owner: implementing agent
under repository-owner task authority; independent review/release remain separate.

Change only the existing unordered-map update: reuse `find`'s iterator on a hit,
`emplace` on a miss. Preserve C++11, arbitrary uint32 IDs, zero/negative-price
semantics, arithmetic order, counters, sequence wrap behavior, original ring,
waits and public API. No dense-ID storage, queue replacement or other SP work.

## Blocking correctness and build checks

- Build the full actual `_factor_cache` extension before and after using the
  existing isolated variant builder, identical compiler/flags and copied core
  sources. Record source/header/native SHA-256 and complete build commands.
- All exposed snapshot fields match exactly before/after on identical inputs;
  independently check the hand-calculated/Python oracle. Include new/zero/sparse/
  maximum IDs, map growth, zero/negative prices, gaps/wrap, chunk boundaries and
  per-ID follow-up probes. Baseline behavioral tests should already pass.
- Run the actual candidate extension under ASan/UBSan; use halt-on-error,
  bounded quarantine and the existing supported local runtime configuration.
  TSan applies to the unchanged SPSC transport: run its standalone C++ stress
  probe separately; do not claim this instruments the Python wrapper/map.
- Rebuild the active extension from the retained candidate and run the full
  `make check`. Retain sanitizer/compiler logs and failures. Never time a
  sanitizer binary, suppress GC or raise performance resource limits.

## Workload and performance rubric

Synthetic finite 64-byte records, 1,048,576 events, ID cardinalities 1/8/4,096,
including zero/sparse/UINT32_MAX IDs and zero-price transitions. Freeze one
64 MiB input per cardinality and independent sequential expected snapshots.
This is a factor replay, not exchange-calibrated data or FIFO strategy qualification.

Each fresh worker performs one complete warm-file pipeline: load input, verify
its SHA-256, replay via the direct-array API or concurrent original-ring API,
close/drain, capture/verify the complete snapshot, and persist a compact result.
Report complete wall/CPU/RSS/throughput and the separately timed loaded-input
replay; input generation and Python-oracle preparation occur once before trials.
All output verification remains in the complete timer. Imported libraries precede
timing. Keep capacity 65,536, producer/consumer batch 4,096, spin 256, park 1 ms,
backoff zero; the producer waits for capacity and never drops a prefix.

Ring queue age is producer-batch publication-start to completion of that batch's
last record, sampled at all 256 producer-batch boundaries. Include its measurement
overhead in both variants and report median/p99/max; it is not per-tick latency
or a statistically qualified tail. Direct processing has no queue; age is N/A.

Ten alternating fresh-worker pairs for 8 IDs per API; five pairs for 1/4,096
controls per API: 80 workers total. Preserve every trial and all counters/input
identities. Primary objective: at 8 IDs at least one actual loaded-input API
improves >=5% and at least one complete pipeline improves >=2%. Investigate >5%
median complete/replay CPU/RSS regression, or >10% ring batch-age p99 regression;
retain adverse results and predeclare any follow-up. Do not substitute extracted-
loop gains for pipeline improvement; if benefit is inconclusive, report it.

## Resource limits and exit

Builds and sanitizers finish before performance measurement. Benchmark limits:
60 seconds and 512 MiB aggregate RSS per worker; 300-second campaign, sequential
workers. Oracle/generation preparation: 60 seconds per dataset, same RSS ceiling.
Sanitizer tests: 120 seconds/1 GiB with 16 MiB ASan quarantine (sanitizer overhead
only); TSan stress: 60 seconds/512 MiB. Stop and retain evidence on a ceiling.
At most two substantive implementation corrections. Stop on pass threshold or
unresolved benefit/correctness/platform finding; no repeat-until-pass campaign.
Results/dispositions will be recorded in `../tick_iterator_2026-12-30.md`, with
plan status reflecting actual implementation and acceptance rather than promotion.

## One-ID ring control investigation — declared before follow-up

The main 80-worker campaign passed exact snapshot parity and the primary 8-ID
benefit thresholds. One-ID ring complete wall time rose 3.13%, loaded replay
wall rose 5.48%, and complete CPU rose 9.46%, triggering investigation. Retain
all five original pairs. Their before CPU times span 59.34–68.03 ms and after
62.35–66.54 ms; spin/wait counters do not establish a cause.

Run exactly 20 alternating fresh-worker pairs of the unchanged one-ID ring
case, reusing the same frozen input, binaries, parameters and watchdog. No
source, wait, capacity, GC or ceiling changes; no replacement of the first
campaign. Record the complete/replay/CPU/RSS and batch-age result even if
adverse. Stop after this one confirmation; if regression remains unresolved,
report a conditional/rejected adoption instead of asserting unconditional gains.

## Exit — passed locally

Primary eight-ID loaded replay improved 22.99% direct / 12.34% original ring;
complete wall improved 3.55% / 5.41%, exceeding the declared 5% API and 2%
pipeline minima. Exact snapshots/input identities match across all 40 main pairs.
CPU/RSS and batch-age p99 controls pass after the declared one-ID investigation:
the 40-worker confirmation did not reproduce its initial regression (complete
CPU −4.72%, complete wall −3.23%); both campaigns and ranges remain retained.

Full gate: 2,418 tests, 10/10 financial mutants, all remaining quality/package
checks pass. Actual factor-extension ASan/UBSan: 47 pass; standalone SPSC TSan:
1.8 million records, no diagnostics. Packaged source matches and the built wheel
passes the 14 new API cases. No resource ceiling, wait, capacity or GC changes.
Detailed evidence/dispositions are in `../tick_iterator_2026-12-30.md`.

Stop after one implementation, one main campaign and the single predeclared
confirmation. Supported-platform CI, independent review and LAT-09's separate
statistical/production qualification retain their requirements. No universal
speedup, qualified queue tail, leak-check pass or production promotion is claimed.
