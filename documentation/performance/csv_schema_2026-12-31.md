# SP-08: CSV row scratch and schema conversion — 2026-12-31

**Implemented and retained locally.** Complete reads of the bundled 47,931-row,
ten-column options CSV improve **11.18%** in the primary campaign and **9.99%**
in confirmation; compressed ZIP improves **8.02% / 7.94%**. C++ allocation calls
fall from **48,108 to 175** for the same complete native parse. Output dtype,
shape and bytes agree exactly with the original reader throughout both campaigns.
The existing CI stabilization work and release findings remain separate.

## Implementation

The reader allocates one selected-field pointer vector per read, reserves the
validated schema's width, and clears/reuses it for every row. Pointers borrow
only the current row buffer and are consumed before the next read/refill.
The tokenizer uses the line reader's known byte length and stops at the last
selected field, avoiding a separate whole-row `strlen`. Embedded NUL bytes still
terminate parsing at the first NUL, preserving the original byte/prefix behavior.
Missing selected fields, extra unselected columns and empty trailing fields keep
their previous behavior.

Validated dtypes resolve to conversion callbacks once per read. Numeric callbacks
call the **unchanged** parsers; string callbacks keep the existing zero padding
and truncation. Column capacity growth, byte/row/schema limits, exception/GIL
boundaries, pending-result swap, and NumPy allocation/ownership remain unchanged.
Scratch/conversion metadata is O(selected columns), local to each read, including
concurrent reads. Returned buffers and staging capacity still scale with rows.
No native ring, options pricing, dependency or CI setting changes are included.

The instrumented original full CSV spends 7.26 ms in tokenization, 12.66 ms in
append/conversion/growth and 4.13 ms in line reading during a 29.70 ms complete
call. The ZIP diagnostic gives 3.26 / 5.01 / 4.99 ms during 16.18 ms. Per-row
clock overhead perturbs these figures; they are attribution diagnostics, not
speed measurements. NumPy materialization takes 0.62 / 0.31 ms, about 2% of the
instrumented full calls, so buffer transfer/direct output was not attempted.
[Diagnostic logs](csv_schema_2026-12-31/profile-full-csv.log),
[ZIP log](csv_schema_2026-12-31/profile-full-zip.log),
[diagnostic generator](csv_schema_2026-12-31/diagnostics.py).

## Workload, comparison and adoption

The [predeclared plan](csv_schema_2026-12-31/verification.md) starts at
`3ac11aecbb3d155e352af63fd44a526328b910aa`, with the owner's existing dirty
stabilization files preserved. The implementing agent is assigned the native/data
implementation under the explicit SP-08 request; independent review remains open.

The owned fixture is the repository's `examples/notebooks/data/spx_options.csv.gz`:
4,418,065 decompressed bytes, 47,931 data rows. Inflation and deterministic ZIP
creation happen outside timing. The complete schema is
`S19,S32,f8,f8,f8,f8,i8,f8,f8,f8`. Controls select three columns, one timestamp
column, 32 rows, or two columns preceding an 8 KiB unselected tail in 4,096 rows.
This is a bundled data-loading workload, not representative production qualification.
[Dataset/source identities](csv_schema_2026-12-31/identity.json).

Original and candidate are the actual two `_io` translation units, built as isolated
extensions using identical C++11 / `-O3` flags, Python 3.10.20, NumPy 2.2.6,
Apple Clang 17 and libzip 1.11.4 on arm64 macOS 15.5. Python boundary/header sources
are identical. No pure-native prototype substitutes for the extension. The final
setuptools-built wheel is separately checked below.

Five alternating fresh-process screening pairs compare each source change
independently; 100 workers cover full CSV/ZIP, one column and the long-tail control.
Full CSV/ZIP wall changes are scratch **3.96% / 3.62%**, known length
**0.31% / 0.94%**, schema **−0.10% / 0.64%**, combined **9.22% / 7.63%**.
Individual schema/length figures are close to noise; only the combined endpoint
is adopted from complete measurements. The allocation counter excludes Python,
NumPy and libzip's C allocations and is a separate untimed diagnostic:
**48,108 → 175 C++ new calls**, requested bytes **21,210,237 → 15,074,053**,
with **5,512,065 identical output bytes**.
[Screening](csv_schema_2026-12-31/screening/summary.json),
[allocation counts](csv_schema_2026-12-31/allocation-counts.json).

