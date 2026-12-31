# Current native FIFO loop profile

Date: 2026-09-24 local (captures 2026-09-25 UTC). **Diagnosis complete.**
The strongest first experiment is simplifying the aggressor-validity branch in
the existing native loop. No engine code, build flags or runtime defaults changed;
no speedup or qualification is claimed.

## Workloads and identity

Profiled the currently imported native extension, SHA-256
`9bb6074a0149a302edd4a1f8ab3063f3ae830b15418342738dcacfde450ffb39`,
and native source SHA-256
`f105edf624b52419ce35d1951f3554842b9f0168eb83cbb0c857812f1eeaca37`.
These match the retained LAT-05 binary used in the
[latest qualification campaign](qualification_campaign_2026-09-23.md).
The working checkout contains prior uncommitted work; exact source snapshots,
runtime identity, dirty-state observations and the retained build attestation are
included in the evidence. The binary was not rebuilt for profiling.

The host was the reference Apple M4, macOS 15.5/24F74, Python 3.10.20 and
NumPy 2.2.6. Observations showed AC power, low-power mode off and no recorded
thermal/performance warnings. There was no reserved quiet interval or CPU
isolation for these diagnostics; Docker services were not paused. Xcode
Instruments was unavailable, so `/usr/bin/sample` captured stacks at a requested
1 ms interval. A sandbox attempt failed during process inspection and is retained;
the permitted outside-sandbox retry succeeded.

- **Sparse:** existing supervised diagnostic runner, the complete 946,944,000-event
  `fifo-3y-sparse-v1` workload, default 65,521-record chunks and rebalance interval
  10,000. A 30-second sampling window covered part of the complete run. All
  canonical controls matched: 88,776 orders, 595,838 fills, both SHA-256 hashes,
  processed count and reconciled ledger. Sampled execution was **4.194756 s**,
  including **0.004526 s** result materialization. This perturbed observation must
  not replace the unprofiled campaign's approximately 3.96-second median.
- **Dense:** the complete 2,000,000-event `fifo-2m-dense-v1` corpus was prepared
  once into immutable chunks (176,000,000 bytes), with the same chunk size and
  rebalance interval 16. Following one discarded warm-up, a 20-second sampling
  window exercised **841 fresh-engine replays / 1,682,000,000 events**. Every
  replay matched the canonical result hash, 110,491 orders and 190,412 fills;
  warm-up and final ledgers reconciled, and the input hash remained unchanged.
  Native processing median was **15.794 ms per replay**; materialization median
  was **0.787 ms**. Peak worker RSS was **328,859,648 bytes**. These are repeated
  prepared-corpus diagnostics, with different cache/allocation conditions from
  streamed replay; they are not independent throughput or acceptance trials.

## Native attribution

Counts below are **exclusive leaf samples inside `TopOfBookBacktester` methods**.
They exclude sleeping background threads, Python, input generation and hashing.
The parser subtracts immediate-child counts to avoid double-counting `fill`
beneath `process_queue_batch`, and independently checks all entries in sample's
collapsed leaf tables. Main-thread totals were 25,590 sparse and 17,235 dense;
native denominators were **1,964** and **11,641**, respectively.

| Native region | Sparse samples (% of native) | Dense samples (% of native) |
|---|---:|---:|
| Trade-event validation, source lines 130–133 | 828 (42.16%) | 2,602 (22.35%) |
| Aggressor-validity check (subset of preceding row) | 585 (29.79%) | 1,824 (15.67%) |
| Inlined book validation, state, queue and rebalance processing | 1,130 (57.54%) | 6,570 (56.44%) |
| Fill accounting | 5 (0.25%) | 2,456 (21.10%) |
| Remaining loop control | 1 (0.05%) | 13 (0.11%) |

The compiler maps the entire inlined `process<true>` body to the call site at
source line 136. The sampler combines several instruction offsets on that line;
these observations cannot reliably split book validation, state updates, queue
matching and rebalance work. Percentages are sampled instruction-pointer shares,
not measured cycle shares or recoverable runtime percentages. Sampling skid and
source grouping prevent precise instruction-cost or branch-miss attribution.

