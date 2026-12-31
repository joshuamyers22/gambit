#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
#include <pybind11/functional.h>
#include <pybind11/chrono.h>
#include <pybind11/iostream.h>
#include <pybind11/numpy.h>
#include <array>
#include <cmath>
#include <vector>

#include "options.hpp"

namespace py = pybind11;
using namespace pybind11::literals;

namespace {

py::dict price_greeks_batch(py::object call, py::object S, py::object K,
                            py::object t, py::object r, py::object sigma, py::object q) {
    // Use NumPy's public broadcasting contract. No Python operation occurs
    // while the GIL is released; all work buffers are detached snapshots.
    const auto numpy = py::module_::import("numpy");
    const std::array<py::object, 7> objects{{call, S, K, t, r, sigma, q}};
    py::tuple arguments(7);
    for (size_t i = 0; i < objects.size(); ++i) {
        auto array = numpy.attr("asarray")(objects[i]).cast<py::array>();
        const char kind = array.dtype().kind();
        if ((i == 0 && kind != 'b') ||
            (i != 0 && kind != 'i' && kind != 'u' && kind != 'f')) {
            throw py::type_error("call must be boolean; S, K, t, r, sigma and q must be real numeric arrays or scalars");
        }
        arguments[i] = std::move(array);
    }
    const py::list broadcast = numpy.attr("broadcast_arrays")(*arguments);
    auto calls = numpy.attr("array")(broadcast[0], "dtype"_a = py::dtype::of<bool>(),
                                     "copy"_a = true, "order"_a = "C").cast<py::array_t<bool>>();
    std::array<py::array_t<double>, 6> inputs{{
        numpy.attr("array")(broadcast[1], "dtype"_a = py::dtype::of<double>(), "copy"_a = true, "order"_a = "C").cast<py::array_t<double>>(),
        numpy.attr("array")(broadcast[2], "dtype"_a = py::dtype::of<double>(), "copy"_a = true, "order"_a = "C").cast<py::array_t<double>>(),
        numpy.attr("array")(broadcast[3], "dtype"_a = py::dtype::of<double>(), "copy"_a = true, "order"_a = "C").cast<py::array_t<double>>(),
        numpy.attr("array")(broadcast[4], "dtype"_a = py::dtype::of<double>(), "copy"_a = true, "order"_a = "C").cast<py::array_t<double>>(),
        numpy.attr("array")(broadcast[5], "dtype"_a = py::dtype::of<double>(), "copy"_a = true, "order"_a = "C").cast<py::array_t<double>>(),
        numpy.attr("array")(broadcast[6], "dtype"_a = py::dtype::of<double>(), "copy"_a = true, "order"_a = "C").cast<py::array_t<double>>(),
    }};
    const py::ssize_t count = calls.size();
    std::array<const double*, 6> source;
    for (size_t i = 0; i < source.size(); ++i) source[i] = inputs[i].data();
    for (py::ssize_t i = 0; i < count; ++i) {
        for (size_t column = 0; column < source.size(); ++column) {
            if (!std::isfinite(source[column][i]) ||
                ((column == 0 || column == 1 || column == 2 || column == 4) && source[column][i] <= 0)) {
                throw py::value_error("S, K, t and sigma must be positive and finite; r and q must be finite");
            }
        }
    }
    std::vector<py::ssize_t> shape;
    for (py::ssize_t i = 0; i < calls.ndim(); ++i) shape.push_back(calls.shape(i));
    std::array<py::array_t<double>, 6> output{{
        py::array_t<double>(shape), py::array_t<double>(shape), py::array_t<double>(shape),
        py::array_t<double>(shape), py::array_t<double>(shape), py::array_t<double>(shape),
    }};
    std::array<double*, 6> destination;
    for (size_t i = 0; i < output.size(); ++i) destination[i] = output[i].mutable_data();
    bool representable = true;
    {
        const bool* call_data = calls.data();
        py::gil_scoped_release released;
        for (py::ssize_t i = 0; i < count; ++i) {
            const BlackScholesGreeks value = black_scholes_greeks(call_data[i], source[0][i], source[1][i],
                source[2][i], source[3][i], source[4][i], source[5][i]);
            const std::array<double, 6> row{{value.price, value.delta, value.gamma, value.theta, value.vega, value.rho}};
            for (size_t column = 0; column < row.size(); ++column) {
                destination[column][i] = row[column];
                representable = representable && std::isfinite(row[column]);
            }
            if (!representable) break;
        }
    }
    if (!representable) throw py::value_error("option intermediates/results are outside the representable numerical domain");
    const std::array<const char*, 6> names{{"price", "delta", "gamma", "theta", "vega", "rho"}};
    py::dict result;
    for (size_t i = 0; i < output.size(); ++i) result[py::str(names[i])] = std::move(output[i]);
    return result;
}

}  // namespace

