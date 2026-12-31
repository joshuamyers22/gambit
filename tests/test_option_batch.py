"""Broadcast, domain, ownership and thread contracts for the fused endpoint."""

from __future__ import annotations

import concurrent.futures
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest

import gambit
from gambit import _options

pytestmark = pytest.mark.native
NAMES = ("price", "delta", "gamma", "theta", "vega", "rho")


def test_batch_public_export_and_scalar_owned_arrays():
    assert gambit.black_scholes_greeks is _options.black_scholes_greeks
    result = gambit.black_scholes_greeks(True, 100., 100., 1., .05, .2)
    assert tuple(result) == NAMES
    for value in result.values():
        assert value.shape == () and value.dtype == np.float64
        assert value.flags.owndata and value.base is None
    assert 10.4 < float(result["price"]) < 10.5


@pytest.mark.parametrize("layout", ["c", "fortran", "strided", "reversed"])
def test_broadcast_layouts_and_no_output_aliases(layout):
    spot = np.linspace(80., 120., 24).reshape(4, 6)
    if layout == "fortran":
        spot = np.asfortranarray(spot)
    elif layout == "strided":
        spot = spot[:, ::2]
    elif layout == "reversed":
        spot = spot[::-1, ::-1]
    calls = np.array([True, False, True, False])[:, None]
    result = _options.black_scholes_greeks(calls, spot, 100, .5, -.01, .3, .02)
    expected = _options.black_scholes_price(calls, spot, 100, .5, -.01, .3, .02)
    np.testing.assert_allclose(result["price"], expected, rtol=2e-12, atol=2e-12)
    for name in NAMES:
        assert result[name].shape == spot.shape
        assert result[name].flags.c_contiguous and result[name].flags.owndata and result[name].base is None
        assert not np.shares_memory(result[name], spot)
        for other in NAMES:
            if other != name:
                assert not np.shares_memory(result[name], result[other])
    before = {k: a.copy() for k, a in result.items()}
    spot[...] = 999.
    for name in NAMES:
        np.testing.assert_array_equal(result[name], before[name])


@pytest.mark.parametrize("shape", [(0,), (2, 0, 3)])
def test_empty_batches_have_correct_owned_shapes(shape):
    result = _options.black_scholes_greeks(np.empty(shape, bool), np.empty(shape), 100., 1., .05, .2)
    for value in result.values():
        assert value.shape == shape and value.size == 0 and value.flags.owndata


@pytest.mark.parametrize("dtype", ["f4", ">f8", "i8", "u8"])
def test_real_numeric_casts_preserve_values_and_output_dtype(dtype):
    spot = np.array([90, 100, 110], dtype=dtype)
    result = _options.black_scholes_greeks(True, spot, 100, 1, -.01, .2)
    reference = _options.black_scholes_price(True, spot.astype("f8"), 100., 1., -.01, .2)
    np.testing.assert_allclose(result["price"], reference, rtol=2e-12, atol=2e-12)
    assert all(array.dtype == np.float64 for array in result.values())


@pytest.mark.parametrize("name", ["S", "K", "t", "sigma"])
@pytest.mark.parametrize("value", [0., -1., np.nan, np.inf, -np.inf])
def test_positive_domain_is_checked_for_every_row_and_retry_is_safe(name, value):
    params = {"call": [True, False], "S": [100., 105.], "K": 100., "t": 1., "r": -.01, "sigma": .2}
    params[name] = [100. if name in ("S", "K") else .2, value]
    with pytest.raises(ValueError, match="positive and finite"):
        _options.black_scholes_greeks(**params)
    assert np.isfinite(_options.black_scholes_greeks(True, 100., 100., 1., .05, .2)["price"])


@pytest.mark.parametrize("name", ["r", "q"])
@pytest.mark.parametrize("value", [np.nan, np.inf, -np.inf])
def test_nonfinite_rates_are_rejected(name, value):
    params = dict(call=True, S=100., K=100., t=1., r=.05, sigma=.2, q=.01)
    params[name] = value
    with pytest.raises(ValueError, match="finite"):
        _options.black_scholes_greeks(**params)


@pytest.mark.parametrize("name,value", [("call", [1, 0]), ("call", "call"), ("S", [100+1j]),
                                        ("K", "100"), ("sigma", np.array([.2], object)), ("t", True)])
def test_nonreal_and_ambiguous_flag_types_are_rejected(name, value):
    params = dict(call=True, S=100., K=100., t=1., r=.05, sigma=.2)
    params[name] = value
    with pytest.raises(TypeError, match="boolean|real numeric"):
        _options.black_scholes_greeks(**params)


def test_broadcast_mismatch_and_nonrepresentable_terms_fail_without_partial_results():
    with pytest.raises(ValueError):
        _options.black_scholes_greeks([True, False], [90., 100., 110.], 100., 1., .05, .2)
    with pytest.raises(ValueError, match="representable"):
        _options.black_scholes_greeks(True, 100., 100., 1000., -1000., .2)
    assert np.isfinite(_options.black_scholes_greeks(False, 100., 100., 1., .05, .2)["price"])


@pytest.mark.parametrize("terms", [
    {"sigma": 1e200, "t": 1e-300},  # variance overflows while final legacy values can appear finite
    {"sigma": 1e-300, "t": 1e-300},  # total deviation underflows
    {"r": 1000., "t": 1000.},       # discount underflows to zero
    {"S": 1e300, "K": 1e-300},      # spot/strike ratio overflows
])
def test_nonrepresentable_intermediates_cannot_masquerade_as_finite_outputs(terms):
    parameters = dict(call=True, S=100., K=100., t=1., r=.05, sigma=.2)
    parameters.update(terms)
    with pytest.raises(ValueError, match="representable"):
        _options.black_scholes_greeks(**parameters)


def test_concurrent_batches_do_not_share_inputs_or_results():
    spot = np.linspace(80., 120., 10000)
    spot.flags.writeable = False

    def worker(index):
        return _options.black_scholes_greeks(bool(index % 2), spot, 100., 1., .05, .2, index / 1000.)

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(worker, range(8)))
    for index, result in enumerate(results):
        expected = _options.black_scholes_price(bool(index % 2), spot, 100., 1., .05, .2, index / 1000.)
        np.testing.assert_allclose(result["price"], expected, rtol=2e-12, atol=2e-12)
        assert not np.shares_memory(result["price"], results[(index+1) % 8]["price"])


def test_other_python_thread_progresses_during_large_native_batch():
    ready, go, stop = threading.Event(), threading.Event(), threading.Event()
    progress = []

    def observer():
        ready.set()
        go.wait()
        while not stop.is_set():
            progress.append(1)
            time.sleep(.001)

    thread = threading.Thread(target=observer)
    thread.start()
    ready.wait(timeout=5)
    try:
        spot = np.linspace(80., 120., 300000)
        go.set()
        result = _options.black_scholes_greeks(True, spot, 100., 1., .05, .2)
        assert result["price"].size == spot.size
        assert progress
    finally:
        stop.set()
        thread.join(timeout=5)


def test_input_snapshot_and_output_allocation_failures_unwind_all_owners(tmp_path):
    probe = Path(__file__).with_name("native_options_allocator_probe.py")
    result = subprocess.run([sys.executable, str(probe), "--build-dir", str(tmp_path / "allocator"),
                             "--extension", _options.__file__],
                            capture_output=True, text=True, timeout=90)
    assert result.returncode == 0, result.stdout + result.stderr
    record = json.loads(result.stdout.splitlines()[-1])
    assert record["status"] == "passed" and record["injected_failures"] >= 39
    assert record["retained_buffers"] == record["retained_policies"] == 0
