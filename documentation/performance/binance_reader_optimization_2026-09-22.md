# Binance reader memory optimization — 2026-09-22

This follow-up isolates the memory growth observed in the
[initial Binance experiment](binance_trade_speed_2026-09-21.md). It changes only the
benchmark reader's compressed-column read-ahead policy. Native factors, decimal
conversion, checksums, source-order validation, record layout and the original
ring remain the same. This work is separate from FIFO promotion.

## Diagnosis

The installed PyArrow 25.0.1 `ParquetFile` constructor defaults to
`pre_buffer=True`. The original benchmark left that setting implicit. A separate
full ETH diagnostic sampled Arrow live allocations and process RSS every
8,388,608 records while collecting a Python call profile.

With read-ahead enabled, Arrow live allocations grew from 7,547,840 bytes at the
first batch to 365,275,904 bytes at 92,274,688 records; peak Arrow allocation was
394,194,304 bytes (375.9 MiB). With read-ahead disabled, sampled live allocation
stayed around 6.2–6.5 MiB and peak Arrow allocation was 11,896,128 bytes (11.3 MiB).
Arrow live allocation returned to zero after each replay. These observations
identify retention during the reader's lifetime, not a permanent memory leak.

The baseline profile attributed 4.07 seconds to advancing/decompressing batches
and 1.91 seconds to Arrow casts. Remaining normalization includes record writes,
validation and allocation; `numpy.zeros` accounted for 0.23 seconds. This makes
conversion a further CPU target, but changing conversion arithmetic is outside
this isolated reader-policy change.

Diagnostic profile durations include profiling overhead and are not pooled with
the performance campaign. Raw profile summaries and memory observations are
retained in the companion evidence directory.

## Comparison protocol

The engineering screen compares explicit read-ahead on/off using the same runner
and native binary. It uses the complete September 2025 BTCUSDT (64,657,874 rows)
and ETHUSDT (99,519,717 rows) files, both direct and original-ring paths. Six pairs
per symbol/path alternate baseline/candidate order, with case order shuffled by
seed 20260922: 24 pairs, 48 fresh-process trials, 3,940,262,184 records in total.
No profiler or diagnostic RSS polling runs during those trials.

Before launching the campaign, the screen required at least 40% median paired
peak-RSS reduction and no more than 5% median paired replay-time regression in
each of the four cases, plus exact factor and source-control agreement. These are
local engineering screening criteria, not amendments to the FIFO contract.

Each worker pre-reads its source for SHA256 verification, then times the complete
read/decode/normalize/process/drain path. OS cache is uncontrolled. Fixed settings
are 65,536-row decode batches, 4,096-record processing batches, single-threaded
column decode and a 65,536-record ring. Workers retain the 600-second internal
deadline and 900-second outer watchdog. Peak RSS includes all process imports,
Arrow allocations and decoder buffers. All raw observations are retained.

## Results and disposition

**Retain explicit `pre_buffer=False` for this experimental reader.** All four
cases passed the declared engineering screen; all 48 workers exited successfully
and matched the original full-volume source controls and native factor results.
This is a memory improvement, not evidence of a general throughput speedup.

| Corpus / path | Median peak RSS, before → after (MiB) | Median paired RSS reduction | Median replay time, before → after (seconds) | Median paired time effect |
| --- | ---: | ---: | ---: | ---: |
| BTC direct | 505.8 → 227.3 | 55.05% | 5.192 → 5.209 | +2.51% |
| BTC original ring | 528.6 → 251.9 | 52.45% | 6.549 → 6.423 | −1.43% |
| ETH direct | 620.8 → 232.7 | 62.51% | 8.144 → 8.051 | −1.30% |
| ETH original ring | 648.9 → 265.2 | 59.01% | 10.275 → 10.421 | +1.80% |

Positive time effect means slower. Paired effects are medians of the six
within-pair ratios, not ratios of the two column medians. Candidate maximum RSS
was 268.9 MiB versus baseline maximum 664.9 MiB. The observed reduction is large;
the small mixed timing effects do not support a universal speedup claim. Six
pairs are an engineering screen, not a latency-tail or confidence-bound study.

The host is the reference M4 Mac running macOS 15.5 ARM64, Python 3.10.20,
NumPy 2.2.6 and PyArrow 25.0.1. Every trial records the unchanged native extension
SHA256 `9bb6074a0149a302edd4a1f8ab3063f3ae830b15418342738dcacfde450ffb39`.
There was no qualifying quiet-session or thermal attestation. No trial belongs
to the synthetic FIFO qualification campaign, and the initial eight trials are
not pooled into this comparison.

The [summary](binance_reader_optimization_2026-09-22/summary.json) retains all
per-pair effects and stage medians. The
[campaign manifest](binance_reader_optimization_2026-09-22/campaign.json) retains
the predeclared screen, order, commands, process durations, source-code hashes
and exit codes. Frozen baseline source, the small reader patch, profiling scripts
and raw observations accompany it. Copy the reproduction scripts and frozen
baseline into a fresh evidence directory before rerunning to preserve this record.

A separate full-stream check hashed every byte of all 164,177,591 normalized
records, using read-ahead with 65,536-row chunks versus no read-ahead with
65,521-row chunks. SHA256 matched exactly for each complete symbol; all final
factors also matched the original historical baseline. The
[parity record](binance_reader_optimization_2026-09-22/stream-parity.json) retains
both hashes, record counts and snapshots. This additional replay was outside
the timed campaign.

Validation: **32 focused tests passed**, covering both reader settings, independent
Python factor comparison on the small fixture, row-group/batch tails, malformed
ordering, source tampering, decoder failure, controlled handoff and the latency
document contract. Ruff passed for the changed runner and tests. The standalone
profile/reader scripts and full-file evidence are additional checks, not CI or
release qualification. No native implementation or production loader changed.

## Scope and remaining work

Disabling read-ahead is a local monthly-file optimization. It changes the order
and timing of storage requests; remote stores, genuinely cold HDD reads and other
row-group layouts require their own comparison. Bounded row batches plus this
setting do not prove a universal RSS ceiling.

The data remains trade-only: missing bid/ask and receive timestamps are not
invented, and unavailable quote/receive-latency outputs remain excluded. Full
normalized-stream comparison checks the effect of reader scheduling and chunk
boundaries; it does not create a new independent strategy oracle or validate FIFO
fills. Prior independent Python factor coverage is 65,536 real trades per symbol.

The next CPU target is decimal conversion and record preparation, with exact
byte-level semantics required for any candidate. Cold-storage characterization,
the unresolved instrumentation gate, four-session qualification campaign and
Joshua Myers's release review remain open. The
[runner guide](../operations/binance_trade_replay.md) documents the new default
and the `--pre-buffer` comparison/rollback option.
