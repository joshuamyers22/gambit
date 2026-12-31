"""Isolated NumPy allocation failures across input snapshots and all outputs."""

from __future__ import annotations

import argparse
import importlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

from native_numpy_allocator_probe import build


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--extension", type=Path)
    args = parser.parse_args()
    if args.extension:
        spec = importlib.util.spec_from_file_location("allocator_probe._options", args.extension)
        options = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(options)
    else:
        from gambit import _options as options
    build(args.build_dir)
    sys.path.insert(0, str(args.build_dir))
    probe = importlib.import_module("_gambit_numpy_allocator")
    original = probe.current_policy()
    cases = []
    for count in (0, 3):
        cases.append((np.ones(count, bool), np.full(count, 100.), np.full(count, 100.),
                      np.full(count, 1.), np.full(count, .05), np.full(count, .2), np.full(count, .01)))
    cases.append((True, np.array([100., 105.]), 100., 1., .05, .2, .01))
    failures = 0
    counts = []
    for parameters in cases:
        policy = probe.new_policy(-1)
        output = probe.invoke(policy, options.black_scholes_greeks, parameters, {})
        assert probe.current_policy() is original
        count, allocated, freed, failed = probe.stats(policy)
        assert count >= 13 and count == allocated and failed == 0
        assert allocated - freed == 6
        assert all(a.flags.owndata and a.base is None for a in output.values())
        del output
        assert probe.stats(policy) == (count, count, count, 0)
        del policy
        assert probe.policy_count() == 0
        counts.append(count)
        for index in range(count):
            policy = probe.new_policy(index)
            try:
                probe.invoke(policy, options.black_scholes_greeks, parameters, {})
            except MemoryError:
                failures += 1
            else:
                raise AssertionError(f"allocation {index} did not fail")
            assert probe.current_policy() is original
            _, allocated, freed, failed = probe.stats(policy)
            assert allocated == freed and failed >= 1, (index, probe.stats(policy))
            del policy
            assert probe.policy_count() == 0
    # Domain rejection occurs after all snapshots exist; it must unwind those
    # buffers and allow the exact same allocator and call to succeed afterwards.
    policy = probe.new_policy(-1)
    try:
        probe.invoke(policy, options.black_scholes_greeks, (True, 100., 100., 0., .05, .2), {})
    except ValueError:
        pass
    else:
        raise AssertionError("expired batch was accepted")
    _, allocated, freed, failed = probe.stats(policy)
    assert allocated == freed and failed == 0
    del policy
    assert probe.current_policy() is original and probe.policy_count() == 0
    print(json.dumps({"status": "passed", "injected_failures": failures,
                      "allocation_counts": counts, "retained_buffers": 0, "retained_policies": 0}))


if __name__ == "__main__":
    main()
