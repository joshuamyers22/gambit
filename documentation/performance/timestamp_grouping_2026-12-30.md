# SP-01: one-pass timestamp grouping — 2026-12-30

Implemented locally and retained after correctness, failure, resource and
complete-admission checks. A 1,024-fill admission fell from **483.143 to 29.379
ms** (93.92% less wall time, 16.45× throughput at this boundary). This is an
`Account.add_trades` result on the declared synthetic workload, not a complete
backtest speedup or a production qualification.

## Change and invariants

`src/gambit/contract_pnl.py` now consumes consecutive timestamp groups with
`itertools.groupby` instead of scanning every fill for each unique timestamp.
`Account.add_trades` already supplies stable timestamp order, including when its
public input is unsorted or symbols are interleaved. Grouping visits each trade
once and materializes only the current group. Existing NumPy unique timestamps
remain the ledger keys, preserving their common datetime unit; equal mixed-unit
`datetime64` scalars cannot safely be grouped using their raw dictionary hashes.

Chronology validation, timestamp normalization, FIFO kernel, arithmetic order,
cost accumulation, cache invalidation and account rollback snapshots are
unchanged. The entire admission path still contains sorting, validation, FIFO,
valuation and snapshots; this does not assert that every operation is O(n).
SP-02 remains separate.

## Experiment and provenance

The [verification record](timestamp_grouping_2026-12-30/verification.md) declared
the rubric and resource bounds before implementation, following the production
project template's verification loop and Python engineering guide. Starting
revision `9c550bd` on `production-io-admission` had existing uncommitted work.
The baseline is the actual pre-change checkout, rather than a clean HEAD that
would omit that work. Only `ContractPNL` differs between measured variants.

- macOS 15.5 ARM64; CPython 3.10.20; NumPy 2.2.6; Polars 1.44.1.
- Before source SHA-256:
  `5b89e858863fa27dd5e73f22d23793cf75172c312ac7719859300d2bcd72c58b`.
- After source SHA-256:
  `a0c91603e980540fe1d52422823eee158442ceb8dd976029bce57f5579d7af9f`.
- [Plan/environment/source identities](timestamp_grouping_2026-12-30/plan.json),
  [all main results](timestamp_grouping_2026-12-30/results.json),
  [harness](timestamp_grouping_2026-12-30/benchmark.py), and
  [implementation patch](timestamp_grouping_2026-12-30/implementation.patch).
- Frozen modules, per-worker logs, profiles and original gate logs also remain
  in `/Users/jkm0607/Projects/gambit-evidence/sp01-timestamp-grouping-2026-12-30/`.
  Reverse the implementation patch in an isolated copy to reconstruct the
  baseline; verify its hash before using the harness.

Each fresh worker performs three repetitions with fresh accounts, one contract,
a nanosecond grid spaced by one second, alternating +1/−1 fills at constant
100, zero costs and starting equity 1,000,000. Setup precedes timing. Bulk timing
covers the complete `Account.add_trades(trades)` call; streamed timing covers
the loop of single-fill admissions. CPU time uses the same boundary. Trade
count, position and equity are checked after every repetition. Four complete
exported frames are hashed after the final repetition, outside timing, to avoid
dataframe allocations influencing subsequent measurements.

The worker is the sampling unit: summarize its three repetitions by their
median, then report the median across fresh workers. Variant order alternates;
there are ten pairs at bulk 1,024 and five pairs at each other size. The main
campaign completed 84 sequential workers, including separate profile and AAPL
parity workers, in 46.30 seconds. Limits remained 60 seconds/512 MiB per worker
and 300 seconds per campaign. No watchdog failure occurred. The earlier
survey's aborted streamed-1,000 case remains aborted and was not retried.

## Complete admission time and CPU

All values below are milliseconds. Ranges are the minimum–maximum fresh-worker
medians, not percentiles or confidence intervals.

| Mode / fills | Before wall | After wall | Reduction | Before range | After range | Before CPU | After CPU |
|---|---:|---:|---:|---:|---:|---:|---:|
| Bulk / 128 | 10.750 | 3.618 | 66.34% | 10.702–11.094 | 3.552–3.652 | 10.748 | 3.620 |
| Bulk / 256 | 35.711 | 7.296 | 79.57% | 35.518–36.072 | 7.252–7.504 | 35.715 | 7.300 |
| Bulk / 512 | 128.721 | 14.679 | 88.60% | 128.100–129.797 | 14.357–14.983 | 128.713 | 14.680 |
| Bulk / 1,024 | 483.143 | 29.379 | 93.92% | 476.861–496.662 | 28.969–29.648 | 483.125 | 29.380 |
| Stream / 125 | 20.650 | 20.956 | −1.48% | 20.385–21.024 | 20.593–21.007 | 20.652 | 20.959 |
| Stream / 250 | 67.926 | 67.375 | 0.81% | 66.894–70.437 | 67.315–69.158 | 67.929 | 67.378 |
| Stream / 500 | 237.278 | 240.116 | −1.20% | 236.811–239.336 | 237.946–250.706 | 237.272 | 240.107 |

