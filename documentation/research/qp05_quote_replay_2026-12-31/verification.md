# QP-05 first-slice verification contract — 2026-12-31

Owner requests commit/push of QP-04 and QP-05's offline manifest, deterministic
merge/clock, snapshot/delta continuity and bounded BOOK_DTYPE/QUEUE_DTYPE adapter.
QP-04 baseline a05a8eb is pushed. Owner explicitly selects labeled synthetic
fixtures for this first slice; no observed market quote/receive corpus is claimed.
Preserve deferred stabilization. Implementing agent owns this experimental
data/core slice; actual corpus/venue and production approval remain separate.

Storage decision: versioned strict typed UTF-8 JSONL journals plus a canonical
checksummed manifest. Exact integer nanoseconds/ticks/lots and bounded records
are required; no dataframe inference, executable loading or compressed storage.
This avoids claiming a new binary ABI or adopting an upstream format. Existing
native BOOK/QUEUE layouts remain unchanged and are tested through the real engine.

Manifest binds source IDs, physical source ordinals, explicit source tie priority,
file sizes/counts/checksums, instrument scales/currency/sequence domain, quality,
clock-provenance, owner/license/retention and synthetic versus observed origin.
Exchange and client-receive timestamps are always explicit; receive >= exchange.
No fallback copies event time into missing receive time. Clocks are declared
comparable UTC nanoseconds; metadata is attestation, not proof of capture truth.

Merge by receive time, source priority and physical ordinal. Each source has
contiguous ordinals from zero and nondecreasing receive times. Per-instrument
book exchange time cannot go backward. Keep one decoded head per source and an
explicit receive clock / maximum exchange watermark. No late drops or repair.

Support full quote snapshots, absolute size/delete deltas and explicitly atomic
trade-with-post-book snapshots. A book begins with a snapshot. Every subsequent
book update requires previous_book_sequence == current and sequence == current+1;
subsequent snapshots cannot hide gaps. Depth/side limits, unique price levels,
nonempty two-sided books and bid<=ask are checked before mutation. Reject unknown
deletes and truncated depth rather than fabricate state. An unpaired trade or
an inferred last-quote/post-trade relationship is unsupported and rejected.

Native projection is one record per input, with fresh contiguous zero-based native
sequence and retained source ID/ordinal/clock origins. BOOK consumes post-update
quotes; QUEUE consumes paired trade followed by that same post-trade book. Source
quality flags are retained and any nonzero quality is rejected; native flags/
reserved are zero only after validation. No many-level fanout or retained output
history. Exact scales/currency must share the native monetary unit; no FX or unit
conversion is implicit. Feed age is bounded by an explicit policy.

Model order-entry latency separately. Existing native execution supports only
that latency path; nonzero cancel/response/private-event latency is explicitly
unsupported for native execution. Do not collapse those fields into observed
receive time or claim race/latency models the engine does not have.

Verify all source sizes/hashes on retained file descriptors before emitting;
check count/digest/stat again at EOF. Missing, corrupt, changed, truncated,
unknown-field or duplicate-key data invalidates the run. Early close/cancellation
is incomplete, not a successful prefix. A bounded native runner returns results
only after full source/continuity validation and complete consumption. Bounded
owned batches cannot alias reusable output scratch. Native audit capacity is
explicitly limited; loader failure never returns a successful native partial run.

Independent references: hand two-source receive/tie ordering and full book states;
independent offline sort/reconstruct; existing Python FIFO/market oracles; native
real-engine parity across chunk sizes and order-entry arrival boundaries. Cover
gaps/duplicates/backward timestamps, crossed/empty/depth overflow books, missing
receive fields, nonzero quality, unsupported trades/latencies/units, source mutation,
strict/corrupt journals/manifests, early close, owned batches and bounded fanout.

Bounds: <=16 sources, <=64 instruments, <=256 levels/side (default32), <=1,000,000
records, <=64MiB/source and <=256MiB total journals, <=1MiB manifest and <=64KiB
record, <=4096 rows/projection batch, <=100,000 native audit entries. No unbounded
reorder/matching buffers or callbacks. Benchmarks <=100,000 records/trial, <=3
paired repetitions, <=120s/process and <=1GiB observed RSS; Linux <=4CPUs/4GiB.
Run Python 3.10–3.12, Linux, full regression/coverage, type/lint/docs and actual
wheel/sdist. Each pass adds new evidence; <=3 substantive fixes per failure class,
stop after required passes or a proved unsupported boundary. Do not broaden into
venue feeds, live wrappers or LAT-09 promotion.
