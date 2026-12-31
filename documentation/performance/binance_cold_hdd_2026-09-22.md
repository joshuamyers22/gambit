# Binance cold-HDD validation — 2026-09-22

This experiment compares verified OS-file-cache cold and warm reads of the
complete September 2025 BTCUSDT and ETHUSDT Parquet archives. It retains the
[four-thread decoder candidate](binance_decode_optimization_2026-09-22.md), price
conversion, reusable buffers and original ring, and tests serial decoding as the
comparison. It validates the selected storage path, not FIFO production semantics.

## Device and definition of cold

`HBK_ARCHIVE` is an APFS volume (`disk8s1`) backed by `disk6s2` on physical device
`disk6`: an external USB Avolusion PRO-G1 drive of approximately 10 TB, identified
by the user as the HDD. The USB bridge does not expose rotational/SSD metadata.
The IORegistry ancestry maps that physical device to `IOBlockStorageDriver`
entry `4294969792`; the recorded mapping must be resolved again after reboot or
reconnection. The companion device identity records the mapping, not an assumed
relationship between APFS virtual and physical device numbers.

**Cold means zero resident source-file data pages immediately before replay.**
Filesystem metadata and hardware/controller caches are not purged. Device
counters establish requests to the physical block device, not that every byte
was fetched from a platter. This is not a cold boot, power-on or spin-up test.

