"""Bounded owned QP-04 Parquet -> validated bars -> causal feature benchmark.

Core runtime requires Polars only. Real-corpus preparation is separate, exact
Decimal normalization; the timed public-API pipeline starts at fixed-point input.
Publication in that optional trade-only sample is an explicit zero-delay analytic
convention, not observed receive latency or QP-05/FIFO qualification.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import resource
import statistics
import subprocess
import sys
import time
from decimal import Decimal, localcontext
from pathlib import Path

import polars as pl

from gambit import EventBarConfig, StreamingEventBarBuilder, bars_to_frame, build_event_bars
from gambit.configuration import fingerprint_polars_frame
from gambit.event_bars import TRADE_SCHEMA


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(8*1024**2), b""):
            digest.update(block)
    return digest.hexdigest()


def prepare(output, rows, raw_path=None, receipt=None):
    if not 1 <= rows <= 200000:
        raise ValueError("owned benchmark rows must be in [1,200000]")
    if (raw_path is None) != (receipt is None):
        raise ValueError("raw_path and verified receipt must be supplied together")
    output.mkdir(parents=True, exist_ok=False)
    import numpy as np

    ordinal = np.arange(rows, dtype=np.uint64)
    origin = 1767225600000000000
    synthetic = pl.DataFrame({"sequence": ordinal, "event_time_ns": origin+(ordinal//4).astype(np.int64),
                              "available_at_ns": origin+1000+ordinal.astype(np.int64),
                              "symbol": [f"synthetic-{i%4}" for i in range(rows)],
                              "price_ticks": (10000+ordinal % 31).astype(np.int64),
                              "quantity_lots": np.where(ordinal % 19 == 0, 0, 1+ordinal % 8).astype(np.uint64)}, schema=TRADE_SCHEMA)
    datasets = {"synthetic": (synthetic, 100, 10, "qp04-owned-interleaved-fixedpoint-v1", {})}
    if raw_path is not None:
        started = time.perf_counter()
        expected = json.loads(receipt.read_text())
        actual = sha256(raw_path)
        if expected["parquet_sha256"] != actual:
            raise ValueError("authorized source Parquet checksum mismatch")
        raw = pl.scan_parquet(raw_path).select("trade_id", "timestamp", "price", "quantity").head(rows).collect(engine="streaming")
        if raw.height != rows or raw["timestamp"].dtype != pl.Datetime("us", "UTC"):
            raise ValueError("owned source sample row count/timestamp contract differs")
        normalized = []
        with localcontext() as context:
            context.prec = 80
            for source_id, timestamp, price, quantity in raw.with_columns(pl.col("timestamp").cast(pl.Int64)).iter_rows():
                p, q = price*Decimal(100), quantity*Decimal(100000000)
                if p != p.to_integral_value() or q != q.to_integral_value():
                    raise ValueError("source is not exactly representable in declared ticks/lots")
                normalized.append((int(source_id), int(timestamp)*1000, int(timestamp)*1000, "BTCUSDT", int(p), int(q)))
        converted = pl.DataFrame(normalized, schema=TRADE_SCHEMA, orient="row")
        datasets["btc_sample"] = (converted, 100, 100000000, f"BTCUSDT-2025-09-first-{rows}-analytic-publication",
                                   {"raw_parquet_sha256": actual, "receipt_sha256": sha256(receipt),
                                    "raw_total_rows": expected["rows"], "raw_preparation_seconds": time.perf_counter()-started,
                                    "publication": "event-time zero-delay analytic convention; observed receive/publication unavailable",
                                    "scope": "authorized local sample, not full-month/QP-05/FIFO or live-feed qualification"})
    manifest = {"format": "gambit.event-bar-pipeline-inputs", "version": 1, "datasets": {}}
    for name, (frame, ps, qs, source_id, provenance) in datasets.items():
        path = output/(name+".parquet")
        frame.write_parquet(path, compression="zstd", row_group_size=4096)
        manifest["datasets"][name] = {"file": path.name, "sha256": sha256(path), "rows": frame.height,
                                     "price_scale": ps, "quantity_scale": qs, "source_id": source_id,
                                     "finish_as_of_ns": int(frame["available_at_ns"][-1])+1, "provenance": provenance}
    (output/"manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")


def worker(directory, dataset, mode, path, chunk, output):
    manifest = json.loads((directory/"manifest.json").read_text())["datasets"][dataset]
    source = directory/manifest["file"]
    cfg = EventBarConfig(mode, 100 if mode == "tick_count" else (400 if dataset == "synthetic" else 100000000),
                         manifest["price_scale"], manifest["quantity_scale"], tail_policy="emit", max_symbols=4,
                         max_pending_bars=1024)
    starting_peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    wall, cpu = time.perf_counter(), time.process_time()
    if sha256(source) != manifest["sha256"]:
        raise ValueError("benchmark input checksum mismatch")
    if path == "batch":
        frame = pl.read_parquet(source)
        bars = build_event_bars(frame, cfg, source_id=manifest["source_id"], source_sha256=manifest["sha256"],
                                finish_as_of_ns=manifest["finish_as_of_ns"])
        metrics = {"retained_input_rows": frame.height, "reference": "offline independent symbol partitions"}
    else:
        builder = StreamingEventBarBuilder(cfg, source_id=manifest["source_id"], source_sha256=manifest["sha256"])
        collected = []
        batches = pl.scan_parquet(source).collect_batches(chunk_size=chunk, maintain_order=True, engine="streaming")
        # Exhaust the bounded source. The installed Polars wrapper has no public
        # stop/close method; error/cancellation isolation is the worker process
        # and campaign's outer timeout, not an assumed iterator cleanup API.
        for frame in batches:
            builder.push_frame(frame)
            collected.extend(builder.drain())
        builder.finish(manifest["finish_as_of_ns"])
        collected.extend(builder.drain())
        bars, metrics = tuple(collected), builder.metrics
    frame = bars_to_frame(bars)
    downstream = frame.select("emission_index", "available_at_ns", "symbol",
                               pl.col("vwap").diff().over("symbol").alias("bar_vwap_change"))
    checksum = fingerprint_polars_frame(frame)
    downstream_checksum = fingerprint_polars_frame(downstream)
    wall, cpu = time.perf_counter()-wall, time.process_time()-cpu
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    unit = 1 if sys.platform == "darwin" else 1024
    if peak*unit > 1024**3:
        raise RuntimeError("benchmark process exceeded declared 1GiB RSS ceiling")
    result = {"dataset": dataset, "mode": mode, "path": path, "chunk_rows": chunk, "rows": manifest["rows"],
              "bars": len(bars), "input_sha256": manifest["sha256"], "configuration_sha256": cfg.configuration_sha256,
              "bar_fingerprint": checksum, "downstream_fingerprint": downstream_checksum,
              "wall_seconds": wall, "cpu_seconds": cpu, "peak_rss_bytes": peak*unit, "starting_peak_rss_bytes": starting_peak*unit,
              "metrics": metrics, "python": platform.python_version(), "polars": pl.__version__, "platform": platform.platform()}
    output.write_text(json.dumps(result, indent=2)+"\n")


def campaign(directory, output, repeats):
    if not 1 <= repeats <= 5:
        raise ValueError("benchmark repetitions must be in [1,5]")
    output.mkdir(parents=True, exist_ok=False)
    datasets = json.loads((directory/"manifest.json").read_text())["datasets"]
    trials = []
    environment = dict(os.environ, POLARS_MAX_THREADS="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
    for repeat in range(repeats):
        for dataset in datasets:
            for mode in ("tick_count", "volume"):
                for path in (("batch", "stream") if repeat % 2 == 0 else ("stream", "batch")):
                    name = f"{dataset}-{mode}-{path}-{repeat}"
                    target = output/(name+".json")
                    command = [sys.executable, str(Path(__file__).resolve()), "worker", "--directory", str(directory),
                               "--dataset", dataset, "--mode", mode, "--path", path, "--output", str(target)]
                    with (output/(name+".log")).open("w") as log:
                        subprocess.run(command, env=environment, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=120)
                    trials.append(json.loads(target.read_text()))
    summary = {}
    for dataset in datasets:
        for mode in ("tick_count", "volume"):
            selected = [t for t in trials if t["dataset"] == dataset and t["mode"] == mode]
            if len({(t["bar_fingerprint"], t["downstream_fingerprint"]) for t in selected}) != 1:
                raise RuntimeError("benchmark complete-pipeline parity failed")
            paired = {}
            for path in ("batch", "stream"):
                results = [t for t in selected if t["path"] == path]
                paired[path] = {name: statistics.median(t[name] for t in results) for name in
                                ("wall_seconds", "cpu_seconds", "peak_rss_bytes")}
            paired["stream_over_batch_wall_ratio"] = paired["stream"]["wall_seconds"]/paired["batch"]["wall_seconds"]
            paired["stream_over_batch_peak_rss_ratio"] = paired["stream"]["peak_rss_bytes"]/paired["batch"]["peak_rss_bytes"]
            paired["bars"] = selected[0]["bars"]
            paired["exact_complete_pipeline_parity"] = True
            summary[dataset+"-"+mode] = paired
    report = {"scope": "whole supported fixed-point Parquet/checksum/decode -> bars -> causal-axis feature; no cold-cache or raw-archive normalization timing claim",
              "memory_scope": "peak process RSS includes imports, source decoder and caller-owned collected bar output; core bounds are independent",
              "order": "alternating batch/stream and stream/batch", "repeats": repeats,
              "polars_input_adapter": "collect_batches is qualified at the recorded Polars version; not a stable core API dependency",
              "summary": summary, "trials": trials}
    (output/"campaign.json").write_text(json.dumps(report, indent=2)+"\n")
    print(json.dumps(summary, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("prepare")
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--rows", type=int, default=200000)
    p.add_argument("--raw-path", type=Path)
    p.add_argument("--receipt", type=Path)
    c = commands.add_parser("campaign")
    c.add_argument("--directory", type=Path, required=True)
    c.add_argument("--output", type=Path, required=True)
    c.add_argument("--repeats", type=int, default=3)
    w = commands.add_parser("worker")
    w.add_argument("--directory", type=Path, required=True)
    w.add_argument("--dataset", required=True)
    w.add_argument("--mode", choices=("tick_count", "volume"), required=True)
    w.add_argument("--path", choices=("batch", "stream"), required=True)
    w.add_argument("--chunk", type=int, default=1024)
    w.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.output, args.rows, args.raw_path, args.receipt)
    elif args.command == "campaign":
        campaign(args.directory, args.output, args.repeats)
    else:
        worker(args.directory, args.dataset, args.mode, args.path, args.chunk, args.output)


if __name__ == "__main__":
    main()
