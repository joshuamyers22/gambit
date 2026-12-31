# Binance trade throughput measurement

`benchmarks/binance_trade_replay.py` streams a completed individual-trade Parquet
archive through Gambit's existing native factor processor, either directly or
through the original single-producer/single-consumer ring. This is an exploratory
trade-factor benchmark, separate from the FIFO strategy qualification contract.
It does not change production loaders or native code.

Install the optional benchmark dependency into the supported Gambit environment:

```sh
uv pip install --python .venv/bin/python 'pyarrow==25.0.1'
```

The corpus supplied on 2026-09-21 lives at
`/Volumes/HBK_ARCHIVE/singapore_swindler/binance_spot_ticks/top50_2025-09_2026-08`.
Each file has a converter receipt under `receipts/` and a partition under
`parquet/symbol=SYMBOL/month=YYYY-MM/trades.parquet`. Use completed receipts only.
The downloader reported 588 completed archives, four failures and eight missing
source archives; do not describe the entire collection as complete.

Run each trial in a fresh subprocess with a 900-second outer timeout. For example,
the Python call below includes interpreter/import/checksum time in its outer
deadline; those costs are excluded from the worker's reported replay time.

```python
import os
import subprocess
from pathlib import Path

repo = Path.cwd()
root = Path('/Volumes/HBK_ARCHIVE/singapore_swindler/binance_spot_ticks/top50_2025-09_2026-08')
subprocess.run([
    str(repo / '.venv/bin/python'), 'benchmarks/binance_trade_replay.py',
    '--root', str(root), '--receipt', str(root / 'receipts/BTCUSDT-2025-09.json'),
    '--path', 'in_place', '--output', '/tmp/binance-btc-ring.json',
], env=dict(os.environ, PYTHONPATH=str(repo / 'src')), timeout=900, check=True)
```

Use `--path direct` for the serial comparison. Neither path paces historical
arrivals: both replay as fast as possible. An internal 600-second deadline bounds
admission and consumer waits; failure closes the ring and allows 250 milliseconds
for cleanup. The outer process timeout also covers blocked filesystem reads.

The reader explicitly sets `pre_buffer=False`. PyArrow 25's default read-ahead
retained compressed column buffers across the monthly replay despite bounded row
batches. Add `--pre-buffer --preparation baseline --decode-threads 1` to reproduce the initial
configuration for a comparison or rollback. Disabling read-ahead changes I/O scheduling, not decoded values,
validation, decimal conversion or the native factor/ring implementation. Decoder
memory still depends on the source row-group layout; this is not a universal RSS
limit. See the [reader optimization evidence](../performance/binance_reader_optimization_2026-09-22.md).

`--preparation optimized` is the default. It converts distinct repeated prices
once with the same Arrow float64 cast, gathers them back into the original order,
and reuses producer-owned record/ordinal/flag buffers. Quantities use the original
direct Arrow cast. `baseline`, `dictionary` and `reuse` are comparison modes for
neither change, price conversion alone and workspace reuse alone, respectively.
Use `--preparation baseline --decode-threads 1` without `--pre-buffer` to restore the reader state
after the preceding memory optimization.

Price deduplication applies only to decimal128(38,18) batches of at least 4,096
rows whose first 1,024 values contain at most 512 distinct prices. Other cases use
the original cast. That sample is a performance heuristic; an unusually diverse
remainder can still make deduplication slower. No price rounding, rescaling,
downcasting or approximation is introduced. See the
[conversion and preparation evidence](../performance/binance_conversion_optimization_2026-09-22.md).

Workspace records alias scratch storage and are valid only until the next
normalization call. The direct processor consumes them synchronously; the
original ring copies accepted records before `push_batch` returns. No consumer
retains this scratch buffer. Every active field is rewritten, including quote
placeholders and flags, and workspace initialization is included in replay time.
Do not retain returned views when using `normalize(..., workspace=...)` directly;
the default standalone `normalize()` still returns an independent allocation.

