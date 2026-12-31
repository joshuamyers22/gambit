"""Independent high-precision price derivatives and bracketed IV corpus.

Run only with mpmath==1.3.0 in the disposable oracle environment. Ordinary tests
consume the retained JSON and never import this module or a production pricer.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import mpmath as mp

PARAMETERS = [
    (100, 100, 1, .05, .2, 0),
    (100, 95, .5, .1, .2, .05),
    (100, 100, 1, -.02, .4, .03),
    (100, 120, 2, -.01, .7, -.02),
    (4000, 4250, 1 / 365, .03, .25, .015),
    (4000, 2000, 3, .03, 1.2, .02),
    (1e-6, 1.1e-6, .75, -.05, .8, 0),
    (1e8, 1.2e8, 10, .02, .1, .03),
    (100, 100, 1e-8, .03, .2, .01),
    (100, 100, 1, .03, 1e-8, .03),
    (100, 100, 1, .05, 4, .02),
    (100, 200, .1, .01, .2, 0),
    (100, 50, .01, .01, .2, 0),
    (100, 99.9, 1e-4, -.02, .01, .03),
    (100, 100.1, 1e-4, -.02, .01, .03),
    (10, 1000, 10, .08, .8, .15),
    (1000, 10, 10, .08, .8, .15),
    (100, 100, 30, -.01, 1.5, .02),
]


def price(call, spot, strike, maturity, rate, volatility, dividend):
    # Discounted expectation of a lognormal terminal payoff, evaluated at high
    # precision. No double-precision production function or Greek is called.
    sign = mp.mpf(1 if call else -1)
    forward = spot * mp.exp((rate - dividend) * maturity)
    deviation = volatility * mp.sqrt(maturity)
    z = mp.log(forward / strike) / deviation
    def probability(x):
        return mp.erfc(-x / mp.sqrt(2)) / 2
    return mp.exp(-rate * maturity) * sign * (
        forward * probability(sign * (z + deviation / 2))
        - strike * probability(sign * (z - deviation / 2)))


def values(call, parameters, digits):
    with mp.workdps(digits):
        s, k, t, r, v, q = map(mp.mpf, parameters)
        def function(S=s, T=t, R=r, V=v):
            return price(call, S, k, T, R, V, q)
        return {
            "price": str(+function()),
            "delta": str(mp.diff(lambda x: function(S=x), s)),
            "gamma": str(mp.diff(lambda x: function(S=x), s, 2)),
            "theta": str(-mp.diff(lambda x: function(T=x), t) / 365),
            "vega": str(mp.diff(lambda x: function(V=x), v) / 100),
            "rho": str(mp.diff(lambda x: function(R=x), r) / 100),
        }


def inverse(call, parameters, expected):
    with mp.workdps(90):
        s, k, t, r, _, q = map(mp.mpf, parameters)
        premium = mp.mpf(float(expected["price"]))  # solve the actual binary64 premium
        lower_price = max((1 if call else -1) * (s * mp.exp(-q * t) - k * mp.exp(-r * t)), 0)
        upper_price = (s * mp.exp(-q * t)) if call else (k * mp.exp(-r * t))
        sensitivity = abs(mp.mpf(expected["vega"])) * 100
        # Recoverability is a conditioning claim, not a forced volatility match
        # when a binary64 premium has already lost all its time value.
        identifiable = (lower_price < premium < upper_price and sensitivity > 0
                        and 32 * mp.mpf(2)**-52 * max(s, k, 1) / sensitivity < mp.mpf('2e-8'))
        if not identifiable:
            return {"identifiable": False, "binary64_premium": float(premium)}
        left, right = mp.mpf(0), mp.mpf(1)
        while price(call, s, k, t, r, right, q) < premium:
            right *= 2
            assert right <= 64
        for _ in range(240):
            midpoint = (left + right) / 2
            if price(call, s, k, t, r, midpoint, q) < premium:
                left = midpoint
            else:
                right = midpoint
        result = (left + right) / 2
        return {"identifiable": True, "binary64_premium": float(premium), "value": str(result)}


def quadrature(call, parameters):
    # Independently integrate the terminal payoff rather than evaluating normal
    # CDF differences. Selected central cases have meaningful quadrature scales.
    with mp.workdps(70):
        s, k, t, r, v, q = map(mp.mpf, parameters)
        mean = mp.log(s) + (r - q - v*v/2) * t
        deviation = v * mp.sqrt(t)
        cutoff = (mp.log(k) - mean) / deviation
        sign = 1 if call else -1
        def integrand(z):
            return sign * (mp.exp(mean + deviation*z) - k) * mp.exp(-z*z/2) / mp.sqrt(2*mp.pi)
        interval = [cutoff, mp.inf] if call else [-mp.inf, cutoff]
        return str(mp.exp(-r*t) * mp.quad(integrand, interval))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    assert mp.__version__ == "1.3.0"
    cases = []
    for index, parameters in enumerate(PARAMETERS):
        for call in (False, True):
            first, second = values(call, parameters, 80), values(call, parameters, 110)
            with mp.workdps(120):
                for key in first:
                    assert abs(mp.mpf(first[key]) - mp.mpf(second[key])) <= mp.mpf('1e-65') * max(1, abs(mp.mpf(second[key])))
            item = {"id": f"case-{index:02d}-{'call' if call else 'put'}", "call": call,
                    "inputs": dict(zip(("S", "K", "t", "r", "sigma", "q"), parameters)),
                    "expected": second, "iv": inverse(call, parameters, second)}
            if index in (0, 1, 2, 3):
                item["payoff_quadrature"] = quadrature(call, parameters)
                with mp.workdps(80):
                    assert abs(mp.mpf(item["payoff_quadrature"]) - mp.mpf(second["price"])) < mp.mpf('1e-50')
            cases.append(item)
    result = {"model": "European Black-Scholes-Merton with continuous dividend yield",
              "generator_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              "mpmath": mp.__version__, "precisions": [80, 110], "greeks": "high-precision numerical derivatives",
              "iv": "240-step independent bisection for binary64 premiums; no Gambit solver",
              "units": {"theta": "per calendar day (365)", "vega": "per percentage point", "rho": "per percentage point"},
              "sources": ["https://dlmf.nist.gov/7.2.E2",
                          "https://mpmath.org/doc/current/calculus/differentiation.html",
                          "https://raw.githubusercontent.com/lballabio/QuantLib/master/test-suite/europeanoption.cpp"],
              "cases": cases}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(f"Generated {len(cases)} independent cases; {sum(c['iv']['identifiable'] for c in cases)} identifiable IV inverses")


if __name__ == "__main__":
    main()
