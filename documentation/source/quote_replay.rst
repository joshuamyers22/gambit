Offline quote/trade replay
==========================

QP-05's experimental first slice uses explicitly labeled synthetic fixtures.
It supplies a typed journal contract and deterministic native adapter; actual
observed-corpus qualification, venue queue approval and LAT-09 remain open.
Run ``python examples/research/quote_replay.py NEW_OUTPUT_DIRECTORY`` to write
a 48-record two-source corpus, manifest and complete native FIFO result.

Storage and identities
----------------------

``write_quote_trade_corpus`` exclusively creates a new directory with bounded
UTF-8 JSONL sources and publishes ``manifest.json`` last. Version 1 uses strict
integer schemas, canonical checksummed manifests and source byte/count/SHA-256
identities. Duplicate JSON keys, missing/unknown fields, nonfinite values,
compression, executable serialization and source symlinks are rejected.
Publication validates storage and row schemas; feed continuity is qualified
only by complete replay. This local publication protocol does not promise
network-filesystem transactions or recovery from machine power loss.

The manifest declares source priority, instrument ID/symbol, integer price and
quantity scales (ticks/lots per whole unit), quote currency, book sequence
domain, quality policy, origin (``synthetic`` or ``observed``), clock provenance,
owner, license and retention. Rights/clock text is an attestation, not proof.
Each record explicitly supplies nonnegative comparable UTC exchange and observed client
receive nanoseconds. Missing receive time never falls back to exchange time;
synthetic fixtures explicitly mark both timestamps as fabricated.

Clock, book and trade semantics
-------------------------------

Sources have physical ordinals starting at zero and nondecreasing receive
times. Merge key is ``(receive_time_ns, source_priority, source_ordinal)``.
Source priority is explicit even at equal time; native sequence starts at zero
and is contiguous across instruments. Each batch retains the source identity,
physical ordinal, original clocks, native sequence and book sequence.
The receive clock is monotone; the exchange watermark is the maximum exchange
time processed so far. Neither clock inspects future records. Per-instrument
exchange times cannot go backward. Receive must be at least exchange and obey
the explicit maximum feed-age limit. Late records are rejected, never dropped.

An instrument starts with a full sorted two-sided ``snapshot``. Every later
update, including a new full snapshot, must reference the current sequence and
increment it by exactly one. ``delta`` sets absolute level quantities; zero
deletes an existing level. Unknown deletes, duplicate levels, empty/crossed
books and excess depth fail. Locked books are permitted. No reset, silent
resynchronization or depth truncation is inferred. Sequence domains describe
per-instrument book updates; formats with source-wide sequence gaps need an
explicit separately qualified importer.

``trade_snapshot`` is an atomic observed trade plus its full post-trade book,
with positive integer trade price/quantity and aggressor -1 (sell) or +1 (buy).
Unpaired trades cannot be reconstructed from a stale quote. QUEUE projection
preserves this trade-before-post-book relationship. BOOK projection supplies
only the post-update quote to the market execution model; it has no FIFO trade
semantics. Both project exactly one native row per input and retain zero native
flags/reserved only after source quality flags are checked to be zero.

Native instruments must share quote currency and monetary unit
``price_scale * quantity_scale``. Cash and fees use that common subunit.
No FX or implicit rescaling occurs. Modeled order-entry latency is separate
from observed receive time. The current engine supports that latency path;
nonzero cancel, response and private-event latency are rejected. Immediate
strategy cancellation and the existing conservative FIFO assumptions remain.

Completion and bounds
---------------------

Use ``with QuoteTradeReplay(corpus) as replay:`` and exhaust
``replay.iter_batches()``. Construction verifies all source hashes on retained
regular-file descriptors. EOF checks count/hash/stat again. This detects
mutation and invalidates the run; it does not lock writers or make a filesystem
snapshot. Source inventories are trusted only after a complete receipt.
Early close/cancellation and errors have no successful result hashes. Iterator
batches are provisional until completion. ``run_quote_trade_replay`` keeps the
native engine private and returns results only after full validation.

One decoded head per source, per-instrument depth state and one output batch
are retained. Defaults allow 16 sources, 64 instruments, 32 levels/side, 1024
rows/batch, 64 KiB/record, 64 MiB/source, 256 MiB total and one million records.
Hard caps are 256 levels/side, 4096 rows/batch and 100,000 native audit entries.
Manifest size is capped at 1 MiB. There is no depth fanout, unbounded reorder
queue or output history. Returned arrays own memory; caller-retained batches
are outside reader retention bounds. Native audit exhaustion fails the run.

Qualification
-------------

Independent offline sorting/book reconstruction, Python FIFO/market execution
oracles, tie/clock cases, chunk invariance, corruption, mutation, bounds and
unsupported semantics are tested against the real native engine.
``benchmarks/quote_replay.py`` measures load/checksum/merge/book/clock/projection/
native execution/completion together with bounded isolated workers. Synthetic
performance does not establish representative venue behavior or latency.