## Assembly findings and ranked experiments

1. **Simplify aggressor membership validation first.** In
   [`process_queue_batch`](../../src/gambit/cpp/factor_cache/top_of_book_backtest.cpp),
   the valid positive-trade case compiles to comparisons against `-1` and `+1`
   with separate conditional branches. The prominent sampled offsets `+272`
   and `+284` are those comparisons. The generator chooses both signs from a
   pseudo-random bit, making this a plausible branch-prediction cost. Test an
   equivalent unsigned membership expression that permits exactly those two
   values, inspect whether Clang emits fewer branches, then measure. Preserve
   zero-trade rules, invalid-value rejection and queue-before-book error ordering.
   **The profile supports this hypothesis; it does not prove branch misses or
   predict a 30% improvement.**
2. **Reduce repeated state and bounds work if the first experiment is insufficient.**
   Assembly still loads the processed counter at both validation and update,
   writes receive time and counter each event, and reconstructs instrument-vector
   length from its begin/end pointers within the loop. Investigate retaining
   immutable bounds and suitable state in locals across a batch. The grouped
   inline samples support investigating this region but cannot rank these
   individual operations. Preserve failure poisoning, first-error behavior and
   all order/cash sequencing; verify exception paths as well as successful traces.
3. **For dense trading, investigate checked monetary multiplication.** `fill`
   becomes material at 21.10% of native samples. Its inlined notional check at
   source line 270 accounts for 1,054 dense observations (9.05% of native), and
   the generated overflow guard contains a signed division by price. Evaluate
   an equivalent overflow-checked multiplication only as a separate candidate,
   retaining exact integer arithmetic, overflow errors and fee rounding. The
   source group includes neighboring instructions, so this is not a measured
   division-only cost. Sparse replay provides little justification for starting
   with fill optimization.

Two earlier ideas are lower priority after inspecting the actual binary:
the per-event processing call is already inlined, and price/size validation
already uses ARM vector comparisons and reductions (`cmgt`, `cmlt`, `umaxv`).
The GIL is released and the mutex acquired once per batch. None of these should
be described as a newly available optimization.

## Evidence, reproduction and validation

- [Recomputed analysis](native_loop_profile_2026-09-24/analysis.json),
  [dense sampling driver](native_loop_profile_2026-09-24/profile_dense.py) and
  [call-graph audit](native_loop_profile_2026-09-24/analyze.py).
- [Raw captures and source snapshots](native_loop_profile_2026-09-24/raw-evidence.tar.gz),
  [native loop/fill assembly](native_loop_profile_2026-09-24/native-loop-disassembly.txt),
  [bundle manifest](native_loop_profile_2026-09-24/manifest.json) and
  [checksums](native_loop_profile_2026-09-24/SHA256.json).
- Original raw directory:
  `/Users/jkm0607/Projects/gambit-evidence/native-loop-profile-2026-09-24`.

From the repository root, use fresh output directories and run captures serially:

```sh
.venv/bin/python benchmarks/profile_replay.py sample --path fifo --seconds 30 \
  --output-dir /tmp/gambit-current-sparse-profile
.venv/bin/python documentation/performance/native_loop_profile_2026-09-24/profile_dense.py \
  "$PWD" /tmp/gambit-current-dense-profile
```

Both samplers and workers exited successfully. Canonical regression controls,
ledger reconciliation and exclusive-sample accounting passed. The evidence
scripts pass Ruff; the three existing latency-document contract tests pass.
Bundle checksums, local documentation links and whitespace were verified.
No new independent full-volume oracle, sanitizer build, release CI or performance
qualification was needed or claimed for this diagnostic-only change. Native
source and binary hashes were rechecked after profiling.

The next engineering step is one aggressor-validation candidate, followed by
paired sparse/dense execution measurements and unchanged semantic tests. Any
retained native candidate must renew independent trace parity and applicable
native validation. The existing statistical qualification and production-data
gaps remain separate; these profiles do not close them.
