"""Owned synthetic QP-01 example; no inference about a traded strategy."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from gambit import (
    LaggedSignReturnStrategy,
    RandomizationConfig,
    RandomizationData,
    ResearchExecutionLimits,
    StrategyRandomizationRunner,
)


def example_data() -> RandomizationData:
    timestamps = np.concatenate([
        np.datetime64("2026-01-05T10:00", "ns") + np.arange(6) * np.timedelta64(5, "m"),
        np.datetime64("2026-01-06T10:00", "ns") + np.arange(6) * np.timedelta64(5, "m"),
    ])
    returns = np.tile(np.array([[.01, .02], [.02, .01], [.01, .02], [-.01, -.02], [-.02, -.01], [-.01, -.02]]), (2, 1))
    known = np.repeat(np.repeat(timestamps[[0, 6]], 6)[:, None], 2, axis=1)
    return RandomizationData(
        timestamps, returns, symbols=("synthetic-A", "synthetic-B"), blocks=("day-1",)*6 + ("day-2",)*6,
        eligible=np.ones_like(returns, dtype=bool), return_available_at=np.repeat(timestamps[:, None], 2, axis=1),
        eligibility_available_at=known, block_available_at=known[:, 0],
        source_id="qp01-two-asset-lagged-sign-synthetic-v1",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--trials", type=int, default=99)
    args = parser.parse_args()
    result = StrategyRandomizationRunner(
        example_data(), LaggedSignReturnStrategy(cost_bps=1.),
        RandomizationConfig(trials=args.trials, seed=20261231, workers=args.workers,
                            limits=ResearchExecutionLimits(total_seconds=120)),
    ).run()
    result.save(args.output)
    print(json.dumps({"summary": result.summary, "design_sha256": result.design_sha256,
                      "results_sha256": result.results_sha256, "input_sha256": result.data.input_sha256,
                      "output": str(args.output)}, indent=2))


if __name__ == "__main__":
    main()
