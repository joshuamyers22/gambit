# Per-event state and bounds profile — 2026-09-25

**Diagnosis complete; native code unchanged.** The next narrowly scoped experiment
is retaining the processed counter and previous receive time in local variables
across a batch. Instrument-vector bounds reconstruction is a lower priority.
Neither conclusion establishes a speedup or permits removing validation.

This follows the [three rejected aggressor variants](aggressor_optimization_2026-09-24.md)
and resolves the source-line grouping limitation in the
[earlier native profile](native_loop_profile_2026-09-24.md).

## Method and controls

Profiled the existing Apple M4 native extension, without rebuilding, stripping,
patching or replacing it. SHA-256 identities before and after are:

- Native extension: `9bb6074a0149a302edd4a1f8ab3063f3ae830b15418342738dcacfde450ffb39`.
- Native source: `f105edf624b52419ce35d1951f3554842b9f0168eb83cbb0c857812f1eeaca37`.

The reference host remains macOS 15.5/24F74, CPython 3.10.20 and NumPy 2.2.6.
Power observations showed AC power, low-power mode off and no recorded thermal
or performance warning. No new quiet interval or CPU isolation was attested;
Docker services were not paused. These are diagnostic observations, not
independent performance trials or a qualification campaign.

The installed `/usr/bin/sample` exposes `-nodsyms`. Attaching with `-mayDie`
before native import preserved raw, individual instruction addresses. The
analyzer subtracts the recorded native image load address, resolves methods
against the unchanged binary's `llvm-nm` symbol table and assigns instruction
addresses to reviewed, nonoverlapping assembly ranges. Immediate-child counts
are subtracted so a call to `fill` is not also charged to the caller. Main-thread
leaf totals and all entries in the sampler's collapsed leaf table are checked.
Merged native addresses cause analysis to fail; their counts are never divided
or assigned to a representative instruction.

- **Sparse:** complete 946,944,000-event canonical replay with 65,521-record
  chunks; 30-second sampling window covers part of that run. All input/result
  hashes, 88,776 orders, 595,838 fills and ledger checks passed. Sampled execution
  was 4.121175 s, including 0.004401 s materialization. This perturbed observation
  does not replace unprofiled measurements.
- **Dense:** immutable prepared 2,000,000-event canonical corpus with the same
  chunk size, one discarded warm-up, then **736 fresh-engine repetitions /
  1,472,000,000 events**. All repeated controls matched: 110,491 orders and
  190,412 fills. Initial/final ledgers reconciled; input bytes remained unchanged.
  Processing median was 16.239 ms and materialization median 0.851 ms; peak RSS
  was 349,863,936 bytes. The 20-second capture includes a one-second bootstrap
  wait and preparation, excluded from the native sample denominator. Reusing
  prepared chunks changes cache/allocation conditions relative to streamed replay.

Two attempts are also preserved: sandbox process inspection failed while its
sparse worker completed successfully; the first dense capture completed 880
correct repetitions but merged native addresses and is excluded from instruction
attribution. The successful dense retry preloaded the sampler before imports.

## Measured instruction regions

Denominators are **1,920 sparse and 10,496 dense exclusive native-method leaf
samples**, drawn from 25,749 and 17,133 main-thread samples respectively. Percentages
are instruction-pointer sample shares, not cycle costs or removable runtime.

| Region | Sparse samples / native share | Dense samples / native share |
|---|---:|---:|
| Sequence and counter validation | 589 / 30.68% | 1,871 / 17.83% |
| Event timestamp and maximum feed-age checks | 140 / 7.29% | 432 / 4.12% |
| Previous receive-time ordering | 103 / 5.36% | 345 / 3.29% |
| Instrument bounds and flags | 88 / 4.58% | 234 / 2.23% |
| Per-instrument countdown | 83 / 4.32% | 1,323 / 12.60% |
| Book price/size validation | 70 / 3.65% | 204 / 1.94% |
| Receive-time and processed-counter updates | 35 / 1.82% | 297 / 2.83% |
| Instrument address, bid mark and pending check | 30 / 1.56% | 111 / 1.06% |
| Trade validation, retained unchanged | 757 / 39.43% | 2,215 / 21.10% |
| Fill accounting | 5 / 0.26% | 2,171 / 20.68% |