The primary campaign uses ten alternating fresh-process pairs for eight cases:
160 workers, 9.58 seconds. Every complete timer includes file opening, plain read
or ZIP decompression, tokenization, conversion, buffer growth, and NumPy
materialization. Imports/fixture preparation and output hashing stay outside.
Filesystem cache is warm. Wall/CPU figures below are medians in milliseconds per
complete call; RSS is whole-process high-water, not incremental parser memory.
All workers stay within 30 seconds/512 MiB sampled RSS and each campaign within
300 seconds. No failed workers are omitted or selectively replaced.

| Case | Primary wall before → after, ms | Wall improvement | CPU before → after, ms | Peak RSS before → after, MiB | Confirmation wall improvement |
|---|---:|---:|---:|---:|---:|
| Full CSV | 10.4165 → 9.2523 | 11.18% | 10.4170 → 9.2515 | 38.047 → 38.062 | 9.99% |
| Full ZIP | 13.8777 → 12.7650 | 8.02% | 13.8780 → 12.7645 | 38.156 → 38.172 | 7.94% |
| Sparse CSV | 5.8095 → 4.9708 | 14.44% | 5.8090 → 4.9700 | 33.250 → 33.266 | 13.87% |
| Sparse ZIP | 9.3243 → 8.5307 | 8.51% | 9.3240 → 8.5305 | 33.359 → 33.375 | 9.54% |
| One column CSV | 3.4899 → 2.7620 | 20.86% | 3.4890 → 2.7620 | 31.562 → 31.578 | 21.49% |
| Small CSV | 0.0394 → 0.0383 | 2.70% | 0.0390 → 0.0380 | 28.359 → 28.359 | 3.25% |
| Small ZIP | 0.1389 → 0.1413 | -1.72% | 0.1380 → 0.1405 | 28.375 → 28.391 | -0.54% |
| Long unselected tail | 10.8121 → 10.2344 | 5.34% | 10.8120 → 10.2355 | 28.391 → 28.406 | 4.85% |

Exact CPU observations are authoritative in the linked JSON; table rounding does
not create additional precision. The primary meets the declared 10% full-CSV
adoption target; all regression/RSS controls pass. Confirmation is **strictly
below** that target at 9.99%, so a repeatable minimum 10% gain is not established.
The retained interpretation is about 10% on full CSV and 8% on ZIP, with larger
sparse-selection gains. No tail-latency, cold-disk or general capacity claim is made.

Wheel verification exposed a benchmark loader name collision with Python's builtin
`_io`. The qualified loader name fixes subsequent lazy imports; module loading
is outside the timer, and it does not change parsed results. The primary and
screening used the old loader. One bounded confirmation with the corrected
loader repeats **all eight cases**, 160 workers in 9.57 seconds. Both campaigns
remain retained; there is no further tuning to chase the threshold.

[Primary summary](csv_schema_2026-12-31/campaign/summary.json),
[confirmation summary](csv_schema_2026-12-31/confirmation/summary.json),
[primary observations](csv_schema_2026-12-31/campaign/rows.json.gz),
[confirmation observations](csv_schema_2026-12-31/confirmation/rows.json.gz).
Each directory also retains losslessly archived raw worker logs and complete
compiler/source/binary/fixture identities. The
[original source](csv_schema_2026-12-31/original-csv_reader.cpp.txt),
[implementation patch](csv_schema_2026-12-31/implementation.patch.gz),
[independent variants](csv_schema_2026-12-31/variants.py) and
[harness](csv_schema_2026-12-31/benchmark.py) reproduce the experiment.

## Correctness and artifacts

- Twenty new acceptance cases cover every dtype/converter, signed extrema,
  NaN and legacy numeric behavior, exact padding/truncation/non-UTF8 bytes,
  sparse schemas wider than sixteen fields, buffer refill boundaries, embedded
  NULs, CRLF/LF/unterminated EOF, missing/empty fields and concurrent mixed schemas.
  Existing input/output/row/schema budgets and error/retry tests remain in force.
