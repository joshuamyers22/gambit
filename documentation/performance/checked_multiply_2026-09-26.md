# Checked monetary multiplication — 2026-09-26

**Experiment complete: reject both alternatives and retain the original native
implementation.** Replacing the variable-division overflow check did not produce
the required dense execution improvement. The best variant's paired median gains
were only 0.2–0.6%, with intervals including no improvement. Both alternatives also
exceeded the 1m dense peak-RSS guardrail. Six additional integer-boundary tests
are retained; native source, the active extension and release artifacts were never
replaced.

This evaluates the dense fill hypothesis from the
[native profile](native_loop_profile_2026-09-24.md), following the
[rejected state-cache variants](state_cache_optimization_2026-09-25.md).
The sampled division region was a hypothesis, not a prediction of recoverable
runtime. These measurements do not support adopting extra complexity.

## Candidates and correctness

1. **Compiler checked multiplication.** For Clang/GCC 5+, use
   `__builtin_mul_overflow` after rejecting either negative operand; retain the
   original division-based implementation as the portable fallback. ARM64 code
   uses `mul`, `smulh`, comparison with the low product's sign extension, and an
   overflow branch. The variable division disappears. The shared helper also
   serves terminal valuation, so both FIFO and market replay tests were run.
2. **Portable small-operands fast path.** If the unsigned OR of both operands is
   at most `INT32_MAX`, multiply directly; otherwise execute the original helper.
   Both operands are then nonnegative and at most `2^31−1`, so their product is
   strictly below `2^62`. Negative operands convert to large unsigned values and
   reach the original rejection path. ARM64 emits OR, right shift by 31 and a
   branch to ordinary multiplication; wider inputs retain the original division
   guard. This is C++11 code without a compiler intrinsic.

Both retain the exact exception text, negative-input rejection, zero behavior,
signed overflow detection, fee rounding and cash/position arithmetic. No input
validation, audit or failure-poisoning behavior was relaxed.

Each candidate passed **156 focused FIFO, market replay and parity tests**.
Six new FIFO cases use quantities 2, 3 and 3,037,000,500, at the largest affordable
signed-64-bit notional and the next overflowing price. They check exact successful
cash/equity and failure poisoning. The unchanged baseline passed those tests plus
the three latency-document contract tests: **159 passed**.

The actual helper text was also extracted and compiled in standalone C++11
harnesses with nonrecovering **UBSan**, warnings treated as errors, and Python
arbitrary-precision integers as the oracle. The builtin and forced portable
fallback each passed **1,238 cases**; the small-operands path passed **1,331 cases**,
adding its 31-bit threshold neighbors. Cases include negative operands, both
negative operands, zero, `INT64_MIN/MAX`, safe boundary products and overflow,
plus fixed-seed randomized pairs. The forced fallback was tested with local
Clang; this is not a claim of cross-compiler CI or full-extension sanitizer coverage.

## Dense execution screens

Four separate **30-pair alternating baseline/candidate screens** completed:
2m and 1m dense workloads for each implementation, **240 successful workers** in
total. Workers used fresh engines, 65,521-record chunks, rebalance interval 16 and
unchanged `acceptance-v1` timers. All paired input/result controls and workload
identities matched. Source/native identity was stable within each variant's
screen. The same baseline compiler commands and C++11 release flags were reused.

Positive reduction means faster; negative means slower. Percentile and peak-RSS
changes are candidate relative to that screen's baseline.

| Variant / workload | Paired median execution reduction | Bootstrap 95% interval | Execution p95 change | Maximum RSS change |
|---|---:|---:|---:|---:|
| Builtin / 2m dense | −1.19% | −2.91% to +1.30% | +4.49% | −3.62% |
| Builtin / 1m dense | −0.79% | −2.55% to +1.25% | −5.50% | **+11.00%** |
| Small operands / 2m dense | +0.57% | −1.64% to +1.91% | −0.23% | −1.56% |
| Small operands / 1m dense | +0.24% | −1.55% to +1.56% | **+5.85%** | **+10.80%** |

For 2m dense, execution p50 was 17.829 → 17.763 ms for the builtin and
17.831 → 17.755 ms for small operands. A ratio of these marginal medians is not
the median of paired ratios used for the decision. Exact p50/p95/max, full-harness
and resource distributions, and independently recomputed 10,000-resample paired
bootstrap intervals (seed 20260920) are in the
[audited decision](checked_multiply_2026-09-26/decision.json).

Neither candidate approaches the required 10% affected-path improvement with
uncertainty excluding zero. Both also have unexplained 1m peak-RSS increases
beyond 5%; small operands additionally exceeds the 1m execution p95 guardrail.
Empirical tail/RSS differences may include allocator or background-load effects;
their cause was not established. They are retained as observations, not explained
away or represented as proven causal regressions.

The host was the reference Apple M4, macOS 15.5/24F74, Python 3.10.20 and NumPy
2.2.6. No new quiet interval or CPU isolation was attested, and Docker containers
were not paused. These are development screens, not qualified tail estimates or
a promotion campaign.

## Disposition and evidence

Both variants stop at the dense gate. Sparse/prefix/chunk screens, independent
full-volume trace parity, full-extension ASan/UBSan, the full repository suite and
release CI were not run for these ineligible candidates. No sparse speedup,
production qualification or reused validation from an earlier binary is claimed.
Two variants suffice to reject this experiment; the three-variant limit is a
ceiling. Further work on this helper needs new evidence or a different workload.

Repository lint, documentation checks, local links, evidence-script lint and
whitespace checks passed. Before/after source and native digests match:

- Source: `f105edf624b52419ce35d1951f3554842b9f0168eb83cbb0c857812f1eeaca37`.
- Active extension: `9bb6074a0149a302edd4a1f8ab3063f3ae830b15418342738dcacfde450ffb39`.

The [manifest](checked_multiply_2026-09-26/manifest.json) identifies the
[raw archive](checked_multiply_2026-09-26/raw-evidence.tar.gz), all candidate
sources/build commands, disassembly, complete trial reports, arithmetic oracle
cases and logs. Per-file archive hashes were verified. Compiled artifacts remain
under `/Users/jkm0607/Projects/gambit-evidence/checked-multiply-2026-09-26`, with
their hashes recorded. The [retained test patch](checked_multiply_2026-09-26/retained-tests.patch)
is the only implementation-related workspace change from this experiment;
unrelated prior work is preserved.

The three recently profiled loop hypotheses have now been evaluated without a
new retainable native improvement. Before selecting another low-level rewrite,
profile an owned representative backtest's full execution path and identify a
material remaining cost. Existing LAT-09 statistical qualification, independent
review and quote-dependent production-data requirements remain open.
