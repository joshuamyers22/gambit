"""Produce the identical batch boundary with six existing scalar kernels."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    shutil.copytree(args.source, args.output)
    path = args.output / "options.cpp"
    source = path.read_text()
    begin = source.index("BlackScholesGreeks black_scholes_greeks(")
    end = source.index("\nint test_options()", begin)
    path.write_text(source[:begin] + """BlackScholesGreeks black_scholes_greeks(bool call, double S, double K, double t,
                                       double r, double sigma, double q) {
    return {black_scholes_price(call,S,K,t,r,sigma,q), delta(call,S,K,t,r,sigma,q),
            _gamma(S,K,t,r,sigma,q), theta(call,S,K,t,r,sigma,q),
            vega(S,K,t,r,sigma,q), rho(call,S,K,t,r,sigma,q)};
}
""" + source[end:])


if __name__ == "__main__":
    main()
