# Binance HDD trade-factor speed evidence — 2026-09-21

**Completed real-data characterization; LAT-09 remains experimental.** Two complete
September 2025 Binance monthly archives contain 164,177,591 individual trades.
Eight fresh-process trials replayed 656,710,364 records through the current native
factor pipeline. Full-volume factor snapshots match exactly across both direct
and original-ring paths, with zero lost, dropped or sequence-error records.

| Corpus | Records per trial | Direct replay, seconds | Original ring, seconds | Direct, million trades/s | Ring, million trades/s |
| --- | ---: | ---: | ---: | ---: | ---: |
| BTCUSDT, September 2025 | 64,657,874 | 4.930–5.172 | 6.761–6.831 | 12.50–13.11 | 9.47–9.56 |
| ETHUSDT, September 2025 | 99,519,717 | 7.895–8.011 | 9.905–9.997 | 12.42–12.61 | 9.96–10.05 |

These are the observed ranges of **two trials per symbol/path**, not percentile or
confidence estimates. Each worker verifies the full file SHA256 before starting
its replay timer, warming the OS cache. Consequently these measurements include
projected read/decode but **do not establish cold-HDD bandwidth**. They are trade
factor throughput measurements, not FIFO strategy execution or live-feed latency.

## Corpus and measurement identity

Source root:
`/Volumes/HBK_ARCHIVE/singapore_swindler/binance_spot_ticks/top50_2025-09_2026-08`.
The sibling `singapore_swindler` converter supplies checked Parquet and receipts.
Its progress record reports 588 completed archives, 6,450,734,947 rows and
52,155,633,399 compressed bytes; four archives failed and eight source archives
were missing. Its recorded launcher PID was no longer running when checked.
The current-universe selection has survivorship bias and is not a historical
universe reconstruction.

Selected files contain decimal128 price and quantity, individual trade IDs,
UTC microsecond exchange timestamps, maker side and best-match flags. Both
selected archives have zero missing trade IDs, matching their receipts.

| File | Compressed bytes | Verified SHA256 |
| --- | ---: | --- |
| `parquet/symbol=BTCUSDT/month=2025-09/trades.parquet` | 493,779,827 | `17bcd58a46ee3936ba65249221563e8e7b37ab12c32ca97415dd781658835058` |
| `parquet/symbol=ETHUSDT/month=2025-09/trades.parquet` | 735,355,465 | `9440ec1f41b400026480250f25230d66b781e7b3a6ff53df72519c517aeca374` |

Host/runtime: the reference Apple M4 Mac, macOS 15.5 ARM64, Python 3.10.20,
NumPy 2.2.6, optional PyArrow 25.0.1. The measured native extension SHA256 is
`9bb6074a0149a302edd4a1f8ab3063f3ae830b15418342738dcacfde450ffb39`, matching
the retained LAT-09 runtime. No native source or binary was changed. The working
tree contains the previously preserved LAT changes; this new adapter/evidence
has not undergone release CI. Runner hash, commands, full process durations,
trial order and exit codes are retained in [campaign.json](binance_trade_speed_2026-09-21/campaign.json).

Every replay uses one symbol, 65,536-row decode batches, 4,096-record native
submissions and a 65,536-record ring. Decode uses six projected columns with
`use_threads=False` and Parquet page-checksum verification. The first pair runs
direct/ring, the second ring/direct, with BTC then ETH in each repetition. The
controller enforces a 900-second subprocess timeout and each worker enforces a
600-second processing deadline. All eight workers exited successfully; all ring
consumers joined. No five-minute quiet-session or contemporaneous thermal
attestation was collected for this exploratory campaign.

## What the timings show

Direct replay spends approximately 94% of its wall time in read/decode and
normalization/validation. Native submission-loop time is only 0.302–0.326 seconds
for BTC and 0.491–0.498 seconds for ETH, including Python slicing, deadline checks
and native calls. This makes the real-data reader/conversion path the strongest
next profiling target for this workload.

The original concurrent ring takes longer than direct processing for this
single-symbol, decode-fed workload. Consumer work overlaps producer stages, so
its submission timer cannot be interpreted as native consumer duration. All
trials recorded zero admission-wait polls; queue saturation is not demonstrated.
This does not reopen the rejected LAT-06 ring replacement or establish event-age
tails under production arrival patterns.

Peak process RSS was **505.8–506.6 MiB** for BTC direct, **541.0 MiB** for BTC
ring, **620.4–621.0 MiB** for ETH direct and **643.8–643.9 MiB** for ETH ring.
This includes imports and Arrow/decoder allocations. Bounded row batches did not
keep every process under 512 MiB; this adapter therefore cannot be claimed to
satisfy that ceiling if it is adopted for this workload. Profile decoder memory
as well as CPU before choosing an optimization. These are not trials of the
synthetic FIFO contract and cannot substitute for its memory or timing gates.

## Correctness and limitations

Every trial verifies file hash/size, footer identity, decoded row count, first and
last IDs/timestamps, source gaps, ordering and final factor/ring accounting.
Complete native factor snapshots match exactly across all four trials for each
symbol. An independent sequential Python oracle matched native results exactly
on the first **65,536 real trades per symbol**; [sample-parity.json](binance_trade_speed_2026-09-21/sample-parity.json)
records that narrower independent coverage. Full-volume direct/ring agreement
is not full-volume independent oracle validation.

The ABI receives float64 prices/quantities converted from source decimals and
contiguous replay ordinals; source IDs are separately checked. There are no
quotes or receive timestamps in these files. Zero bid/ask and receive=event are
explicit placeholders required by the existing ABI, and resulting spread,
midpoint and receive-latency fields are omitted from reported factors. No fills,
queue position, strategy P&L or exchange calibration are inferred.

Validation: **31 focused tests passed**, covering this reader, controlled handoff
and the latency document contract; Ruff passed for the new runner and tests.
Reader tests cover source gaps, equal timestamps, row-group/batch tails, native
versus independent Python parity, cross-batch ordering errors, tampered files
and decoder failure during concurrent processing. PyArrow remains an optional
benchmark dependency; these reader tests skip when it is unavailable.

The new evidence replaces the assumption that no useful real tick corpus is
available. It establishes real-trade factor throughput. Quote-dependent FIFO
production validation, cold-storage measurement, the unresolved probe-overhead
gate, the 200-trial qualification campaign and Joshua Myers's independent release
review remain open. Reproduction and field semantics are in the
[runner guide](../operations/binance_trade_replay.md); compact raw evidence is in
the [companion directory](binance_trade_speed_2026-09-21/).
