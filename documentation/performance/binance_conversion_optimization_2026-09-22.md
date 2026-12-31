# Binance decimal conversion and record preparation — 2026-09-22

This experiment follows the [reader memory improvement](binance_reader_optimization_2026-09-22.md).
It retains `pre_buffer=False` and targets conversion/record preparation in the
experimental Binance factor benchmark. It does not modify native arithmetic,
the original ring, source checksums or the production loader.

## Diagnosis and changes

The prior complete ETH profile attributed 1.91 seconds to Arrow casts and
0.23 seconds to `numpy.zeros`, within about 3.2 seconds of normalization. The
conversion micro-screen sampled batches from the first, middle and last row
groups of both BTC and ETH, comparing plain casts, dictionary encoding plus
casting and gathering, and run-length encoding plus casting and expansion.
All sampled outputs were byte-identical to the original Arrow cast.

Price dictionary conversion took 0.263–0.544 milliseconds per sampled batch,
versus 0.662–0.968 milliseconds for plain casting (one ETH tail batch contains
42,970 rather than 65,536 rows). Quantity dictionary conversion was slower than
the plain cast in every sample. Run-length conversion was less consistently
beneficial across symbols. The retained approach converts distinct repeated
prices once with **the same Arrow float64 cast**, then gathers in source order;
quantity conversion retains its original cast.

A first-1,024-value cardinality sample enables price dictionary conversion only
when at most 512 prices are distinct. Batches smaller than 4,096 records and
types other than decimal128(38,18) use the original cast. This avoids obvious
high-cardinality cases cheaply; it does not guarantee improved performance for
every distribution. No decimal scale reduction or substitute floating-point
arithmetic is introduced.

The producer also reuses a bounded record array, ordinal array and flag scratch.
Sequence addition, timestamp scaling and flag composition write into those
buffers directly. Every active record field is overwritten, including bid/ask
placeholders and all flag bits. The record view remains producer-owned: native
direct processing completes before reuse, and the ring copies records into its
own storage before producer reuse. No asynchronous consumer references scratch.

## Attribution and comparison protocol

An initial full ETH direct ablation measured:

| Mode | Replay seconds | Preparation seconds | Peak RSS MiB |
| --- | ---: | ---: | ---: |
| Baseline | 7.870 | 3.215 | 235.5 |
| Price dictionary only | 7.033 | 2.353 | 232.1 |
| Record workspace only | 7.640 | 3.030 | 203.0 |
| Both | 6.723 | 2.177 | 204.1 |

These single trials selected the combined candidate; they are not pooled with the
subsequent campaign. The campaign runs six balanced baseline/candidate pairs for
each combination of BTC/ETH and direct/original-ring processing: 24 pairs, 48
fresh subprocesses, 3,940,262,184 records. Case order is shuffled with seed
20260922 and within-pair order alternates. Both settings use the same new runner;
`--preparation baseline` disables both changes. Frozen pre-change source is
retained separately for full byte-stream comparison.

Before the paired campaign, the engineering screen required at least **5% median
paired replay-time reduction**, **15% median preparation-time reduction**, no
more than **10% median peak-RSS regression**, and exact source/factor agreement
in every case. These are experimental reader screening criteria, not changes to
the FIFO performance contract. Workspace initialization is timed.

Files, native binary and boundaries match the preceding experiment: complete
September 2025 BTCUSDT/ETHUSDT files, 65,536-row decode batches, 4,096-record native
submissions, original 65,536-record ring, single-threaded column decode and
SHA256 verification before timing. OS cache remains uncontrolled. These are
checksum-prewarmed replay measurements, not cold-HDD bandwidth. There is no
qualifying quiet-session or thermal attestation.

## Results and validation

**Retain the combined optimization as the experimental reader default.** All four
cases passed every predeclared screen. All 48 workers exited successfully and
matched the historical source controls and complete factor snapshots.

| Corpus / path | Median replay seconds, before → after | Median paired replay reduction | Median paired preparation reduction | Median peak RSS MiB, before → after | Median paired RSS reduction |
| --- | ---: | ---: | ---: | ---: | ---: |
| BTC direct | 5.104 → 4.776 | 6.77% | 17.67% | 224.8 → 203.3 | 9.60% |
| BTC original ring | 6.580 → 6.012 | 8.96% | 21.00% | 252.5 → 223.1 | 11.26% |
| ETH direct | 8.156 → 7.036 | 13.75% | 30.75% | 233.4 → 204.5 | 12.14% |
| ETH original ring | 10.155 → 8.907 | 12.06% | 29.92% | 256.9 → 225.1 | 12.07% |

Paired reductions are medians of within-pair ratios, not ratios of the column
medians. Candidate maximum RSS was 233.8 MiB. Every raw result, including slower
late trials, is retained in the [companion evidence directory](binance_conversion_optimization_2026-09-22/).
Six pairs per case establish this engineering screen, not production tail bounds
or general performance guarantees. See the
[summary](binance_conversion_optimization_2026-09-22/summary.json) and
[campaign manifest](binance_conversion_optimization_2026-09-22/campaign.json).

The reference M4 Mac ran macOS 15.5 ARM64, Python 3.10.20, NumPy 2.2.6 and PyArrow
25.0.1. The unchanged native extension SHA256 is
`9bb6074a0149a302edd4a1f8ab3063f3ae830b15418342738dcacfde450ffb39`.
Runner and frozen baseline hashes are recorded in the manifest. No native build
or supported-platform release campaign was needed or claimed for this benchmark
Python change.

The separate [full-stream check](binance_conversion_optimization_2026-09-22/stream-parity.json)
compared all **164,177,591 normalized records byte-for-byte by streaming SHA256**.
It used the frozen pre-change normalizer with 65,536-row chunks versus the new
normalizer with 65,521-row chunks. Both complete hashes match each other and the
prior reader experiment, as do every final factor snapshot and source control.
This audit ran outside the timed campaign.

**44 focused tests passed**, including decimal128 limits and binary64 rounding
boundaries, repeated and high-cardinality prices, sliced Arrow batches, short
tails after poisoned workspace storage, malformed/null values, timestamp
overflow, both reader settings, all four preparation modes, independent Python
fixture parity, handoff checks and the latency document contract. Ruff passed for
the changed runner/tests; document links and retained artifact identities were
verified. Existing independent real-data Python oracle coverage remains 65,536
trades per symbol; the full byte audit is a conversion equivalence check, not a
new independent strategy oracle.

Read/decode now accounts for approximately 59–61% of median direct replay time.
It is the next profiling target; any parallel decoding or layout change needs its
own measurement and the same byte-level correctness gate.

## Reproduction and scope

The [runner guide](../operations/binance_trade_replay.md) describes the four
preparation modes. `--preparation optimized` selects both changes;
`--preparation baseline` rolls them back while keeping the earlier reader memory
fix. `--pre-buffer --preparation baseline` restores the original initial reader.
Standalone `normalize()` keeps its existing independently allocated return;
workspace callers must copy any view they need to retain across calls.

Reproduction scripts, frozen baseline, candidate source, patch, raw observations
and hashes are retained with this report. Use a fresh evidence directory and the
recorded runner revision when reproducing a historical campaign.

The workload remains single-symbol, trade-only factor processing. This evidence
does not supply quotes, transport timestamps, a strategy oracle, cold-storage
performance, live arrival tails or FIFO promotion. The original ring remains in
place, and the LAT-09 gates and independent release review remain open.