The CLI now defaults to `--decode-threads 4`: it sizes Arrow's process-wide CPU
pool once in the isolated benchmark worker and enables parallel column decoding.
`--decode-threads 1` disables column threading and restores the preceding reader;
2 and 6 are retained comparison settings. The function `run(decode_parallel=...)`
does **not** resize an embedding application's Arrow pool. A direct function
caller owns that global configuration; results record `decode_parallel` and
`arrow_cpu_threads`. Use fresh subprocesses with an explicit CLI setting for
comparable performance evidence. Parallel decoding increases memory and can use
more CPU; see the [decode experiment](../performance/binance_decode_optimization_2026-09-22.md).

For macOS storage validation, `--cache-mode cold --disk-entry-id ID` verifies the
source checksum, invalidates only its file-data pages through a read-only mapping,
requires zero resident pages, then runs the normal reader. `--cache-mode warm`
requires full residency instead. Both modes record counters from the physical
`IOBlockStorageDriver` identified by `ID`, check background activity and reject
cache claims that disagree with device reads. The ID must be mapped from the
volume's physical store using `diskutil info -plist` and the IOService tree from
`ioreg -a -l -p IOService`; do not reuse an old ID after reboot/reconnection.
The selected HDD's mapping is retained in the
[cold-storage report](../performance/binance_cold_hdd_2026-09-22.md).

These options do not purge drive/controller caches or filesystem metadata, and
do not measure power-on/spin-up behavior. Device traffic divided by replay wall
time is not raw sequential bandwidth. The default `--cache-mode prewarm` keeps
the previous behavior without cache-state/device validation. On non-macOS hosts,
verified modes fail explicitly; the portable default remains available.

`--hash-records` records the complete normalized byte-stream SHA256. It adds timed
CPU work and belongs in separate parity runs, not performance comparisons.

## Normalization and correctness

- Read six projected columns in 65,536-row Arrow batches, bounded parallel column decode
  with page-checksum verification. Convert decimals to the factor ABI's float64
  price/quantity, UTC microseconds to nanoseconds, and flags to maker bit 0 and
  best-match bit 1. Quote notional is not consumed by the native factors.
- Preserve archive order; validate positive finite prices/quantities, nulls,
  increasing source trade IDs, nondecreasing times and safe timestamp conversion.
  Replay sequence is a contiguous ordinal. Audit source gaps separately against
  the receipt so ordinals do not conceal missing source IDs.
- One symbol is processed per trial with instrument ID 1. This does not measure
  multi-symbol interleaving or merge costs.
- The trade archive has no bid/ask quotes or receive timestamps. The ABI uses zero
  bid/ask and receive=event placeholders; spread, midpoint and receive-latency
  outputs are explicitly unavailable and omitted. No quote stream, fills or
  transport latency can be inferred from this adapter.
- Validate the full file SHA256 and byte size before timing; check footer source
  identity, decoded row count, first/last ID/time, source gaps, final native count
  and sequence errors. The ring also requires matching pushed/popped counts with
  zero dropped or retained records. File size/mtime must remain unchanged.
- Compare complete factor snapshots across direct and ring trials. Independent
  Python oracle checks are a separate operation and must state their row coverage.

## Timing interpretation

Replay wall time includes footer opening, projected read/decode, validation and
conversion, submissions, backpressure and final drain. Serial stage timers split
those boundaries. In direct mode, submission time includes the Python batch loop,
deadline checks and native calls; it is not a pure C++ kernel measurement. In ring
mode, native consumer work overlaps producer stages, so submission time is not
consumer execution time. Processing batches are 4,096 rows; ring capacity is
65,536 records (4 MiB payload).

Every trial pre-reads the file for integrity verification. In default `prewarm`
mode OS cache is uncontrolled. Verified `cold` mode invalidates those pages after
checksum verification; verified `warm` mode checks full residency. Neither is a
raw device-bandwidth test. Report total
process peak RSS, which includes imports, Arrow allocations and decoder buffers;
bounded row batches alone do not imply a specific RSS ceiling. Retain raw failures
and every successful result. The initial two repetitions and subsequent paired
engineering screen characterize these files; they do not establish tail latency
or production qualification. See the [initial evidence](../performance/binance_trade_speed_2026-09-21.md).
