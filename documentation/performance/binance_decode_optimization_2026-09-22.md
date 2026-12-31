# Binance Parquet read/decode optimization — 2026-09-22

This experiment retains the [conversion and preparation improvements](binance_conversion_optimization_2026-09-22.md)
and disables compressed-column read-ahead. It compares serial Parquet column
decoding with a four-thread Arrow CPU pool in isolated benchmark workers. Source
files, projected columns, batch sizes, checksum verification, normalization,
native factors and the original ring remain the same.

## Diagnosis and candidate selection

After conversion optimization, read/decode consumed approximately 59–61% of
median direct replay time. A fresh-process, full-ETH configuration screen gave:

| Decode threads | Replay seconds | Read/decode seconds | Process CPU seconds | Peak RSS MiB |
| ---: | ---: | ---: | ---: | ---: |
| 1, serial | 6.813 | 4.148 | 6.809 | 203.8 |
| 2 | 4.796 | 2.220 | 6.844 | 267.3 |
| 4 | 4.331 | 1.705 | 7.036 | 280.8 |
| 6 | 4.284 | 1.718 | 7.340 | 267.7 |

Four threads captured most of the observed reduction; six added little benefit
and used more CPU in this screen. Separate four-thread ring screens completed
BTC in 4.323 seconds at 267.6 MiB and ETH in 6.329 seconds at 288.7 MiB. These
single configuration-selection runs are retained but are not pooled with the
paired campaign.

The retained implementation uses Arrow's existing parallel column decoder. It
does not add custom scheduling, reorder batches, change Parquet files or disable
page checksum verification. The CLI sets Arrow's pool limit once, in its own
fresh worker process. The callable `run()` only controls `use_threads`; it leaves
an embedding application's global pool configuration intact and reports it.

## Comparison protocol

The campaign uses six balanced serial/four-thread pairs per symbol and processing
path: BTC/ETH and direct/original-ring, for 24 pairs and 48 fresh subprocesses.
It replays 3,940,262,184 records from the same 164,177,591 distinct September 2025
trades. Both modes keep optimized price conversion, reusable record buffers,
`pre_buffer=False`, 65,536-row decode batches, 4,096-record native submissions
and the 65,536-record original ring. Case order is shuffled with seed 20260922;
within-pair order alternates. Raw observations and failures are retained.

Before the paired campaign, the engineering screen required, in every case:

- At least 15% median paired replay-time reduction.
- At least 30% median paired read/decode-time reduction.
- No candidate worker above 384 MiB peak process RSS.
- No more than 20% median paired increase in process CPU seconds.
- Exact complete factor snapshots, source identity and source controls.

The memory ceiling permits the observed thread/decoder-buffer tradeoff while
leaving headroom below 512 MiB on this corpus. These are local engineering
screening criteria, not a claim that FIFO qualification has passed or a universal
reader memory bound. Row-group layout and embedding applications can change RSS.

Each worker checks the entire source SHA256 before timing. OS cache remains
uncontrolled: these measurements include read/decode calls but do not establish
cold-HDD bandwidth. Pool sizing occurs before the replay timer; lazy worker startup
at first decode is included. Decoder work is included in process CPU and peak
RSS. The existing 600-second internal deadline and 900-second subprocess watchdog
remain in place. There is no qualifying quiet-session or thermal attestation.

## Results and validation

**Retain four-thread column decoding as the experimental CLI default.** All four
cases passed the predeclared screen. All 48 workers completed successfully with
exact source/factor agreement and the expected decoder settings. The speed gain
comes with additional decoder/thread-buffer memory; it is not a memory reduction.