void init_pybind_options(py::module &m) {
    m.def("black_scholes_greeks", &price_greeks_batch,
          "call"_a, "S"_a, "K"_a, "t"_a, "r"_a, "sigma"_a, "q"_a = 0.0,
          R"pqdoc(
          Experimental European Black-Scholes-Merton price and five Greeks in one batch.

          Boolean call and real numeric S, K, t, r, sigma, q broadcast by NumPy rules.
          S/K/t/sigma must be positive and finite; r/q finite. Expiry, zero
          volatility and nonrepresentable results raise ValueError. Returns a dict
          of independent NumPy-owned float64 arrays: price, delta, gamma, theta,
          vega, rho. Scalars give zero-dimensional arrays; empty batches are valid.
          Theta is per calendar day (365); vega/rho per percentage point. Inputs
          are copied before releasing the GIL for numerical work. This endpoint
          does not establish exercise, settlement or calendar support.
          )pqdoc");
     m.def("_pdf", py::vectorize(pdf), "x"_a,
           R"pqdoc(
           Probability density function of normal distribution
           Args:
               x (float): random variable
           Returns:
               float: pdf of the random variable
           )pqdoc");

    m.def("cdf", py::vectorize(cdf), "x"_a,
          R"pqdoc(
          Cumulative density function of normal distribution
          Args:
              x (float): random variable
          Returns:
              float: cdf of the random variable
          )pqdoc");

    m.def("d1", py::vectorize(d1),
          "S"_a,
          "K"_a,
          "t"_a,
          "r"_a,
          "sigma"_a,
          "q"_a = 0.0,
          R"pqdoc(
          d1 from Black Scholes
          Args:
              S (float): Spot price. For a future discount the future price using exp(-rt)
              K (float): Strike
              t (float): Time to maturity in years
              r (float): Continuously compounded interest rate.  Use 0.01 for 1%
              sigma (float): Annualized volatility.  Use 0.01 for 1%
              q (float): Annualized dividend yield.  Use 0.01 for 1%
          Returns:
            float:
          )pqdoc");

    m.def("d2", py::vectorize(d2),
          "S"_a,
          "K"_a,
          "t"_a,
          "r"_a,
          "sigma"_a,
          "q"_a = 0.0,
          R"pqdoc(
          d2 from Black Scholes
          Args:
              S (float): Spot price. For a future discount the future price using exp(-rt)
              K (float): Strike
              t (float): Time to maturity in years
              r (float): Continuously compounded interest rate.  Use 0.01 for 1%
              sigma (float): Annualized volatility.  Use 0.01 for 1%
              q (float): Annualized dividend yield.  Use 0.01 for 1%
          Returns:
            float:
          )pqdoc");

    m.def("black_scholes_price", py::vectorize(black_scholes_price),
          "call"_a,
          "S"_a,
          "K"_a,
          "t"_a,
          "r"_a,
          "sigma"_a,
          "q"_a = 0.0,
          R"pqdoc(
          Compute Euroepean option price
          Args:
              call (bool): True for a call option, False for a put
              S (float): Spot price. For a future discount the future price using exp(-rt)
              K (float): Strike
              t (float): Time to maturity in years
              r (float): Continuously compounded interest rate.  Use 0.01 for 1%
              sigma (float): Annualized volatility.  Use 0.01 for 1%
              q (float, optional): Annualized dividend yield.  Use 0.01 for 1%.  Default 0
          Returns:
              float: Option price
          )pqdoc");

    m.def("delta", py::vectorize(delta),
          "call"_a,
          "S"_a,
          "K"_a,
          "t"_a,
          "r"_a,
          "sigma"_a,
          "q"_a = 0.0,
          R"pqdoc(
          Compute European option delta
          Args:
              call (bool): True for a call option, False for a put
              S (float): Spot price. For a future discount the future price using exp(-rt)
              K (float): Strike
              t (float): Time to maturity in years
              r (float): Continuously compounded interest rate.  Use 0.01 for 1%
              sigma (float): Annualized volatility.  Use 0.01 for 1%
              q (float, optional): Annualized dividend yield.  Use 0.01 for 1%.  Default 0
          Returns:
              float: Option delta
          )pqdoc");

    m.def("theta", py::vectorize(theta),
          "call"_a,
          "F"_a,
          "K"_a,
          "t"_a,
          "r"_a,
          "sigma"_a,
          "q"_a = 0.0,
          R"pqdoc(
          Compute European option theta per day.  This is Black Scholes formula theta divided by 365 to give us the customary theta per day
          Args:
              call (bool): True for a call option, False for a put
              S (float): Spot price. For a future discount the future price using exp(-rt)
              K (float): Strike
              t (float): Time to maturity in years
              r (float): Continuously compounded interest rate.  Use 0.01 for 1%
              sigma (float): Annualized volatility.  Use 0.01 for 1%
              q (float, optional): Annualized dividend yield.  Use 0.01 for 1%.  Default 0
          Returns:
              float: Option theta
          )pqdoc");

    m.def("gamma", py::vectorize(_gamma),
          "S"_a,
          "K"_a,
          "t"_a,
          "r"_a,
          "sigma"_a,
          "q"_a = 0.0,
          R"pqdoc(
          Compute European option gamma.
          Args:
              S (float): Spot price. For a future discount the future price using exp(-rt)
              K (float): Strike
              t (float): Time to maturity in years
              r (float): Continuously compounded interest rate.  Use 0.01 for 1%
              sigma (float): Annualized volatility.  Use 0.01 for 1%
              q (float, optional): Annualized dividend yield.  Use 0.01 for 1%.  Default 0
          Returns:
              float: Option gamma
          )pqdoc");

    m.def("vega", &vega,
          "S"_a,
          "K"_a,
          "t"_a,
          "r"_a,
          "sigma"_a,
          "q"_a = 0.0,
          R"pqdoc(
          Compute European option vega.  This is Black Scholes formula vega divided by 100 so we get rho per 1% change in interest rate
          Args:
              S (float): Spot price. For a future discount the future price using exp(-rt)
              K (float): Strike
              t (float): Time to maturity in years
              r (float): Continuously compounded interest rate.  Use 0.01 for 1%
              sigma (float): Annualized volatility.  Use 0.01 for 1%
              q (float, optional): Annualized dividend yield.  Use 0.01 for 1%.  Default 0
          Returns:
              float: Option vega
          )pqdoc");

    m.def("rho", py::vectorize(rho),
          "call"_a,
          "S"_a,
          "K"_a,
          "t"_a,
          "r"_a,
          "sigma"_a,
          "q"_a = 0.0,
          R"pqdoc(
          Compute European option rho.  This is Black Scholes formula rho divided by 100 so we get rho per 1% change in interest rate
          Args:
              call (bool): True for a European call option, False for a put
              S (float): Spot price. For a future discount the future price using exp(-rt)
              K (float): Strike
              t (float): Time to maturity in years
              r (float): Continuously compounded interest rate.  Use 0.01 for 1%
              sigma (float): Annualized volatility.  Use 0.01 for 1%
              q (float, optional): Annualized dividend yield.  Use 0.01 for 1%.  Default 0
          Returns:
              float: Option rho
          )pqdoc");

    m.def("implied_vol", py::vectorize(implied_vol),
          "call"_a,
          "price"_a,
          "S"_a,
          "K"_a,
          "t"_a,
          "r"_a,
          "q"_a = 0.0,
          R"pqdoc(
          Compute implied volatility for a European option.
          Args:
              call (bool): True for a call option, False for a put
              price (float): The option premium
              S (float): Spot price. For a future discount the future price using exp(-rt)
              K (float): Strike
              t (float): Time to maturity in years
              r (float): Continuously compounded interest rate.  Use 0.01 for 1%
              q (float, optional): Annualized dividend yield.  Use 0.01 for 1%.  Default 0
          Returns:
              float: Implied volatility.  For 1% we return 0.01
          )pqdoc");
}
