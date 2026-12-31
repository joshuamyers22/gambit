# SP-04 verification plan — 2026-12-30

Declared before implementation, using the production project template's bounded
verification loop and Python/native guidance. Requirement: project plan SP-04.
Starting revision `8e90430`, clean `production-io-admission`. Implementing agent
acts under the repository owner's task; independent review/release are separate.

## Scope and prerequisite

The performance candidate changes only `cdef idx` to `cdef Py_ssize_t idx` in
`push_back`, using the full actual `gambit.compute_pnl` extension. Inspect the
generated function for native indexing and removal of Python integer boxing.
No GIL release, buffer reuse, FIFO replacement or other speed item is included.

Source inspection shows two unchecked raw allocations and frees only on success.
First verify these using disposable, test-only allocator builds and NumPy's
existing fault allocator. If confirmed, fix null/capacity/numeric checks and
exception cleanup as a separate prerequisite, then compare a safety-equivalent
untyped baseline against the one-line typed candidate. Preserve the original
source and failure evidence; never attribute safety changes to the index speedup.
No test-only allocator hooks ship in production.

## Blocking correctness and safety

- Full actual before/after Cython builds, matching compiler/Cython/NumPy flags,
  source/generated/native hashes and complete build commands retained.
- Independent FIFO oracle and exact native before/after arrays/realized values;
  append, partial offset, cross-zero, empty/zero lots, multipliers, signed prices
  and numeric/index limits. Preserve input arrays and output ownership.
- Inject each raw allocation and each NumPy result allocation failure; record
  native allocation/free/live counts, policy restoration, successful retry and
  account rollback. Test native cleanup on exception, including invalid limits.
- ASan/UBSan on the actual full candidate; leak scope stated accurately. No
  TSan claim is needed for unchanged GIL-held, single-threaded FIFO calculation.
- Full repository quality gate, wheel/sdist source/install checks, notebook
  marker preservation and hosted sanitizer coverage for new tests/probes.

## Predeclared performance comparison

Four complete native calls: append 32, append 4,096, offset 4,096, and the
retained negative control (2,048 open lots plus one same-side fill). Each fresh
worker times 3,000 complete calls, including outputs and deallocation; report
per-call wall/CPU, throughput, complete output hashes and peak RSS.

Four public-accounting cases: same-time append 32/4,096, 128 streamed alternating
fills, and 2,048 existing lots plus one new fill. Three fresh accounts per worker;
seed history and build user fills before timing. Include public admission,
validation, detached snapshots, journaling, FIFO, valuation and final equity
calculation. Export/hash full result tables after timing. Keep fees, multipliers
and deterministic prices identical. No kernel gain substitutes for account time.

Ten alternating fresh-worker pairs per case: 160 workers, one campaign. Primary
native append-4,096 median must improve >=20%; investigate any >5% median native
or account wall/CPU/RSS regression. Account improvement may be small because
Python admission dominates; report it without claiming an unsupported speedup.
For the former 6.13% large-open/one-new-lot control, retain all observations and
predeclare any once-only confirmation before running it. Reject the typed
candidate if a material control regression remains unresolved; do not tune away
the control or silently combine a different algorithm.

## Bounds and stop

Normal workers: 60 seconds/512 MiB aggregate RSS; sequential campaign 300 seconds.
Fault probes: disposable subprocesses, 60 seconds/512 MiB; sanitizer probes/tests
120 seconds/1 GiB with 16 MiB quarantine, no performance timing. Builds and checks
finish before measurement. No GC suppression, ceiling increase or selective data
replacement. At most two substantive corrections after the safety prerequisite;
stop on rubric pass, a retained rejection, or an unresolved resource/domain issue.
Results and disposition go in `../fifo_index_2026-12-30.md` and the project plan.
