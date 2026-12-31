# SP-03: explicit bundled example input — 2026-12-30

Implemented locally and retained after loader, result-parity, quality and bounded
setup measurements. From repository root, median factory setup fell from
**81.623 to 13.234 ms** (**83.79% less wall time**). Median complete
factory-plus-run time fell from **127.210 to 58.490 ms**. This is input-discovery
savings; execution-engine acceleration is not claimed.

## Implementation

`examples/notebooks/build_example_strategy.py` resolves
`Path(__file__).resolve().parent / "data" / "AAPL.csv.gz"`, replacing recursive
discovery under the caller's working directory. If the intended path is absent
or is a directory, it raises `FileNotFoundError` with `errno.ENOENT`, a bundled-
input message and the full intended filename before reading data or building a
strategy. A misleading AAPL file in the working directory is never a fallback.

The existing two strategy parameters, input contents and dataframe/strategy
construction are unchanged. This helper is the sole factory definition; the
reporting and optimization notebooks import it. There is no paired factory
notebook or second generated definition to edit. Existing generated-cell markers
were preserved exactly, and all source-only notebooks pass cleanliness checks.
Other examples and the general `find_in_subdir` utility retain their behavior.

## Verification and provenance

The [predeclared verification record](example_input_2026-12-30/verification.md)
uses the production project template's bounded verification loop and Python
engineering guidance. Starting point: clean `production-io-admission` at
`c387de4`. Only the example helper changes runtime behavior; core Python/native
source remains unchanged.

- Before helper SHA-256:
  `653721427fed74c7648616ccdf360a8dc4f04232dedf3a0db8f03e411b302cf0`.
- After helper SHA-256:
  `3c559616311bd41b1c5a2a6e6483b506a15c67753fb1cc74fd67c07ea6de91dc`.
- Unchanged bundled AAPL SHA-256:
  `1df918ee9249a368cbe9efee095c114d0c6af31959e7e646094001ea3a870c54`.
- [Plan and environment/source identities](example_input_2026-12-30/plan.json),
  [all measurements and frame hashes](example_input_2026-12-30/results.json),
  [reproduction harness](example_input_2026-12-30/benchmark.py),
  [implementation patch](example_input_2026-12-30/implementation.patch),
  [baseline regression log](example_input_2026-12-30/baseline-regressions.log), and
  [full gate log](example_input_2026-12-30/make-check.log).
- Frozen helper sources and individual worker JSON/logs remain under
  `/Users/jkm0607/Projects/gambit-evidence/sp03-example-input-2026-12-30/`.
  Reverse the patch in an isolated source copy to reconstruct and hash-check
  the baseline.

Environment: macOS 15.5 ARM64, CPython 3.10.20, NumPy 2.2.6, Polars 1.44.1.
Both variants execute frozen helper contents with the helper's canonical
`__file__`, preserving the candidate's real sibling-data origin. The engine,
native extension, dependency environment, input bytes and parameters are shared.

## Measurement method

One factory call and one strategy run per fresh worker. Imports/module execution
precede timing; factory and engine wall/CPU times are measured separately.
Complete factory-plus-run time is summed per worker before summarization.
Nine complete IPC result frames are hashed after timing; trade counts reconcile
to the account. Data are not cold-cache qualified.

Ten alternating fresh-process pairs run from repository root; five pairs from
the notebook directory provide a small-tree control. Two additional parameter
pairs run once per variant, and one candidate worker runs from an unrelated
directory containing a misleading `AAPL.csv.gz`. Total: **35 sequential workers
in 8.88 seconds**, with no failures. Limits remained 60 seconds/512 MiB aggregate
RSS per worker and 300 seconds per campaign. No GC suppression, higher ceilings,
engine change or repeated unchanged-source campaign was used.

Recursive discovery depends on directory size. The root comparison includes the
current repository and local ignored build/environment directories; it is a
local checkout observation, not a universal startup-time guarantee. The notebook
control shows why the savings are small when the original search tree is small.

