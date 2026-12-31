"""Reproducible synthetic-only QP-05 corpus and native FIFO receipt.

Run: python examples/research/quote_replay.py NEW_OUTPUT_DIRECTORY
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Iterator

from gambit.quote_replay import (
    QuoteTradeInstrument,
    QuoteTradeLatency,
    QuoteTradeLimits,
    QuoteTradeRecord,
    run_quote_trade_replay,
)
from gambit.quote_replay_io import write_quote_trade_corpus


def synthetic_records(source: str, instrument: int, count: int) -> Iterator[QuoteTradeRecord]:
    """Fabricated timestamps and prices; not a captured market feed."""
    for i in range(count):
        bid = 99 + instrument * 10
        kind = "snapshot" if i % 3 == 0 else "delta" if i % 3 == 1 else "trade_snapshot"
        yield QuoteTradeRecord(source, i, instrument, kind, i * 10000, i * 10000 + 100,
                               i, i - 1 if i else None,
                               ((bid, 2),) if kind == "delta" else ((bid, 5), (bid - 1, 7)),
                               () if kind == "delta" else ((bid + 2, 5), (bid + 3, 8)),
                               bid if kind == "trade_snapshot" else 0,
                               9 if kind == "trade_snapshot" else 0,
                               -1 if kind == "trade_snapshot" else 0)


def create_corpus(destination: Path, count: int = 24, batch_rows: int = 3):
    return write_quote_trade_corpus(
        destination, instruments=tuple(QuoteTradeInstrument(i, "SYNTH_" + s.upper(), "USD", 100, 1, s + "-book")
                                        for i, s in enumerate(("a", "b"))),
        sources={"a": synthetic_records("a", 0, count), "b": synthetic_records("b", 1, count)},
        source_order=("a", "b"), data_origin="synthetic", clock_provenance="fabricated UTC nanoseconds; not observed capture",
        rights_owner="Gambit synthetic fixture", license_id="project-test-fixture", retention_policy="test fixture",
        limits=QuoteTradeLimits(batch_rows=batch_rows), latency=QuoteTradeLatency(order_entry_ns=50))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir()
    corpus = create_corpus(args.output / "corpus")
    result = run_quote_trade_replay(corpus, cash=1000000, target_lots=3, rebalance_events=4, fee_ppm=100)
    native = {k: v.tolist() if hasattr(v, "tolist") else v for k, v in result["native"].items()}
    report = {**result, "native": native}
    (args.output / "result.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(json.dumps({"status": result["replay"]["status"], "origin": "synthetic", "records": 48,
                      "native_result_sha256": result["native_result_sha256"]}, sort_keys=True))


if __name__ == "__main__":
    main()