| Corpus / path | Median replay seconds, serial → parallel | Median paired replay reduction | Median paired decode reduction | Median peak RSS MiB, serial → parallel | Median paired CPU change |
| --- | ---: | ---: | ---: | ---: | ---: |
| BTC direct | 4.754 → 3.005 | 36.87% | 59.11% | 203.1 → 248.9 | −0.04% |
| BTC original ring | 6.084 → 4.315 | 28.40% | 57.74% | 222.7 → 268.2 | +0.88% |
| ETH direct | 7.060 → 4.514 | 36.41% | 58.10% | 204.1 → 268.1 | +4.57% |
| ETH original ring | 9.040 → 6.357 | 28.78% | 58.04% | 225.1 → 288.0 | +0.76% |

Paired changes are medians of within-pair ratios, not ratios of the two displayed
medians. Median paired RSS increased 21.25–30.88%. Candidate maximum RSS was
**306.1 MiB**, below the declared 384 MiB limit, versus baseline maximum 234.5 MiB.
Total CPU seconds were broadly similar at the medians; parallel execution does
not imply proportionally more total CPU work.

All observations remain in the [raw evidence](binance_decode_optimization_2026-09-22/).
For example, ETH ring baseline pair 2 took 12.831 seconds, ETH direct baseline
pair 3 took 10.559 seconds, and its candidate took 6.365 seconds with 10.350 CPU
seconds. The latter exceeds the 20% CPU-increase threshold individually; the
declared gate applies to the six-pair median, which passed. Causes of these slow
observations were not established. No samples were removed. Six pairs per case
are an engineering screen, not tail-latency or deployment confidence evidence.
See the [summary](binance_decode_optimization_2026-09-22/summary.json) and
[campaign manifest](binance_decode_optimization_2026-09-22/campaign.json).

The reference M4 Mac used macOS 15.5 ARM64, Python 3.10.20, NumPy 2.2.6 and
PyArrow 25.0.1. The native extension remains
`9bb6074a0149a302edd4a1f8ab3063f3ae830b15418342738dcacfde450ffb39`.
The manifest records runner/frozen-baseline hashes; every timed result records
the Arrow CPU pool size (1 or 4), column-threading flag and retained preparation
configuration. No native rebuild or release CI is claimed for this benchmark
Python change.

The separate [full-stream audit](binance_decode_optimization_2026-09-22/stream-parity.json)
compared every normalized byte of all **164,177,591 distinct trades** using the
frozen serial reader at 65,536-row chunks versus parallel decode at 65,521-row
chunks. Both symbol SHA256 hashes match the preceding experiments exactly;
complete native factors and source controls also match. This audit ran outside
the timed campaign, with a four-thread global pool for both cases and column
threading disabled for the serial case.

**52 focused tests passed**, covering serial/parallel reads, both read-ahead
settings, all four preparation modes, independent Python fixture parity,
unchanged caller-owned Arrow pool configuration, malformed input, buffer reuse,
controlled handoff and the latency document contract. Ruff passed for the runner
and tests; document links and retained artifact identities were checked. The
whole-file byte audit establishes decoder equivalence, not a new strategy oracle.

## Reproduction and scope

Use `--decode-threads 4` (the CLI default) for the candidate and
`--decode-threads 1` to restore the previous serial decoder. The latter keeps all
prior preparation and memory improvements. Direct function callers control their
own Arrow CPU pool; `run(decode_parallel=False)` selects serial decoding without
changing that pool. Native code and production loaders are unchanged.

The [runner guide](../operations/binance_trade_replay.md) explains configuration,
timing and rollback. Reproduce campaigns in a fresh evidence directory using the
recorded runner revision: earlier experiment scripts otherwise inherit newer
defaults. Frozen baseline/candidate source, the change patch, configuration
screens, campaign commands, raw records and hashes accompany this report.

The workload is still single-symbol historical trade-factor replay. It does not
provide live-arrival latency, bid/ask or receive timestamps, quote-dependent FIFO
validation, cold-storage qualification or independent release approval. Those
LAT-09 gates remain open. A cold-storage comparison is needed before extending
this setting to storage-bound deployment workloads.