The table selects regions relevant to this investigation; full attribution,
including queue matching, arrivals, rebalance and loop control, is in
[analysis.json](state_bounds_profile_2026-09-25/analysis.json).

**The sequence row needs particular caution.** Its largest instruction is
`0x37bb4: ldr x8, [x21]`, loading the input sequence immediately at the landing
point of the aggressor branches: 460 sparse and 1,438 dense samples. This could
reflect branch recovery or sampling skid; it does not prove the sequence load
itself consumes that fraction of time. No hardware branch-miss or cycle counters
were collected. The subsequent processed-counter load at `0x37bb8` has 105 sparse
and 320 dense samples (5.47% / 3.05%). Its end-of-event store at `0x37b54` has 34
and 232 (1.77% / 2.21%).

Likewise, most samples in the bounds/flags region are on the input instrument/flags
load at `0x37bdc`: 83 sparse and 229 dense. The actual vector-length reconstruction
at `0x37bcc` through `0x37bd8` accounts for only **five samples in each capture**
(0.26% / 0.05%). Zero or few observations are not proof of zero cost, but this
profile provides little support for making bounds hoisting the first optimization.

The dense countdown region is concentrated on its load and store, including
1,027 samples at `0x37b34`, a common return/branch destination from queue work.
That placement also limits causal attribution. This is mutable per-instrument
state; it cannot simply be replaced with one global batch counter.

## Ranked next experiments and semantic constraints

1. **Processed counter and previous receive time in locals across a batch.**
   Assembly reloads `processed_` for validation and again for increment, then
   writes it each event. It also stores `last_receive_time_` each event. Source
   review shows queue/fill/rebalance helpers do not read these members, and the
   engine mutex is held for the batch. This makes a narrow local-state experiment
   plausible. Keep expected sequence, overflow and receive-order checks on every
   event, including the first event of each subsequent batch. Preserve state
   commitment on failure, failed-engine poisoning, empty-batch behavior and the
   existing market path. Inspect emitted code before launching paired screening.
2. **Immutable instrument base/count and maximum feed age.** The instrument
   vector is resized only in construction; the maximum age is fixed. Hoisting
   these values is semantically plausible, but their direct sample evidence is
   weaker. Test separately if counter-state work does not satisfy the retention
   gate, so any effect has a clear source.
3. **Dense countdown/queue-state work.** Revisit after a candidate profile or
   with a more representative dense strategy. Interleaved instruments, pending
   orders and rebalance boundaries require exact sequencing; do not skip events
   or alter countdown semantics based on this sample concentration.

Preserve trade-before-book validation and first-failing-event behavior. Whole-batch
prevalidation can change an earlier audit-capacity exception into a later input
exception; existing FIFO tests explicitly forbid that. Keep integer overflow,
instrument bounds, timestamps, flags, queue/fill accounting and canonical traces
exact. Any implementation candidate needs fresh sparse/dense paired screens,
the approved improvement threshold and p95/peak-RSS regression guardrails,
independent full-volume parity and applicable native validation. The rejected
aggressor tradeoff is not reopened by these observations.

## Evidence and verification

- [Analysis script](state_bounds_profile_2026-09-25/analyze_state.py),
  [raw call-tree parser](state_bounds_profile_2026-09-25/parse_sample.py),
  [reviewed assembly](state_bounds_profile_2026-09-25/native-loop-disassembly.txt).
- [Raw capture/source archive](state_bounds_profile_2026-09-25/raw-evidence.tar.gz),
  [manifest](state_bounds_profile_2026-09-25/manifest.json), and
  [verification](state_bounds_profile_2026-09-25/verification.json).
- External originals:
  `/Users/jkm0607/Projects/gambit-evidence/state-bounds-profile-2026-09-25`.

The instruction analyzer verifies all mapped loop PCs against the saved assembly,
checks native region totals and audits 56 sparse / 118 dense collapsed-table
entries. Merged-address rejection, canonical controls, source/binary identity,
archive hashes, local document links, evidence-script lint and existing latency
document contract tests were checked. No native implementation, defaults or build
flags changed; no speedup, sanitizer run, new oracle campaign or promotion is
claimed. Existing LAT-09 statistical and production-data gaps remain open.