- **96 focused tests pass on each of Python 3.10, 3.11 and 3.12 on macOS.**
  Each run includes standalone ASan/UBSan seed replay, C++ failure injection
  across narrow and wide CSV/ZIP schemas and all vector-growth points, and the
  existing **425 NumPy allocation failures**. C++ failures now also prove that
  an existing caller-owned result remains untouched at every injected failure.
- The fuzz target adds a sparse mixed schema and equal-column-row checks; two
  mixed/NUL seeds increase the seed set from twelve to fourteen. Linux amd64
  Clang 21 ASan/UBSan/libFuzzer campaigns with **LeakSanitizer enabled** complete
  **10,000 CSV + 10,000 ZIP executions**, seed 20260911, 25-second/512-MiB bounds.
  No sanitizer finding; peak reported RSS **422 / 410 MiB**, respectively.
  [CSV campaign](csv_schema_2026-12-31/linux-fuzz-csv/fuzz.log.gz),
  [ZIP campaign](csv_schema_2026-12-31/linux-fuzz-zip/fuzz.log.gz). The system macOS
  Clang lacks the fuzzer runtime, so coverage-guided campaigns run in disposable
  Linux containers; macOS seed replay still passes.
- The final full local suite passes **2,472 tests, 26 optional PyArrow tests
  skipped, 86% coverage**. Coverage floors, Ruff, mypy, native warnings,
  notebook cleanliness, strict Sphinx, lock consistency and all **10/10 financial
  mutations** pass. Python 3.12 runs documentation to respect the existing local
  tooling support guard. These are component checks, not a claim that hosted
  stabilization or the audit/release gates have passed.
- Wheel/sdist build without isolation against the existing environment; Twine and
  artifact inventory pass. The wheel passes the same **96 focused tests** and
  all eight exact campaign-output comparisons. An independent Python CSV/NumPy
  oracle verifies all 47,931 rows and ten columns (exact integers/strings;
  `rtol=1e-6, atol=1e-8` for independent float parsing, since legacy decimal
  accumulation is unchanged). Sdist parser source matches the checkout.
  [Wheel verification](csv_schema_2026-12-31/wheel-verification.json).

Initial full testing found three seed-count fixture assertions still expecting
twelve seeds. Those assertions were updated to fourteen; the final full run
above passes. Retained compressed logs and
[manifest](csv_schema_2026-12-31/manifest.json) bind the final evidence. Binaries,
environments, generated datasets and package archives remain outside Git in the
disposable `gambit-evidence/sp08-csv-schema-2026-12-31` directory.

## Reproduction and remaining boundaries

```sh
python documentation/performance/csv_schema_2026-12-31/benchmark.py prepare --output /tmp/sp08-fixtures
python documentation/performance/csv_schema_2026-12-31/variants.py /tmp/sp08-variants
python documentation/performance/csv_schema_2026-12-31/benchmark.py build --source documentation/performance/csv_schema_2026-12-31/original-csv_reader.cpp.txt --output /tmp/sp08-before
python documentation/performance/csv_schema_2026-12-31/benchmark.py build --source src/gambit/cpp/io/csv_reader.cpp --output /tmp/sp08-after
python documentation/performance/csv_schema_2026-12-31/benchmark.py campaign --output /tmp/sp08-results --fixtures /tmp/sp08-fixtures --variants before=/tmp/sp08-before combined=/tmp/sp08-after
python -m pytest tests/test_csv_schema_reuse.py tests/test_native_io_hardening.py tests/test_native_fuzz_runner.py
```

The user explicitly deferred CI stabilization and subsequently requested pushing
SP-08 to GitHub. The push includes this implementation, tests and evidence;
the existing stabilization edits remain uncommitted. Native tick crashes,
audit/support-policy reconciliation, same-commit platform CI, independent
security/release review and production approval remain open. Bounded ZIP fuzz
success does not resolve the retained
long-campaign ZIP resource finding or qualify arbitrary untrusted archives.
SP-09 still depends on P1.4 numerical qualification and an owned options workload.
