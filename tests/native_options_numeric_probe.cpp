// Standalone numerical/memory sanitizer control; no Python or production hooks.
#include "options.hpp"
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>

static uint64_t state = 20261231;
static double uniform() {
    state = state * 6364136223846793005ULL + 1442695040888963407ULL;
    return static_cast<double>(state >> 11) * (1.0 / 9007199254740992.0);
}

int main() {
    for (int i = 0; i < 10000; ++i) {
        const double S = std::exp(-12.0 + uniform() * 30.0);
        const double K = S * (0.5 + 1.5 * uniform());
        const double t = std::exp(-12.0 + uniform() * 15.0);
        const double sigma = 0.0001 + uniform() * 4.0;
        const double r = -0.05 + uniform() * 0.1;
        const double q = -0.05 + uniform() * 0.1;
        for (bool call: {false, true}) {
            const auto fused = black_scholes_greeks(call, S, K, t, r, sigma, q);
            const std::array<double, 6> actual{{fused.price, fused.delta, fused.gamma,
                                               fused.theta, fused.vega, fused.rho}};
            const std::array<double, 6> expected{{black_scholes_price(call, S, K, t, r, sigma, q),
                delta(call, S, K, t, r, sigma, q), _gamma(S, K, t, r, sigma, q),
                theta(call, S, K, t, r, sigma, q), vega(S, K, t, r, sigma, q), rho(call, S, K, t, r, sigma, q)}};
            for (size_t column = 0; column < actual.size(); ++column) {
                const double tolerance = 2e-11 * std::max(1.0, std::max(S, K)) + 2e-9 * std::abs(expected[column]);
                if (!std::isfinite(actual[column]) || std::abs(actual[column] - expected[column]) > tolerance) {
                    std::fprintf(stderr, "numeric mismatch row=%d column=%zu\n", i, column);
                    return 1;
                }
            }
        }
    }
    std::puts("Passed 20,000 seeded call/put cases, six output comparisons each");
}
