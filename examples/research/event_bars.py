"""Owned QP-04 fixed-point interleaving, overshoot and terminal-tail example."""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import asdict
from pathlib import Path

import polars as pl

from gambit import EventBarConfig, StreamingEventBarBuilder, bars_to_frame, build_event_bars
from gambit.event_bars import TRADE_SCHEMA


def example_frame() -> pl.DataFrame:
    origin = 1767225600000000000
    return pl.DataFrame({"sequence": list(range(12)), "event_time_ns": [origin+i//2 for i in range(12)],
                         "available_at_ns": [origin+100+i for i in range(12)],
                         "symbol": ["A", "B"]*6,
                         "price_ticks": [100, 200, 120, 180, 90, 220, 110, 210, 130, 190, 105, 205],
                         "quantity_lots": [2, 1, 0, 6, 9, 2, 1, 0, 3, 20, 2, 1]}, schema=TRADE_SCHEMA)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="new output directory")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    frame = example_frame()
    content = frame.write_csv().encode()
    (args.output/"trades.csv").write_bytes(content)
    source = hashlib.sha256(content).hexdigest()
    receipt = {"format": "gambit.event-bar-example", "version": 1, "source_id": "qp04-owned-two-symbol-v1",
               "source_sha256": source, "clock": "synthetic-explicit-UTC-ns-publication", "modes": {}}
    as_of = 1767225600000010000
    receipt["finish_as_of_ns"] = as_of
    for mode, threshold in (("tick_count", 3), ("volume", 10)):
        cfg = EventBarConfig(mode, threshold, 100, 10, tail_policy="emit", max_symbols=2, max_pending_bars=16)
        builder = StreamingEventBarBuilder(cfg, source_id=receipt["source_id"], source_sha256=source)
        bars = []
        for chunk in frame.iter_slices(4):
            builder.push_frame(chunk)
            bars.extend(builder.drain())
        builder.finish(as_of)
        bars.extend(builder.drain())
        reference = build_event_bars(frame, cfg, source_id=receipt["source_id"], source_sha256=source, finish_as_of_ns=as_of)
        if tuple(bars) != reference:
            raise RuntimeError("stream/reference parity failed")
        output = bars_to_frame(bars)
        output.write_csv(args.output/(mode+".csv"))
        output.write_ipc(args.output/(mode+".arrow"), compression="uncompressed")
        receipt["modes"][mode] = {"config": cfg.identity, "configuration_sha256": cfg.configuration_sha256,
                                   "metrics": builder.metrics, "bars": len(bars),
                                   "output_sha256": hashlib.sha256((args.output/(mode+".arrow")).read_bytes()).hexdigest(),
                                   "reference_parity": "exact", "exact_bars": [asdict(b) for b in bars]}
    (args.output/"receipt.json").write_text(json.dumps(receipt, indent=2)+"\n")
    print(json.dumps({mode: {"bars": value["bars"], "metrics": value["metrics"]} for mode, value in receipt["modes"].items()}, indent=2))


if __name__ == "__main__":
    main()
