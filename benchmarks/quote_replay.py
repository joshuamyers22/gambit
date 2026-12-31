"""Bounded synthetic QP-05 pipeline campaign; no statistical inference.

Includes manifest load, both checksum passes, merge/book/clock/projection/native
execution and receipt construction. Compares equivalent 17/1024-row batching.
Source generation is excluded from timing. Derived configuration identities are
persisted alongside the original on-disk manifest identity.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import platform
import resource
import statistics
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

from gambit.quote_replay import QuoteTradeCorpus, run_quote_trade_replay


def worker(root: Path, chunk: int) -> None:
    wall, cpu = time.perf_counter(), time.process_time()
    original = QuoteTradeCorpus.load(root)
    if sum(s.rows for s in original.manifest.sources) > 100000:
        raise ValueError("benchmark worker is limited to 100000 records")
    effective = replace(original, manifest=replace(original.manifest, limits=replace(original.manifest.limits, batch_rows=chunk)))
    result = run_quote_trade_replay(effective, cash=1000000, target_lots=3, rebalance_events=1000)
    elapsed, cpu_elapsed = time.perf_counter() - wall, time.process_time() - cpu
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == "darwin" else 1024)
    if rss > 1024**3:
        raise RuntimeError("RSS budget exceeded")
    print(json.dumps({"wall_seconds": elapsed, "cpu_seconds": cpu_elapsed, "rss_bytes": rss,
                      "rows_per_second": result["replay"]["processed"] / elapsed,
                      "original_manifest_sha256": original.manifest.manifest_sha256,
                      "effective_manifest": effective.manifest.payload, "chunk": chunk,
                      "engine_config": result["engine_config"],
                      "native_result_sha256": result["native_result_sha256"], "receipt": result["replay"]}, sort_keys=True))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    p.add_argument("--rows", type=int, default=100000)
    p.add_argument("--pairs", type=int, default=3)
    p.add_argument("--worker", type=int, choices=(17, 1024))
    args = p.parse_args()
    if args.worker:
        worker(args.output, args.worker)
        return
    if not 2 <= args.rows <= 100000 or args.rows % 2 or not 1 <= args.pairs <= 3:
        p.error("require even rows 2..100000 and pairs 1..3")
    args.output.mkdir()
    example = Path(__file__).resolve().parents[1] / "examples/research/quote_replay.py"
    spec = importlib.util.spec_from_file_location("qp05_example", example)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    corpus = module.create_corpus(args.output / "corpus", args.rows // 2)
    measurements = []
    for pair in range(args.pairs):
        for chunk in ((17, 1024) if pair % 2 == 0 else (1024, 17)):
            completed = subprocess.run([sys.executable, __file__, str(corpus.root), "--worker", str(chunk)],
                                       check=True, capture_output=True, text=True, timeout=120)
            measurement = json.loads(completed.stdout)
            measurement["pair"] = pair
            measurements.append(measurement)
            (args.output / "measurements.json").write_text(json.dumps(measurements, indent=2, sort_keys=True) + "\n")
    identities = {(m["native_result_sha256"], m["receipt"]["projection_sha256"], m["receipt"]["origins_sha256"]) for m in measurements}
    if len(identities) != 1 or any(m["receipt"]["processed"] != args.rows for m in measurements):
        raise RuntimeError("pipeline chunk invariance failed")
    summary = {"synthetic_only": True, "rows": args.rows, "pairs": args.pairs, "python": platform.python_version(),
               "platform": platform.platform(), "fanout": 1, "compression": "unsupported",
               "measurements": {str(c): {"median_wall_seconds": statistics.median(m["wall_seconds"] for m in measurements if m["chunk"] == c),
                                         "maximum_rss_bytes": max(m["rss_bytes"] for m in measurements if m["chunk"] == c)} for c in (17, 1024)}}
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps(summary, sort_keys=True))


if __name__ == "__main__":
    main()