The source SHA256 is verified first, then a read-only shared mapping is passed to
`msync(MS_SYNC | MS_INVALIDATE)`. `mincore` must report zero resident pages before
the trial can proceed. The mapping is unmapped before ordinary Parquet reads.
This uses Apple's documented [cache invalidation](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/msync.2.html)
and [page-residency observation](https://developer.apple.com/library/archive/documentation/System/Conceptual/ManPages_iPhoneOS/man2/mincore.2.html),
with constants checked against the installed macOS SDK. No modified I/O backend,
file-content write or system-wide purge is involved. An initial `sudo -n purge`
capability check required an unavailable administrator password; it was not used.

The control demonstrated BTC residency changing from all **30,138** source pages
to **zero**, then back to full residency after a complete read. A local fixture
also verified unchanged content, size and modification time. Warm trials verify
that every source page is resident following the checksum pre-read.

## Protocol and acceptance

The campaign has four balanced pairs for each symbol/path/cache state: BTC/ETH,
direct/original-ring, cold/warm, serial/four-thread decoder. This is **64 fresh
workers**, **5,253,682,912 replayed records**, from **164,177,591 distinct trades**.
Mode and cache-state order alternate, and case order is shuffled with seed
20260922. No prior warm campaign or pilot is pooled with these trials.

Every trial must pass all of the following:

- The source SHA256/size, footer identity, decoded row count, first/last ID/time,
  source gaps, ordering, full factor snapshot and ring accounting match.
- Cold: zero resident source pages; device read bytes at least 95% of projected
  compressed-column bytes.
- Warm: all source pages resident; device reads at most the larger of 1 MiB or
  1% of projected compressed-column bytes.
- A 0.5-second pretrial device window has at most 1 MiB each of reads/writes;
  the replay window has at most 1 MiB writes and no read/write errors or retries.
- Device counter identity remains present and counters do not reset.

Four-thread retention on this cold corpus additionally requires at least 5%
median paired replay-time reduction in every symbol/path and peak RSS no greater
than 384 MiB. These are local engineering criteria, not a new FIFO acceptance
contract. Four pairs characterize observations; they are not tail-confidence
or deployment qualification evidence.

The replay timer includes footer opening, projected read/decode, page CRC checks,
normalization, producer/consumer processing and drain. It excludes the preceding
integrity SHA256, cache conditioning, quiet window and boundary device probes.
Source-verification time and complete worker duration are retained separately.
Device counters bracket a slightly wider interval than the replay timer and are
device-wide; background reads that begin during replay cannot be independently
attributed. Counter values and quiet-window observations are retained for review.

**Device bytes divided by replay time is observed device traffic per end-to-end
second, not raw sequential HDD bandwidth.** Serial and parallel decoding can
issue different amounts of device traffic for the same projected data. No claim
is made that their I/O request patterns or physical read volume are identical.

## Results and decision

**Pass for the selected-files engineering screen: retain four-thread decoding
and the original ring.** All 64 timing workers completed and passed source,
factor, queue and storage checks. Each cold symbol/path exceeded the declared
5% median paired improvement; all candidate memory observations were below
384 MiB. The reference host was the Apple M4 Mac with 24 GiB RAM, macOS 15.5,
Python 3.10.20, NumPy 2.2.6 and PyArrow 25.0.1. Decode batches were 65,536 records,
native batches 4,096, and ring capacity 65,536; compressed pre-buffering stayed
off and preparation stayed `optimized`.

| Symbol / path | Cache | Serial median replay (s) | Four-thread median replay (s) | Median paired reduction | Four-thread maximum RSS (MiB) |
| --- | --- | ---: | ---: | ---: | ---: |
| BTC / direct | Cold | 7.181 | 5.427 | 23.85% | 260.8 |
| BTC / original ring | Cold | 8.325 | 7.047 | 15.36% | 287.7 |
| ETH / direct | Cold | 10.470 | 8.403 | 19.32% | 259.1 |
| ETH / original ring | Cold | 12.241 | 11.032 | 9.88% | 296.3 |
| BTC / direct | Warm | 4.686 | 3.141 | 33.13% | 253.7 |
| BTC / original ring | Warm | 6.040 | 4.328 | 25.79% | 297.3 |
| ETH / direct | Warm | 7.018 | 4.551 | 34.80% | 285.9 |
| ETH / original ring | Warm | 9.018 | 6.506 | 28.37% | 297.0 |

Percentages are medians of the four paired percentage changes, not ratios of the
two displayed medians. Every individual cold pair improved (5.48–26.16%). The
benefit is smaller cold than warm, and cold read/decode remains the largest
stage: candidate medians 3.590/3.801 seconds for BTC direct/ring and 5.828/6.130
seconds for ETH. These stages include I/O and decoding; they do not isolate
physical media service time.

All **32 cold trials started with zero resident source pages** and generated
physical-device read traffic. Projected compressed payloads were 277,497,044
bytes (BTC) and 384,075,253 bytes (ETH). Cold four-thread runs read approximately
282.739–282.755 MB and 392.184 MB at the physical driver respectively; serial
runs read approximately 372.523–372.539 MB and 556.581–556.597 MB. The change in
device traffic is observed evidence, not proof of a particular read-ahead
mechanism or a pure CPU speedup. Device bytes per replay second ranged by
candidate case median from 35.55 to 52.10 MB/s, not raw HDD bandwidth.

All 32 warm trials started fully resident. **31 recorded zero device read
bytes**; BTC ring serial repetition 1 recorded 1,753,088 bytes (seven operations),
below its predeclared 2,774,970-byte limit. This observation is retained rather
than excluded; device-wide counters cannot identify those requests. All 64
trials recorded zero device writes, errors and retries during replay. Integrity
checksum time ranged from 0.179 to 3.334 seconds, outside replay timing; complete
worker times ranged from 4.201 to 21.844 seconds, including initialization and
storage probes.

Four separate **cold full-byte parity** workers, one per symbol/decoder, matched
the previous independent full-stream comparison and exact factor snapshots:

| Symbol | Complete records per worker | Normalized SHA256 |
| --- | ---: | --- |
| BTCUSDT | 64,657,874 | `4ffee1edc8caf85063f37b63ab065b41cdc56fa2b4e5c48d07748e55b9d28770` |
| ETHUSDT | 99,519,717 | `c604911c76331b2bec5c46fe6cec55ee49d84e63677561b606899cf8d9e621cc` |

Those hash-enabled workers passed the cold storage gates; their extra hashing
work is excluded from performance comparisons. Source identities and native
binary hash `9bb6074a0149a302edd4a1f8ab3063f3ae830b15418342738dcacfde450ffb39`
matched the earlier evidence. No native or ring implementation changed here.
Validation: **61 focused tests passed**, including file-content preservation,
cache invalidation, physical-I/O gates and device-fault rejection. The repository
lint target's checks and document/link checks passed.

The companion [campaign manifest](binance_cold_hdd_2026-09-22/campaign.json),
[paired summary](binance_cold_hdd_2026-09-22/summary.json),
[cold byte parity](binance_cold_hdd_2026-09-22/cold-parity.json) and
[artifact hashes](binance_cold_hdd_2026-09-22/SHA256.json) retain all raw workers,
commands, source identities, device observations, frozen runner/helper sources,
test logs and reproduction scripts. The pilot is explicitly separate from the
64-trial campaign.

## Reproduction and remaining scope

The [runner guide](../operations/binance_trade_replay.md) documents
`--cache-mode cold|warm`, `--disk-entry-id` and `--decode-threads 1|4`.
The default `prewarm` mode retains the earlier unchecked cache characterization;
it does not silently claim cold storage. Failed storage gates are retained in
JSON with a failing CLI exit status. A missing physical counter or failed
invalidation stops the trial instead of substituting a warm result.

`--hash-records` adds full normalized-stream SHA256 work inside the timer and is
reserved for separate diagnostic parity trials. Those timings are excluded from
the campaign. The existing internal processing deadline and subprocess watchdog
remain in place. No administrator password or global cache privilege is needed
for the file-local method, though this environment requires execution outside
its sandbox to observe IORegistry counters.

This closes the selected-files OS-cache-cold measurement task only. It does not
provide live-arrival tails, quotes/receive timestamps, independent FIFO strategy
validation, the unresolved instrumentation-overhead gate, the 200-trial FIFO
qualification campaign or Joshua Myers's release review. Other drives, remote
storage, file layouts and genuinely cold hardware need separate validation.