All ten paired bulk-1,024 reductions were 93.78–94.17%, exceeding the declared
20% minimum. Candidate bulk time approximately doubles when the fill count
doubles. The separate profile measured complete admission at 514.74 → 52.00 ms;
the original grouping comprehension alone consumed 462.89 ms. Profiled times
are excluded from the ordinary table.

## Memory

Values are MiB (2²⁰ bytes). Admission high-water RSS is measured before the final
exports and covers interpreter/import/setup plus all three repetitions. It is
not isolated per-call allocation or incremental retained ledger size. Worker
peak includes the later dataframe exports. Each cell shows before → after.

| Mode / fills | Median admission high-water RSS | Median whole-worker peak | Maximum whole-worker peak |
|---|---:|---:|---:|
| Bulk / 128 | 68.31 → 68.31 | 87.64 → 87.52 | 88.42 → 87.73 |
| Bulk / 256 | 68.98 → 68.97 | 89.41 → 89.38 | 89.58 → 89.62 |
| Bulk / 512 | 70.61 → 70.58 | 91.88 → 92.00 | 92.23 → 92.59 |
| Bulk / 1,024 | 73.62 → 73.68 | 96.52 → 96.38 | 96.62 → 96.98 |
| Stream / 125 | 84.19 → 84.11 | 103.38 → 103.31 | 103.47 → 103.50 |
| Stream / 250 | 132.39 → 132.41 | 152.19 → 151.98 | 152.31 → 152.67 |
| Stream / 500 | 324.34 → 324.56 | 345.00 → 345.36 | 346.81 → 345.84 |

There is no material memory reduction. Streamed snapshot growth remains SP-02's
problem. The data-export step explains why whole-worker peaks exceed the prior
survey's admission-only worker peaks; both measured variants use identical
export work. Admission high-water RSS remains comparable to that survey.

## Control follow-up and disposition

Streamed-500 pair 3 regressed 5.87% (236.81 → 250.71 ms); its CPU time also
rose. The record retains it without attributing a cause. A follow-up was
declared before further measurement: exactly ten balanced fresh pairs under the
same limits, with no source changes or selective replacement of original data.
See the [confirmation plan](timestamp_grouping_2026-12-30/control-plan.json) and
[all confirmation results](timestamp_grouping_2026-12-30/control-results.json).

The 20-worker confirmation completed in 18.21 seconds. Median streamed-500
wall time was **236.537 → 237.633 ms**, a **0.46% regression**; CPU time was
236.524 → 237.517 ms. All paired regressions were below 1.64%. Median admission
RSS was 324.47 → 324.44 MiB; whole-worker peak medians were 345.19 → 345.16 MiB.
Complete frames matched. The control passes the declared 5% median guardrail;
the original slow pair remains a documented variability observation. No streamed
speedup is claimed.

## Correctness and quality gates

`tests/test_accounting_oracle.py` adds ten parameterized cases alongside the
existing independent FIFO oracle. They cover mixed minute/second/millisecond/
microsecond/nanosecond fill timestamps on four grid units; stable repeated-time
execution; unsorted interleaved symbols; different multipliers; fees,
commissions and rebates; prefix-by-prefix positions/P&L; same-time subsequent
admissions; cache replacement; empty input; and chronology rejection.

Late failure injection occurs after one symbol's entire batch and a newly
registered symbol have been processed, and after an earlier timestamp of the
failing symbol. Runtime error, `KeyboardInterrupt`, and a finite mark that
overflows valuation restore lots, trade/net ledgers, flags, account caches,
registrations, date-indexed histories and trade history. Subsequent admission
proves the restored account remains usable.

The timestamp-read regression failed before the implementation: 1,088 reads for
32 fills and 4,224 for 64. Both pass the linear bounds of 128/256 reads after the
change. All other new behavioral tests already passed on the baseline.

| Evidence-changing pass | Outcome |
|---|---|
| Baseline behavioral and complexity regression | 10 passed; only the two complexity cases failed, as intended |
| Candidate focused financial/boundary suite | 176 passed |
| Frozen lock, full lint and typing | Passed; mypy checked 58 files |
| Full suite and coverage policy | 2,361 passed; total coverage 86%; policy passed |
| Financial mutation gate | All 10 mutants killed |
| Native warnings, Sphinx, source cleanliness, notebooks | Passed |
| Wheel/sdist build, Twine, artifact inventory | Passed after retrying the network-blocked isolated build |
| Main and confirmation frame parity | All four accounting exports matched for every measured worker pair |
| Bundled AAPL replay | All nine result frame hashes matched; 20 trades in each variant |
| Final diff/harness review | Whitespace and harness lint passed; no changes to measured production sources during either campaign |

The first `make check` passed every stage before its isolated build failed to
reach PyPI through the sandbox. An authorized network-enabled `make build`
then passed wheel/sdist creation, Twine and release-artifact verification. These
are separate recorded command outcomes, not a claim that the first invocation
exited successfully. Gate logs are retained as
[check log](timestamp_grouping_2026-12-30/make-check.log) and
[build log](timestamp_grouping_2026-12-30/make-build.log).

Exit: local rubric passed; retain SP-01 and stop. Only one implementation change
was needed, with one bounded control investigation. This host's evidence does
not replace CPython 3.10–3.12/Linux/macOS CI, independent financial review,
release approval, or workload-specific capacity qualification. No merge,
publication or production promotion is part of this result.
