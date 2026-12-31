# SP-04: native FIFO append index — 2026-12-30

**Implemented and retained locally.** In the full actual extension, changing
`cdef idx` to `cdef Py_ssize_t idx` reduced the complete 4,096-append native call
from **39.29 to 17.58 µs (55.25%)**. Complete public accounting showed essentially
no append-heavy benefit: **48.60 to 48.59 ms (0.03%)**. The retained
2,048-open-lots/one-new-lot control was **0.99% slower in the kernel** and **0.02%
faster in accounting**, within the predeclared 5% nonregression tolerance. The
historical prototype's 6.13% regression did not reproduce at that threshold.
This is local adoption evidence, not a claim of zero regression, an overall
backtest speedup, supported-platform qualification or production approval.

## Actual change and required safety prerequisite

The performance change is exactly one declaration in `push_back`:

```cython
cdef Py_ssize_t idx = self._start_idx + self.size - 1
```

The [minimal patch](fifo_index_2026-12-30/typed-index.patch) is measured against
a safety-equivalent untyped baseline. Both variants build the **entire real
`gambit.compute_pnl` module**, not an extracted loop. Generated C++ before has a
`PyObject *` index, `PyLong_FromSsize_t`, `__Pyx_PyIndex_AsSsize_t`, reference
counting and error paths. After has a `Py_ssize_t` local and direct pointer
indexing. See the [before](fifo_index_2026-12-30/generated-push-before.cpp.txt)
and [after](fifo_index_2026-12-30/generated-push-after.cpp.txt) function extracts
and [asserted source inspection](fifo_index_2026-12-30/source-inspection.json).
No workspace reuse, GIL release, data layout or FIFO arithmetic change is included.

The user's required allocation tests exposed pre-existing safety defects in the
original actual kernel. Either raw allocation failure caused SIGSEGV in a
core-disabled child. Failure of either NumPy output allocation left **two raw
buffers live**. The [original failure record](fifo_index_2026-12-30/original-fault-results.json)
retains the outcomes rather than testing these crashes in the main interpreter.

The separate [safety prerequisite](fifo_index_2026-12-30/safety-prerequisite.patch)
checks malloc results, initializes both buffers to null, and frees them on every
return or exception, including second-buffer creation and either output failure.
It also rejects total FIFO capacity beyond `INT_MAX` before allocation (existing
`at` and extra-capacity parameters remain C `int`), checks addressable allocation
size, and rejects native `LONG_MIN`, whose negation previously had undefined
behavior. `LONG_MAX` and `LONG_MIN + 1` remain supported. These are explicit new
failure boundaries, not silent truncation or saturation. Zero-capacity buffers
need no allocation. The append-index experiment compares **only the declaration**
with these protections held identical; no safety benefit is attributed to typing.

## Provenance and reproduction

Starting revision: `8e90430dec539f63899b049df8fe7aa40038482b` on
`production-io-admission`. The [verification plan](fifo_index_2026-12-30/verification.md)
was declared before implementation using the production project template's
bounded verification guidance. The implementing agent acts under the repository
owner's task; independent financial review and release gates remain separate.

Builds use CPython 3.10.20, Cython 3.3.0, NumPy 2.2.6 and Apple Clang 17.0.0 on
arm64 macOS. Release flags match (`-O3`, no fast-math); ASan/UBSan uses a separate
`-O1` build and is never timed. Complete commands, generated/native hashes and
compiler identity are retained for [before](fifo_index_2026-12-30/build-before.json),
[after](fifo_index_2026-12-30/build-after.json),
[sanitizer](fifo_index_2026-12-30/build-asan.json) and the disposable
[test allocator](fifo_index_2026-12-30/build-probe-asan.json). The initial safety
build's signedness warning was corrected before either measured release build;
its [log](fifo_index_2026-12-30/build-before.log) is retained.

| Identity | SHA-256 |
|---|---|
| Original source | `e3f8f2f90e89dd3313cda6e10bb1d932399d52562df6b464bc06410696ec8e10` |
| Safety-equivalent untyped source | `172635f9237532175b84fe0ab1ed1dbc2c6ea8efa0ef3e2b012fae7a6ea7052f` |
| Candidate source | `cfe2e1847877804c4040ec6fc2880f37d8120b794ca433a1be59fa26adb5df16` |
| Measured untyped extension | `68d483243f2857a71e5a03156caa8de6b50c65172fabde7a7295bcbc0d5e408b` |
| Measured typed extension | `25707ab8c2e6f9de124a611a49302c4a0dc7a4824d7ac7977cd11c57e5af22d2` |

