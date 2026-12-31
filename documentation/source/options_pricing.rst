Experimental option pricing batches
====================================

``gambit.black_scholes_greeks`` calculates a European Black–Scholes–Merton
price and five Greeks in one call, sharing common intermediates. It accepts
scalar or array inputs and applies NumPy broadcasting::

   import numpy as np
   import gambit as pq

   result = pq.black_scholes_greeks(
       call=np.array([True, False]),
       S=100.0, K=np.array([95.0, 105.0]),
       t=0.5, r=0.03, sigma=0.2, q=0.01,
   )
   price = result["price"]
   delta = result["delta"]

The returned dictionary has keys ``price``, ``delta``, ``gamma``, ``theta``,
``vega`` and ``rho``. Each value is an independent NumPy-owned, C-contiguous
``float64`` array with the broadcast shape. Scalar inputs produce zero-dimensional
arrays; use ``float(result["price"])`` for a scalar price. Empty batches are valid.
Inputs and outputs do not share data buffers, and outputs do not share buffers
with each other. No result is published when allocation or validation fails.

``call`` must be boolean. ``S``, ``K``, ``t``, ``r``, ``sigma`` and optional
``q`` must be real numeric scalars or arrays. Integer and floating inputs are
converted to ``float64``; strings, object/complex arrays and boolean numeric
terms are rejected with ``TypeError``. Shapes that cannot broadcast raise
``ValueError``. ``S``, ``K``, ``t`` and ``sigma`` must be strictly positive and
finite; ``r`` and ``q`` may be negative but must be finite. The dividend yield
defaults to zero. Time is measured in years, and rates/volatility use decimal
fractions (``0.01`` means one percent).

The units match the existing individual functions:

* ``price`` is per underlying unit, before any contract multiplier.
* ``delta`` and ``gamma`` are first and second spot-price derivatives.
* ``theta`` is calendar-time decay per day, using 365 days per year.
* ``vega`` is the change per one percentage point of volatility.
* ``rho`` is the change per one percentage point of the interest rate.

Expiry, zero volatility and invalid/non-finite terms raise ``ValueError`` in
the batch endpoint. Although some price limits exist there, all five Greeks
need not be differentiable. Nonrepresentable intermediate/results also fail
the entire batch with ``ValueError``. Floating-point underflow of negligible
tails to zero is possible. Use moderate, representable model terms; this is
not an arbitrary-precision pricer.

The endpoint snapshots all seven broadcast inputs before releasing the GIL for
numeric work. Callers must synchronize concurrent writes while those snapshots
are being captured. Native work does not access the original input buffers;
the GIL is restored before translating errors or cleaning up Python objects.
Broadcast expansion, snapshots and six outputs consume additional memory.

Numerical qualification and scope
----------------------------------------

The retained independent corpus uses high-precision price differentiation,
payoff integration and a bracketed IV inverse for identifiable premiums.
Near the intrinsic/upper premium bounds, binary64 rounding can make IV
non-identifiable; a price round trip alone is not evidence of a unique IV.
Existing individual price, Greek and ``implied_vol`` signatures and algorithms
are unchanged, including scalar-only ``vega`` and their legacy behavior outside
the qualified domain. The stricter batch admission contract is additive.

Options remain experimental. Numerical engineering evidence does not establish
exercise, assignment, cash/physical settlement, production expiry clocks,
calendar conventions or independent financial/release approval. The model
assumes a European payoff with a continuous dividend yield, not American
exercise or discrete cash dividends. See the repository's
``documentation/performance/options_batch_2026-12-31.md`` for numerical
tolerances, workload assumptions, complete measurements and retained evidence.
