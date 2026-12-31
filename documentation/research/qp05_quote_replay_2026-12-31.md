# QP-05 — offline quote/trade replay first slice

Implemented 2026-12-31 using **labeled synthetic fixtures**, as explicitly chosen
by the owner. QP-04 was committed and pushed separately as `a05a8eb` before this
work. QP-05's manifest, deterministic merge/clocks, continuity and bounded native
adapter slice is complete. Authorized observed-corpus/clock qualification, venue
queue validation, QP-06's approved-corpus prerequisite and LAT-09 remain open.
Deferred stabilization is preserved and excluded from this change.

## Delivered behavior

- Strict typed UTF-8 JSONL sources and a canonical versioned/checksummed manifest
  declare source priority, physical ordinal, integer exchange/receive nanoseconds,
  instrument scales/currency/sequence domains, quality, origin and rights/retention.
  Missing receive timestamps never fall back to exchange time. Synthetic clock
  values are explicitly fabricated; metadata cannot prove real capture provenance.
- Merge order is receive time, source priority and physical ordinal. Receive time
  is monotone, exchange watermark uses only the processed prefix, and instrument
  books require contiguous sequences and nondecreasing exchange timestamps.
  Full snapshots cannot conceal gaps. Absolute size/delete deltas reject unknown
  deletes, duplicate/crossed/empty books and depth overflow.
- Atomic trade/post-book records preserve the existing FIFO interface's ordering.
  There is one BOOK or QUEUE projection row per journal row, with owned arrays and
  retained origin clocks. Native source and binary layouts are unchanged. Quotes
  passed to market mode have no passive FIFO trade semantics.
- All source hashes are verified on retained regular-file descriptors before
  emission; EOF checks counts/digests/stat again. Corrupt input, mutation or early
  close cannot publish successful qualification hashes. The private-engine runner
  returns results only after complete verified consumption; native audit overflow
  fails the run. This detects mutation without claiming filesystem snapshots.
- Retention is bounded by one head/source, instrument depth and one output batch.
  Separate source/record/byte/audit hard caps are enforced. No depth fanout, late
  drop, inferred resnapshot or output history exists. Caller-retained batches are
  outside reader retention. Nonzero cancel/response/private-event latency, unpaired
  trades, compression and implicit unit/FX conversion are explicitly unsupported.

The [user/API contract](../source/quote_replay.rst) gives limits and semantics.
Run `python examples/research/quote_replay.py NEW_OUTPUT_DIRECTORY` to regenerate
the retained 48-record [synthetic example](qp05_quote_replay_2026-12-31/example/result.json).
It includes the full portable corpus/manifest and native result inventory.
No observed market corpus is committed. No statistical dependency was introduced;
the Statsmodels-only statistics-package preference is preserved.

## Verification

The [predeclared contract](qp05_quote_replay_2026-12-31/verification.md),
[implementation review](qp05_quote_replay_2026-12-31/review.md), source/artifact
identities, complete logs, coverage XML and receipts are retained in the adjacent
evidence directory. Verification followed the production project template's
explicit unit/clock, bounded-work and independent-reference guidance.

| Check | Result |
|---|---|
| Full Python 3.10 regression with fresh coverage | 2,855 passed; 26 skipped; two existing Statsmodels singular-design warnings |
| Coverage | 86% overall; replay core 93%, journal IO 96%; all existing policy floors pass |
| Focused QP-05/public API on Python 3.10, 3.11, 3.12 | 63 passed on each |
| Linux amd64, Python 3.12.14; rebuilt current native source | 159 QP-05/native/public API tests passed within 4 CPUs/4 GiB |
| Independent references | Offline sort/dictionary reconstruction, hand tie/deletion/clock cases and existing Python market/FIFO execution oracles |
| Chunking | 1/3/17/4096-row test batches; native/projection/origin hashes agree across equivalent configurations |
| Actual wheel and sdist | Build, Twine and release-archive verifier pass; package source bytes match; wheel focused tests: 63 passed |
| Cross-platform/example parity | Source, built wheel and Linux complete result JSON agree exactly, including all manifest/projection/origin/native hashes |
| Static/docs/housekeeping | Focused and full mypy, Ruff, strict Sphinx, notebook cleanliness, native-warning policy and offline lock checks pass |
| Deferred stabilization | All 14 files preserved; FEATURE_STATUS excludes only separately added QP task rows when checking the original hash |

Initial diagnostics identified missing type annotations, three Sphinx heading
underlines, a stale Python 3.11 extension missing an existing native symbol, and
a Linux harness missing benchmark fixtures required by existing tests. Logs for
the documentation/environment failures are retained. Rebuilding unchanged native
sources and correcting the harness resolved the environment failures. A
receipt-collection attempt resolved the venv Python
symlink into the base interpreter; its missing-dependency failures are retained
and the final collector uses the project environment. Final passes are explicit;
none of these initial failures is treated as qualification success.

## Whole-pipeline experiment

The owned workload contains 100,000 fabricated records in two journals, two
instruments and two depth levels/side, with equal-time source ties and repeated
snapshot/delta/trade-post-book updates. Three isolated paired repetitions alternate
17-row and 1,024-row batching. Source generation is excluded; timing includes
manifest load, preverification, decoding, merge/depth/clock maintenance, projection,
native FIFO processing, EOF checks and complete receipt creation. RSS includes
the worker's imports and native engine. Each worker has a 120-second timeout and
1-GiB RSS budget. No tests, builds or containers ran during these qualifying pairs.
The 100-row harness smoke run is retained separately and excluded from this table.

| Batch rows | Median wall time | Maximum process RSS |
|---|---:|---:|
| 17 | 2.31993 seconds | 68.31 MiB |
| 1,024 | 2.31214 seconds | 69.64 MiB |

All six runs have identical projection, source-origin and native-result hashes,
100,000 completed inputs/outputs, one-to-one fanout, at most two merge heads,
two book states and two levels/side. Output high water is bounded by the chosen
batch size. Both configurations process about 43,000 records/second locally;
the small timing difference supports no throughput-benefit claim. These synthetic
local measurements do not establish representative venue or observed latency
performance. No inference or adoption decision is made from three timing pairs.

[Measurements](qp05_quote_replay_2026-12-31/performance/measurements.json) retain
every trial's wall/CPU/RSS, source file hashes/counts/bytes, original manifest SHA,
effective configuration/manifest, engine settings, completion and state high-water
receipts. Batch-size overrides derive an explicit effective manifest from the same
immutable source identities; original and effective identities are both recorded.
The large journals stay outside Git and regenerate deterministically from the
checked-in example generator and benchmark configuration.

Local wheel/sdist validation used the existing preserved local build metadata;
this is not release publication or acceptance of the deferred stabilization
proposal. The next data-track prerequisite is an authorized observed quote/trade
corpus and capture/venue validation. QP-06 remains conditional on that approval
and a named sensitivity workload; QP-07 is the next P1 capability when an owned
strategy requires financing cash flows.