The [original](fifo_index_2026-12-30/original-compute_pnl.pyx.txt) and
[safety baseline](fifo_index_2026-12-30/safe-baseline-compute_pnl.pyx.txt) are
retained. The measured candidate matches the final source byte for byte, and
all notebook marker lines match the original. The active editable extension
has the measured candidate's hash; the independently built wheel has a different
binary hash, with matching source and separate tests recorded below.

To reproduce, use a frozen development environment and fresh output paths:

```sh
python tools/build_pnl_variant.py --output /tmp/sp04-before --pyx documentation/performance/fifo_index_2026-12-30/safe-baseline-compute_pnl.pyx.txt
python tools/build_pnl_variant.py --output /tmp/sp04-after
python documentation/performance/fifo_index_2026-12-30/benchmark.py --before /tmp/sp04-before --after /tmp/sp04-after --output /tmp/sp04-results
python tests/run_pnl_allocation_check.py --build-dir /tmp/sp04-faults
GAMBIT_SANITIZER_RUN=1 python tests/run_pnl_allocation_check.py --build-dir /tmp/sp04-sanitized-faults
make check
```

## Complete-call and accounting measurements

One campaign: **10 alternating fresh-process pairs per case, 160 workers,
38.60 seconds**, all within 60 seconds/512 MiB per worker and the 300-second
campaign ceiling. There was no selective rerun or confirmation campaign.
Each worker verifies its exact native binary digest. Polars/OpenBLAS thread
counts are fixed to one for both variants; GC is left enabled.

Native workers time **3,000 complete allocating calls**, including input-buffer
copy, FIFO, result arrays and raw-buffer cleanup. Replacement releases the
previous result during the loop; the final result remains live for checking.
Native inputs and expected outputs are checked independently and remain
unchanged. Public-account workers time three fresh accounts' complete admission
and final equity calculation, including validation, snapshots, journaling, FIFO
and valuation; report their median. User-fill construction and the 2,048-lot
seed precede timing. Four full result tables and open-lot arrays are exported
and hashed after timing. All before/after hashes agree in every worker.

**Native times are µs/call; accounting times are ms/scenario.** CPU is process
CPU time, and RSS is the complete process peak (imports, setup/seed, admission,
results and exports), not an incremental kernel allocation measurement.
Positive percentages mean less wall time. These are medians of worker values.

| Case | Wall before → after | Wall improvement | CPU before → after | Peak RSS MiB before → after |
|---|---:|---:|---:|---:|
| native_append32 | 0.8044 → 0.7406 | +7.93% | 0.8047 → 0.7405 | 67.633 → 67.469 |
| native_append4096 | 39.2942 → 17.5826 | +55.25% | 39.2937 → 17.5578 | 67.781 → 67.820 |
| native_offset4096 | 20.0470 → 20.6672 | -3.09% | 20.0473 → 20.6675 | 67.820 → 67.820 |
| native_large_open_one | 2.6332 → 2.6592 | -0.99% | 2.6332 → 2.6590 | 67.633 → 67.562 |
| account_append32 | 0.4504 → 0.4583 | -1.75% | 0.4500 → 0.4580 | 75.430 → 75.391 |
| account_append4096 | 48.6021 → 48.5877 | +0.03% | 48.6010 → 48.5825 | 108.648 → 108.922 |
| account_sparse128 | 6.3657 → 6.5070 | -2.22% | 6.3660 → 6.5070 | 77.023 → 77.094 |
| account_large_open_one | 0.3273 → 0.3272 | +0.02% | 0.3265 → 0.3265 | 90.516 → 90.195 |

The append-heavy native throughput rises from approximately **25,449 to 56,874
calls/second** (4,096 appends per call). Public append-heavy throughput stays
approximately **20.58 scenarios/second**. This explains why the kernel gain
cannot be advertised as an accounting gain.

Accounting fixtures include multiplier 10, fee 0.01, commission 0.02, and mark
110. Sparse accounting admits 128 individually streamed alternating fills.
The large-open control seeds 2,048 lots at 100, then adds one at 101; seed cost
is excluded from its admission time but included in process peak RSS.
The offset native control closes 4,096 lots and performs no appends; its 3.09%
slowdown is retained. Account changes range from 2.22% slower to 0.03% faster;
CPU/RSS controls also remain within the declared 5% tolerance. The largest
median RSS increase is 0.27 MiB (0.25%) in append-heavy accounting.

