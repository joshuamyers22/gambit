"""Owned synthetic QP-02 declaration; final held-out observations stay separate."""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from strategy_randomization import example_data

from gambit import (
    FamilyResearchContext,
    RandomizationConfig,
    ResearchExecutionLimits,
    StrategyFamilyCandidate,
    StrategyFamilyRandomizationRunner,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="new evidence directory")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--trials", type=int, default=99)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    candidates = (StrategyFamilyCandidate("momentum-lag1"), StrategyFamilyCandidate("momentum-lag2", lag=2),
                  StrategyFamilyCandidate("contrarian-lag1", direction=-1))
    declaration = {"format": "gambit.synthetic-family-selection-declaration", "version": 1,
                   "candidates": [asdict(c) for c in candidates], "selection_input": "synthetic-two-asset-two-block",
                   "heldout": "2027-final-untouched-period", "heldout_start": "2027-01-01",
                   "note": "Method fixture; replace this identity with the full P1.6 selection manifest in owned research."}
    content = json.dumps(declaration, sort_keys=True, separators=(",", ":")).encode()
    (args.output/"selection-declaration.json").write_bytes(content)
    context = FamilyResearchContext(hashlib.sha256(content).hexdigest(), declaration["heldout"], declaration["heldout_start"])
    result = StrategyFamilyRandomizationRunner(
        example_data(), candidates, context,
        RandomizationConfig(trials=args.trials, seed=20261231, workers=args.workers,
                            limits=ResearchExecutionLimits(total_seconds=120)),
    ).run()
    result.save(args.output/"family.qp02")
    print(json.dumps({"summary": result.summary, "input_sha256": result.data.input_sha256,
                      "design_sha256": result.design_sha256, "results_sha256": result.results_sha256}, indent=2))


if __name__ == "__main__":
    main()
