# SP-09 numerical qualification and batch experiment — 2026-12-31

Owner task: complete SP-09, including independent pricing/IV qualification and
profiling an owned workload. Implementing agent owns the native/quant-pricing
slice under task authority. Financial/release signoff, settlement-model policy
and CI stabilization remain separate; preserve all existing stabilization edits.
Baseline: e1c3659b6ddcd5931f87990c25952732548b50a4.

Before fusion, retain an independent corpus generated with mpmath 1.3.0 at 80
and 110 decimal digits, with Greeks from automatic numerical differentiation
of the high-precision price (not copied Greek formulas), and an independent
bracketed IV inverse for identifiable premiums. Include dividend/negative rates,
call/put, moneyness, scale, short/long maturity, low/high volatility and tails.
Cross-check selected cases with discounted payoff quadrature. JSON expected
values run in ordinary CI without adding dependencies. Never generate expected
values with Gambit or its vendored LetsBeRational solver. Price absolute tolerance
2e-12*max(S,K,1), relative 2e-10; Greek absolute 2e-11*max(S,K,1), relative 2e-9;
independent IV 2e-8 absolute/relative for well-conditioned cases. Explicitly
characterize inverse non-identifiability near discounted intrinsic/upper bounds;
use premium residual rather than demand recovery of unidentifiable volatility.

Qualified domain: European continuous-yield model, finite S,K,t,sigma > 0,
finite r,q and representable positive discount/forward factors. Expiry, zero
volatility, negative/invalid inputs and overflow-scale terms are independently
characterized and explicitly rejected by the new all-Greeks batch endpoint.
Existing scalar/vector signatures and numerical algorithms remain unchanged
unless qualification proves a correction necessary; record any correction and
its historical impact before adoption. Options stay experimental: settlement,
exercise/assignment, calendars and owner/platform approval are not inferred.

Profile bundled spx_options.csv.gz, using the supplied umid and strictly positive
iv, strike/type from symbol, and Actual/365 times from timestamp to date-only
expiry at midnight, only as an explicit workload convention. Declare fixed r=.03,
q=.01; report every exclusion. No fetched market data, invented production expiry
policy, or live trading. Complete workload includes broadcast/snapshot/validation,
all six outputs and delta/gamma/vega exposure aggregation. Inputs/CSV preparation
are outside the timer. Profile separately from ordinary timing.

Compare original API calls (including scalar-only vega), an otherwise-identical
native unfused batch invoking all six existing functions, and the fused kernel.
Only common intermediates are shared; preserve IEEE math and existing Greek
units (theta/day, vega/rho per percentage point). No fast-math, IV fusion or
language-version increase. Caller arrays must never alias native work buffers;
validate snapshots/shapes/domain while holding the GIL, release only for numeric
work, allocate detached NumPy-owned outputs, and restore GIL before errors/cleanup.

Adopt if complete fused vs native-unfused owned chain median wall improves >=20%,
all outputs meet independent corpus and unfused tolerances, and CPU improves.
Memory regression <=10% or 8 MiB (larger wins); small/scalar controls <=0.2 ms
absolute regression. Include full chain, 32-row, scalar/broadcast, strided and
large repeated-chain controls; ten alternating fresh-process pairs/case.
Report original-API vs batch separately from fusion-only gains.

Bound each worker 30 seconds/512 MiB, campaign 300 seconds, build/focused runs
120 seconds each; full gate 10 minutes. One main campaign and at most one justified
confirmation; at most three substantively different candidates. Stop on criteria,
proved rejection or resource ceiling. No selective sample replacement/tuning.

Validate shape/type/domain/empty/strided/broadcast/scalar cases, parity and
independent Greek differences, put-call parity/bounds/monotonicity, inverse
conditioning and errors, thread/input ownership, partial allocation failures
and bounded sanitizer malformed-input probes. Run Python 3.10–3.12 focused
checks, native warnings, full local quality/component and wheel/sdist gates.
Retain source identities, logs, compact observations and commands; binaries,
environments and generated large inputs remain outside Git.

Qualification strengthening after corpus inspection: retain the original rubric
and additionally scale final independent acceptance by units, using M=max(S,K):
price absolute 2e-12*M / relative 2e-10; delta absolute 2e-12 / relative 2e-10;
gamma absolute 2e-11/M / relative 2e-9; theta/vega/rho absolute 2e-11*M /
relative 2e-9. Require 2e-7 relative accuracy for positive tiny premiums above
1e-250 and below M*1e-7. Original and final implementations pass these stronger
checks. The measured adoption threshold is unchanged.