## Wall time and CPU

Milliseconds, medians across fresh workers. Ranges are observed min–max values,
not percentiles or confidence intervals.

| Working directory / phase | Before wall | After wall | Before range | After range | Before CPU | After CPU |
|---|---:|---:|---:|---:|---:|---:|
| Repository root / factory | 81.623 | 13.234 | 79.078–136.082 | 13.004–13.456 | 98.090 | 29.827 |
| Repository root / engine | 46.462 | 45.308 | 45.275–49.187 | 44.849–46.740 | 48.884 | 47.871 |
| Repository root / complete | 127.210 | 58.490 | 125.559–185.269 | 57.981–60.196 | 146.351 | 77.928 |
| Notebook directory / factory | 13.360 | 13.248 | 13.059–13.531 | 13.027–14.754 | 30.221 | 30.387 |
| Notebook directory / engine | 46.067 | 46.290 | 45.432–46.995 | 45.412–47.451 | 48.352 | 48.669 |
| Notebook directory / complete | 59.430 | 59.441 | 58.491–60.526 | 58.659–62.205 | 78.004 | 78.558 |

Root factory savings exceed the declared 20% minimum; all root pairs improve.
The notebook factory median improves 0.84%. Engine median changes are −2.48%
at root and +0.48% in the notebook control, within the 10% investigation
guardrail. The engine implementation is unchanged. One baseline root setup
outlier at 136.082 ms remains retained in the results and ranges.

## Memory

MiB (2²⁰ bytes), median high-water RSS and observed whole-worker maximum.
High-water values include interpreter/import/setup allocations, not isolated
phase allocation or retained dataframe size. Whole-worker peak includes untimed
IPC exports. Each cell is before → after.

| Working directory | After factory, median | After run, median | Whole-worker peak, median | Whole-worker peak, maximum |
|---|---:|---:|---:|---:|
| Repository root | 91.758 → 91.703 | 95.219 → 95.383 | 102.227 → 102.289 | 102.562 → 102.766 |
| Notebook directory | 91.766 → 91.797 | 95.250 → 95.609 | 102.281 → 102.422 | 102.719 → 103.781 |

Memory is comparable and passes the 10% median guardrail. No material memory
saving is claimed.

## Behavior and quality results

All nine complete result frame hashes match for every paired default worker
and both non-default parameter pairs. Default cases retain 20 trades;
`stop_pct=-0.003, ret_threshold=0.001` retains 16, and
`stop_pct=-0.001, ret_threshold=0.004` retains 26 in each variant. The unrelated-
directory candidate matches the root default frames exactly despite its shadow
file. Source/input/harness identities were unchanged throughout measurement.

Three new integration cases failed against the original helper and pass after
the change: foreign working directory with a misleading input and forbidden
recursive search, missing bundled input, and a directory at the intended file
path. The latter cases verify the exact errno, filename and message without
mutating the actual bundled input. The foreign-directory test compares all nine
frames and the expected trade count.

| Verification | Result |
|---|---|
| Baseline loader regressions | All three fail as expected |
| Candidate loader/golden/result tests | 25 passed |
| Explicit helper/harness/test lint | Passed |
| Full `make check` | **2,404 tests passed**, total coverage 86%, coverage policy passed |
| Financial mutation gate | **10/10 killed** |
| Lock/lint/types/native warnings | Passed; mypy checked 59 core files |
| Docs/source cleanliness/notebook cleanliness | Passed |
| Wheel/sdist/Twine/artifact inventory | Passed |
| Bounded fresh-process comparison | 35 workers completed; complete output parity and time/RSS guardrails passed |
| Input/markers/patch/final review | Bundled hash and markers unchanged; source identities, evidence links, reverse-patch reconstruction and whitespace verified |

Exit: **local rubric passed; retain SP-03 and stop**. No implementation correction
was needed. Supported-platform CI and existing independent financial/release
review remain separate; this example setup change does not promote Gambit's
production status or qualify execution performance.
