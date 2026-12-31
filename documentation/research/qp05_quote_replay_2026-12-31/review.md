# QP-05 implementation review — 2026-12-31

Scope is the owner's first slice with explicitly selected synthetic fixtures.
Reviewed against the predeclared verification contract and the production
project template's explicit units/clocks, bounded-work and independent-reference
guidance. This is an implementing-agent review, not independent owner approval.

Observable decisions and checks:

- Storage is strict versioned JSONL with manifest published last. No binary ABI,
  compression or new statistical dependency was introduced. BOOK/QUEUE/native
  source files are unchanged. Duplicate keys and unknown/missing fields fail.
- Source hashes are verified before emitting, on the same descriptors retained
  for replay; byte count is capped during preverification even if a writer grows
  a file. EOF rechecks digest/count/stat. Nonregular files and symlinks fail.
- Continuity is per instrument and cannot be hidden by a later full snapshot.
  Independent dictionary reconstruction and explicit deletion/gap examples
  check the projection separately from native execution oracles.
- FIFO accepts an explicit atomic trade/post-book relationship. No stale-quote
  join, unpaired trade reconstruction or inferred missing receive timestamp is
  implemented. Only existing order-entry latency is supported; the other three
  modeled latency fields reject nonzero values before execution.
- A local native engine cannot escape on loader failure; complete results require
  iterator exhaustion and EOF checks. Early close and mutation receipts do not
  expose successful hashes. Returned arrays own their memory.
- Reader retention is bounded by sources, instrument depth and batch rows. Source
  inventory, byte/record limits and native audit capacity are separately bounded.
  Caller-retained output is explicitly outside the reader's bound.
- One projection record per journal record means no depth fanout. Whole-pipeline
  measurements compare equivalent chunk configurations and require identical
  projection/origin/native result hashes.
- The initial Python 3.11 binary lacked the already-existing native replay class;
  rebuilding unchanged current native sources resolved it. Strict Sphinx found
  three short heading underlines, now fixed. The first Linux harness omitted
  benchmark fixtures used by existing tests; copying that directory resolved its
  two failures. Initial diagnostic logs are retained alongside final passes.
- Deferred stabilization remains excluded. Preservation hashes cover all 14
  deferred files; only the QP-05 feature row is added to FEATURE_STATUS.

Remaining boundaries: authorized observed market data, capture-clock validation,
venue sequence importer/queue assumptions, cancel/fill races under a future
latency model, LAT-09 and release/production approval. Synthetic evidence closes
none of these boundaries and does not satisfy QP-06's approved-corpus dependency.