[Campaign and full build identities](fifo_index_2026-12-30/campaign/campaign.json),
[all 160 observations](fifo_index_2026-12-30/campaign/rows.json),
[summary](fifo_index_2026-12-30/campaign/summary.json) and
[reproducible harness](fifo_index_2026-12-30/benchmark.py) retain all raw worker
logs alongside them. The primary native gain exceeds the declared 20% adoption
threshold and no measured median control regression exceeds 5%. Therefore the
one-line index change is retained locally; tighter deployment budgets would
need their own qualification rather than treating this tolerance as a guarantee.

## Correctness, failures and cleanup

- Both safety-equivalent full release variants pass the same **29 FIFO/native
  oracle tests**. The nine new cases cover exact independent-ledger parity at
  0/1/32/4,096 initial lots, zeros, shorts, cross-zero/partial fills, dyadic
  signed prices, multipliers, native quantity limits, input preservation and
  owned empty/nonempty outputs. Existing golden accounting verifies fees and
  complete equity reconciliation; rollback tests cover restored journal state.
- **10 disposable failure/limit cases pass in release and ASan/UBSan builds**:
  each of two raw-buffer failures, each NumPy output failure, normal success,
  numeric/capacity limits, and four corresponding Account rollback/retry cases.
  Raw allocation/free/live counts balance; NumPy policies restore and release;
  input/account tables, lots, ledger and caches restore before a successful
  retry. Oversized metadata-only views are rejected before allocation or access,
  with a raw failure armed as a backstop. Three oversized-length combinations
  reject before allocation, while exactly `INT_MAX` reaches the injected
  allocation failure in both open/new positions, checking the inclusive boundary. See
  [release results](fifo_index_2026-12-30/allocation-final/results.json) and
  [sanitizer results](fifo_index_2026-12-30/allocation-final-asan/results.json).
- The actual full ASan/UBSan candidate passes **69 financial/native/rollback
  tests**, with a binary-digest assertion and enforced 120-second/1-GiB limit:
  [log](fifo_index_2026-12-30/sanitized-bounded-tests.log),
  [resource record](fifo_index_2026-12-30/sanitized-bounded-tests.json).
  A 2,000-iteration native lifetime workload also exercises FIFO append/offset
  output release under ASan/UBSan. The local runtime has `detect_leaks=0`;
  its printed leak-check return is **not a local LeakSanitizer qualification**.
  Explicit raw counters establish the tested failure-path cleanup.
- Hosted native correctness and ASan/UBSan suites include the new tests. The
  sanitizer workflow builds its own disposable full-module allocator variant
  and runs the ten cases. The exact build-and-run command also passes locally:
  [CI command smoke](fifo_index_2026-12-30/ci-allocation-smoke/results.json).
  The existing hosted Linux LSan lifetime gate now also
  tracks FIFO buffers/outputs; its existing positive-control leak gate remains.
  Hosted results remain separate from these local passes. No new concurrency or
  GIL-release path is introduced, so no additional TSan claim is made.
- `make check` passes: **2,427 tests**, coverage policy, lint, types, all **10/10
  financial mutation controls**, native warning audit, Sphinx, source/notebook
  cleanliness, wheel/sdist build, Twine and artifact inventory. The initial
  import-order lint failure and final passing run are both retained:
  [initial](fifo_index_2026-12-30/make-check.log),
  [complete gate](fifo_index_2026-12-30/make-check-final.log).
- The built wheel imports its own native extension and passes the **29 oracle/
  boundary tests**. The sdist's `.pyx` matches the final source. The wheel and
  active extension expose no allocator test hooks:
  [wheel/source identities](fifo_index_2026-12-30/wheel-smoke.json),
  [wheel tests](fifo_index_2026-12-30/wheel-tests.log),
  [active identity](fifo_index_2026-12-30/active-identity.json).

Test allocator instrumentation is confined to disposable copied builds via
`tools/build_pnl_variant.py --probe`; production source and wheels do not contain
those exports. The prerequisite's explicit capacity/LONG_MIN rejection is the
material behavior change requiring native/accounting review. Supported-platform
CI, independent review and existing release approval remain open. SP-06 causal
lookup measurement is the next speed-plan item.

The [artifact checksum inventory](fifo_index_2026-12-30/manifest.json) and
[final audit](fifo_index_2026-12-30/final-audit.json) bind the retained evidence;
the safety patch followed by the type patch reconstructs the final source exactly.
