# SP-09: qualified European option price/Greek batches — 2026-12-31

**Implemented and retained locally.** The final guarded batch reduces complete
owned-chain price/Greek calculation plus six exposure aggregates by **46.90%**
against an equivalent native unfused batch and **85.27%** against the unchanged
individual APIs. Peak process RSS is unchanged on the full and large chains.
The P1.4 **numerical engineering subtask** and owned-workload profiling prerequisite
are complete within the declared domain. Settlement/lifecycle policy, independent
financial review, hosted platform qualification and release approval remain open;
options remain experimental. CI stabilization remains deferred.

## Independent numerical qualification first

Baseline: `e1c3659b6ddcd5931f87990c25952732548b50a4`. Before implementing fusion,
the original extension passed 36 independently generated price/Greek cases and
26 identifiable IV inverses. No existing pricing, Greek or IV algorithm needed
correction. The old scalar/vector signatures, including scalar-only vega and
theta's legacy keyword, are unchanged. The new endpoint is opt-in and additive;
it does not rewrite or relabel historical results.

The [reference generator](options_batch_2026-12-31/reference.py) runs with pinned
`mpmath==1.3.0` in a disposable environment, with no project dependency change.
At **80 and 110 decimal digits** it independently evaluates the discounted
European lognormal payoff formula; Greeks are **numerical derivatives of that
high-precision price**, not copies of Gambit's analytic Greek functions.
Both precisions agree to the retained 65-digit comparison. Eight selected
call/put prices additionally agree with direct integration of the discounted
terminal payoff at 70 digits. The normal integral is defined in
[NIST DLMF](https://dlmf.nist.gov/7.2.E2); arbitrary-precision differentiation uses
[mpmath](https://mpmath.org/doc/current/calculus/differentiation.html).
QuantLib's [European-option tests](https://raw.githubusercontent.com/lballabio/QuantLib/master/test-suite/europeanoption.cpp)
provide an external example of separate price/Greek/IV and conditioning checks;
no QuantLib expected values or implementation code are copied.

The corpus covers calls/puts, nonzero dividend yields, negative rates/yields,
spot/strike scale from 1e-6 through 1.2e8, maturity from 1e-8 through 30 years,
volatility from 1e-8 through 4, near-ATM, deep ITM/OTM and small premiums.
This is finite engineering evidence, not a proof over every positive binary64 input.
Normal continuous-yield European assumptions are explicit; American exercise,
discrete cash dividends and production settlement are outside this qualification.

Let M=max(S,K). Final independent acceptance strengthens the original plan with
dimensionally scaled tolerances (absolute plus relative):

| Quantity | Absolute tolerance | Relative tolerance |
|---|---:|---:|
| Price | 2e-12 × M | 2e-10 |
| Delta | 2e-12 | 2e-10 |
| Gamma | 2e-11 / M | 2e-9 |
| Theta, vega, rho | 2e-11 × M | 2e-9 |
| Identifiable IV | 2e-8 | 2e-8 |

Positive premiums between 1e-250 and M×1e-7 additionally require 2e-7 relative
accuracy, rather than being accepted solely by a monetary absolute floor.
Both the original and final implementations pass. Put-call parity, no-arbitrage
bounds, monotonicity, independent finite price differences and vectorized inverse
broadcasting are separate regression controls. Theta is per calendar day/365;
vega and rho are per percentage point.

The independent IV oracle uses a 240-step bracketed bisection of the high-precision
price for the **actual binary64 premium**. It does not call Gambit or the vendored
Let's Be Rational solver. Recoverability requires an interior premium and a
vega/rounding conditioning bound; ten cases are explicitly non-identifiable.
No volatility-recovery claim is made when price rounding has erased time value.
Exactly intrinsic ATM premium maps to zero IV in the existing API; expiry and
out-of-bound/nonfinite premiums are characterized separately.
[Retained corpus](options_batch_2026-12-31/reference.json),
[original observations](options_batch_2026-12-31/qualification-before.json),
[predeclared plan and strengthening](options_batch_2026-12-31/verification.md).

## Endpoint, domain and ownership

`gambit.black_scholes_greeks(call, S, K, t, r, sigma, q=0.0)` returns a dictionary
with `price`, `delta`, `gamma`, `theta`, `vega`, and `rho`. Its six independent
NumPy-owned, C-contiguous float64 arrays have the NumPy broadcast shape; all-scalar
input gives zero-dimensional arrays, and empty batches are valid. Boolean flags
and real integer/float inputs are accepted; strings, object/complex arrays and
boolean numeric terms are rejected. S/K/t/sigma must be strictly positive and
finite; r/q finite, including negative rates/yields.

All seven broadcast inputs are detached before numeric work; shape/type/domain
admission and output allocation happen with the GIL held. The native loop shares
root time, d1/d2, discounts, density and two normal probabilities and releases the
GIL. It never touches caller buffers or Python objects. GIL restoration precedes
error translation and cleanup. Results never alias inputs or each other; callers
must synchronize concurrent mutation during snapshot capture.

Expiry and zero volatility are rejected by the all-Greeks batch, since the
existence of a price limit does not establish all derivatives. Existing APIs keep
their legacy boundary behavior. Finite parameters can still overflow/underflow
intermediates: variance, total deviation, d1/d2, discounts and discounted terms
must be representable, and all six outputs finite. The batch fails atomically
with `ValueError` otherwise. Ordinary negligible tail underflow to zero remains
possible; this is not arbitrary-precision arithmetic.

The first candidate checked final outputs but missed finite-looking results
after an intermediate overflow. Final guard regressions cover overflowing variance,
underflowing deviation/discounts and an overflowing spot/strike ratio. The final
candidate rejects these cases. This motivated the one allowed confirmation;
neither original algorithms nor feature maturity changed.
[API guide](../../documentation/source/options_pricing.rst),
[minimal source patch](options_batch_2026-12-31/implementation.patch.gz).

## Owned profile and complete workload

The input is the repository's `examples/notebooks/data/spx_options.csv.gz`.
Of 47,931 rows, **47,812** have valid positive IV; **119 zero-IV rows** are
explicitly excluded. Spot uses supplied `umid`, strike/type use the symbol,
volatility uses supplied `iv`. Date-only expiry is mapped to midnight against
the naive row timestamp under Actual/365 solely as an explicit workload
convention; r=.03 and q=.01 are declared model inputs. This is not an approved
production expiry clock, exchange calendar or market-IV provenance claim.
[Fixture identity/exclusions](options_batch_2026-12-31/fixture-identity.json).

The original API cProfile run takes 35.90 ms including instrumentation, with
47,812 scalar vega calls inside a roughly 22 ms fromiter path, plus separate
price/Greek native traversals. Instrumentation is separate from ordinary timing.
This establishes material work on the owned chain before optimization.
[Original profile](options_batch_2026-12-31/profile-before.log.gz).

Actual `_options` extensions compile the same project and vendored sources with
C++11, `-O3`, Apple Clang 17, CPython 3.10.20, NumPy 2.2.6 and pybind11 3.1.0 on
arm64 macOS 15.5. No fast-math, compiler-language, dependency or IV solver change.
Three comparisons distinguish Python/batch overhead from arithmetic fusion:

- Original API: separate vectorized price/delta/gamma/theta/rho calls, plus the
  actual scalar-only vega API traversed with fromiter.
- Native unfused control: the same new Python broadcast/snapshot/basic-validation,
  allocation, GIL and result path, invoking the six unchanged scalar functions.
- Final fused: shared intermediates plus the additional representability guard.
  The unfused measurement control does not receive the fused guard, so it does
  less admission work on these valid fixture inputs; this favors the control.

Each complete timer includes the endpoint(s), required conversions/snapshots,
validation, six output allocations and six signed quantity-weighted exposure
aggregations. CSV parsing, fixture construction, imports and parity/hash export
are outside. Quantity is a deterministic repeating integer-lot sequence with
multiplier 100; no execution or settlement is simulated. A large control repeats
the chain four times, strided inputs select every second row, broadcasting uses
a 32×16 spot/strike grid, small uses 32 rows, and scalar/empty controls retain
their actual setup costs.

The primary initial-candidate campaign has 210 workers in 15.84 seconds and
measures 50.30% native-unfused improvement. After the domain guard correction,
one confirmation repeats **all seven cases**, ten alternating fresh-process pairs
per three variants, **210 workers**. No rows are discarded or selectively replaced.
Every worker stays below 30 seconds/512 MiB sampled RSS and each campaign below
300 seconds. This is local first-call/warm-filesystem engineering evidence,
without dedicated-core, cold-disk, tail-latency or production capacity claims.

Final confirmation medians: wall and CPU in milliseconds, RSS as whole-process
high-water through post-timer verification, not incremental kernel allocation.

| Case | Original APIs wall | Native unfused wall → fused | Fusion improvement | Unfused CPU → fused | Peak RSS unfused → fused, MiB |
|---|---:|---:|---:|---:|---:|
| Owned chain | 13.1885 | 3.6578 → 1.9422 | 46.90% | 3.6570 → 1.9420 | 38.016 → 38.016 |
| Four chains | 52.2337 | 15.0294 → 7.9248 | 47.27% | 15.0290 → 7.9250 | 64.312 → 64.312 |
| Strided | 6.9486 | 1.9502 → 1.0566 | 45.82% | 1.9505 → 1.0560 | 34.672 → 34.672 |
| Broadcast 32×16 | 0.2533 | 0.1511 → 0.1324 | 12.39% | 0.1505 → 0.1315 | 31.875 → 31.875 |
| Small (32) | 0.1174 | 0.1070 → 0.1094 | -2.30% | 0.1070 → 0.1095 | 31.656 → 31.812 |
| Scalar | 0.0991 | 0.0968 → 0.0979 | -1.21% | 0.0970 → 0.0975 | 31.812 → 31.812 |
| Empty | 0.0936 | 0.0929 → 0.0943 | -1.50% | 0.0925 → 0.0940 | 31.781 → 31.781 |

The final full-chain wall reduction **46.90%** exceeds the declared 20% adoption
threshold, CPU improves, RSS stays flat and all small/scalar/empty controls meet
the 0.2 ms absolute tolerance. Large and strided gains remain about 47% and 46%.
All six outputs match unchanged individual APIs under the declared tolerances.
Maximum observed owned-campaign differences are 1.14e-12 price, zero delta/vega,
8.68e-19 gamma, 6.67e-16 theta and 5.69e-14 rho. No bitwise-identity claim is made
for reordered floating-point products.
[Final summary](options_batch_2026-12-31/confirmation/summary.json),
[final observations](options_batch_2026-12-31/confirmation/rows.json.gz),
[initial summary](options_batch_2026-12-31/campaign/summary.json).
Both directories retain lossless raw worker archives and complete source/compiler/
binary identities. [Unfused-control generator](options_batch_2026-12-31/unfused.py)
and [harness](options_batch_2026-12-31/benchmark.py) reproduce the comparison.

## Validation and completion boundary

- **144 focused tests pass on each of Python 3.10, 3.11 and 3.12 on macOS**:
  independent prices/Greeks/IV, units, tails, boundaries, malformed arguments,
  scalar/empty/broadcast/strided/Fortran/endian inputs, retry, result ownership
  and concurrent calls/thread progress.
- **45 NumPy allocation failures** cover every observed snapshot/output allocation
  in empty, array and scalar-broadcast paths (13/13/19 allocations), with zero
  retained buffers or policies. Domain rejection unwinds all snapshots too.
- Final **Linux amd64 binding ASan/UBSan runs pass 140 tests** against an isolated
  actual options module and NumPy 2.5.2; four general public-API tests are covered
  separately on macOS. Python LSan is disabled for ambient interpreter caches;
  explicit data-handler accounting verifies input/output cleanup. A standalone
  native probe passes **20,000 seeded call/put cases × six outputs** under
  ASan/UBSan on macOS and Linux, **with LeakSanitizer enabled on Linux**.
  These deterministic numeric/malformed-input checks are not coverage-guided fuzzing.
- The full local suite passes **2,612 tests, 26 optional PyArrow skips, 86%
  coverage**. Coverage floors, Ruff, mypy, native warnings, notebook cleanliness,
  strict Sphinx, lock consistency and 10/10 financial mutation checks pass.
  Documentation uses the existing Python 3.12 tooling environment; no stabilization
  dependency/support edits are included.
- The final wheel/sdist pass Twine and inventory checks. Wheel-focused tests,
  the independent corpus, all seven complete workload controls and root export
  pass; sdist option sources match the final checkout. The source build is
  local/no-isolation evidence, not the production release matrix.

All evidence/source checksums are retained in
[manifest](options_batch_2026-12-31/manifest.json). Disposable binaries, datasets,
environments and package archives stay outside Git under
`gambit-evidence/sp09-options-batch-2026-12-31/`. Existing stabilization files are
preserved byte for byte. The owner subsequently requested committing and pushing
SP-09 implementation and evidence to GitHub; automatic checks on that head remain
separate from this local qualification. No stabilization correction, merge,
release or production promotion is part of this slice.

Reproduce in an environment with the declared native build dependencies:

```sh
python documentation/performance/options_batch_2026-12-31/benchmark.py prepare --output /tmp/sp09-input
python documentation/performance/options_batch_2026-12-31/unfused.py --source src/gambit/cpp/options --output /tmp/sp09-unfused-source
python documentation/performance/options_batch_2026-12-31/benchmark.py build --source /tmp/sp09-unfused-source --output /tmp/sp09-unfused
python documentation/performance/options_batch_2026-12-31/benchmark.py build --source src/gambit/cpp/options --output /tmp/sp09-fused
python documentation/performance/options_batch_2026-12-31/benchmark.py campaign --fixtures /tmp/sp09-input --output /tmp/sp09-results --variants unfused=/tmp/sp09-unfused:batch fused=/tmp/sp09-fused:batch
python -m pytest tests/test_option_numerical_qualification.py tests/test_option_batch.py tests/test_public_api.py
```

The default remains experimental until its independent financial/lifecycle,
supported-platform and release gates pass. Existing native tick crashes, audit/
support-policy reconciliation and ZIP resource findings are not cleared here.
