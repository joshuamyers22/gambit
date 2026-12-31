"""P1.4 numerical slice: independent references, units and inverse conditioning."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest

from gambit import _options

REFERENCE = Path(__file__).resolve().parents[1] / "documentation/performance/options_batch_2026-12-31/reference.json"
CORPUS = json.loads(REFERENCE.read_text())
CASES = CORPUS["cases"]
pytestmark = [pytest.mark.native, pytest.mark.acceptance]


def single_values(call, inputs):
    args = [inputs[k] for k in ("S", "K", "t", "r", "sigma", "q")]
    return {"price": _options.black_scholes_price(call, *args), "delta": _options.delta(call, *args),
            "gamma": _options.gamma(*args), "theta": _options.theta(call, *args),
            "vega": _options.vega(*args), "rho": _options.rho(call, *args)}


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_original_and_fused_values_against_independent_derivatives(case):
    x = case["inputs"]
    original = single_values(case["call"], x)
    fused = _options.black_scholes_greeks(case["call"], **x)
    scale = max(x["S"], x["K"])
    for name, value in case["expected"].items():
        if name == "price":
            atol, rtol = 2e-12 * scale, 2e-10
        elif name == "delta":
            atol, rtol = 2e-12, 2e-10
        elif name == "gamma":
            atol, rtol = 2e-11 / scale, 2e-9
        else:
            atol, rtol = 2e-11 * scale, 2e-9
        expected = float(value)
        assert math.isclose(original[name], expected, rel_tol=rtol, abs_tol=atol), name
        assert math.isclose(float(fused[name]), expected, rel_tol=rtol, abs_tol=atol), name
    if "payoff_quadrature" in case:
        assert math.isclose(original["price"], float(case["payoff_quadrature"]), abs_tol=2e-12 * scale)
    premium = float(case["expected"]["price"])
    if 1e-250 < premium < scale * 1e-7:
        assert math.isclose(original["price"], premium, rel_tol=2e-7, abs_tol=0)
        assert math.isclose(float(fused["price"]), premium, rel_tol=2e-7, abs_tol=0)


@pytest.mark.parametrize("case", [c for c in CASES if c["iv"]["identifiable"]], ids=lambda c: c["id"])
def test_iv_matches_independent_bracketed_inverse_of_binary64_premium(case):
    x, reference = case["inputs"], case["iv"]
    inverse = _options.implied_vol(case["call"], reference["binary64_premium"],
                                   x["S"], x["K"], x["t"], x["r"], x["q"])
    assert math.isclose(inverse, float(reference["value"]), rel_tol=2e-8, abs_tol=2e-8)
    price = _options.black_scholes_price(case["call"], x["S"], x["K"], x["t"], x["r"], inverse, x["q"])
    assert math.isclose(price, reference["binary64_premium"], rel_tol=2e-10,
                        abs_tol=2e-12 * max(x["S"], x["K"], 1))


@pytest.mark.parametrize("case", CASES[::2], ids=lambda c: c["id"])
def test_put_call_parity_and_no_arbitrage_bounds(case):
    x = case["inputs"]
    call = single_values(True, x)["price"]
    put = single_values(False, x)["price"]
    s, k = x["S"] * math.exp(-x["q"] * x["t"]), x["K"] * math.exp(-x["r"] * x["t"])
    tolerance = 2e-12 * max(s, k, 1)
    assert math.isclose(call - put, s - k, abs_tol=tolerance)
    assert max(s - k, 0) - tolerance <= call <= s + tolerance
    assert max(k - s, 0) - tolerance <= put <= k + tolerance


@pytest.mark.parametrize("call", [False, True])
def test_monotonicity_and_vectorized_iv_reference_broadcast(call):
    prices = _options.black_scholes_price(call, 100., 100., 1., .03, np.array([.1, .2, .4]), .01)
    assert np.all(np.diff(prices) > 0)
    spots = _options.black_scholes_price(call, np.array([90., 100., 110.]), 100., 1., .03, .2, .01)
    assert np.all(np.diff(spots) * (1 if call else -1) > 0)
    cases = [c for c in CASES if c["iv"]["identifiable"] and c["call"] == call]
    parameters = {k: np.array([c["inputs"][k] for c in cases]) for k in ("S", "K", "t", "r", "q")}
    premium = np.array([c["iv"]["binary64_premium"] for c in cases])
    actual = _options.implied_vol(call, premium, **parameters)
    expected = np.array([float(c["iv"]["value"]) for c in cases])
    np.testing.assert_allclose(actual, expected, rtol=2e-8, atol=2e-8)
    premium[0] = -1.
    mixed = _options.implied_vol(call, premium, **parameters)
    assert np.isnan(mixed[0])
    np.testing.assert_allclose(mixed[1:], expected[1:], rtol=2e-8, atol=2e-8)


@pytest.mark.parametrize("call", [False, True])
def test_greek_units_against_independent_finite_price_changes(call):
    s, k, t, r, sigma, q = 105., 100., .5, .03, .36, .01
    def price(S=s, T=t, R=r, V=sigma):
        return _options.black_scholes_price(call, S, k, T, R, V, q)
    h = .001
    expected = {
        "delta": (price(S=s+h) - price(S=s-h)) / (2*h),
        "gamma": (price(S=s+h) - 2*price() + price(S=s-h)) / h**2,
        "theta": -(price(T=t+h) - price(T=t-h)) / (2*h) / 365,
        "vega": (price(V=sigma+h) - price(V=sigma-h)) / (2*h) / 100,
        "rho": (price(R=r+h) - price(R=r-h)) / (2*h) / 100,
    }
    actual = _options.black_scholes_greeks(call, s, k, t, r, sigma, q)
    for name, value in expected.items():
        assert math.isclose(float(actual[name]), value, rel_tol=2e-5, abs_tol=2e-7), name


@pytest.mark.parametrize("call", [False, True])
def test_iv_price_bounds_and_nonidentifiable_expiry(call):
    for invalid in (-1., 100., 101., np.nan, np.inf):
        assert math.isnan(_options.implied_vol(call, invalid, 100., 100., 1., 0., 0.))
    assert _options.implied_vol(call, 0., 100., 100., 1., 0., 0.) == 0.
    assert math.isnan(_options.implied_vol(call, 0., 100., 100., 0., 0., 0.))


@pytest.mark.parametrize("call", [False, True])
def test_unqualified_degenerate_greeks_are_characterized_without_rewriting_legacy_api(call):
    # A price limit does not make all Greeks differentiable at expiry/zero vol.
    assert _options.black_scholes_price(call, 110., 100., 0., 0., .2) == (10. if call else 0.)
    assert _options.black_scholes_price(call, 110., 100., 1., 0., 0.) == (10. if call else 0.)
    assert math.isnan(_options.gamma(100., 100., 0., 0., .2))
    assert math.isnan(_options.gamma(110., 100., 1., 0., 0.))
    for maturity, volatility in ((0., .2), (1., 0.)):
        with pytest.raises(ValueError, match="positive"):
            _options.black_scholes_greeks(call, 110., 100., maturity, 0., volatility)


def test_independent_corpus_has_no_runtime_pricer_dependency():
    assert CORPUS["mpmath"] == "1.3.0" and CORPUS["precisions"] == [80, 110]
    assert CORPUS["greeks"] == "high-precision numerical derivatives"
    assert sum(c["iv"]["identifiable"] for c in CASES) == 26
    assert sum("payoff_quadrature" in c for c in CASES) == 8
