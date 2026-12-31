"""Bounded SP-03 comparison; frozen plan and source hashes accompany results.

Run with the repository's frozen environment:
  python benchmark.py --evidence /path/to/frozen/evidence
Evidence must contain build_example_strategy_before.py and
build_example_strategy_after.py. The retained implementation patch reconstructs
the baseline in an isolated source copy. Never alter the bundled input.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import platform
import resource
import signal
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from types import ModuleType


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, default=str) + "\n")


def rss():
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return value if sys.platform == "darwin" else value * 1024


def worker(args):
    from gambit.backtest_result import _FRAME_NAMES

    helper = args.repo / "examples/notebooks/build_example_strategy.py"
    source = args.evidence / f"build_example_strategy_{args.variant}.py"
    # Preserve the module's real data origin while executing frozen contents.
    module = ModuleType("build_example_strategy")
    module.__file__ = str(helper)
    sys.modules[module.__name__] = module
    exec(compile(source.read_text(), str(helper), "exec"), module.__dict__)
    cpu_started = time.process_time()
    started = time.perf_counter()
    strategy = module.build_example_strategy(stop_pct=args.stop, ret_threshold=args.threshold)
    factory = time.perf_counter() - started
    factory_cpu = time.process_time() - cpu_started
    factory_rss = rss()
    cpu_started = time.process_time()
    started = time.perf_counter()
    result = strategy.run()
    engine = time.perf_counter() - started
    engine_cpu = time.process_time() - cpu_started
    run_rss = rss()
    frames = {}
    for name in _FRAME_NAMES:
        frame = getattr(result, name)
        buffer = io.BytesIO()
        frame.write_ipc(buffer)
        frames[name] = dict(rows=frame.height, sha256=hashlib.sha256(buffer.getvalue()).hexdigest())
    assert strategy.account.trade_count == result.trades.height
    if (args.stop, args.threshold) == (-.002, .002):
        assert result.trades.height == 20
    write(args.evidence / f"{args.job}.json", dict(
        variant=args.variant, case=args.case, pair=args.pair, cwd=str(Path.cwd()),
        helper_file=module.__file__, frozen_source_sha256=digest(source),
        stop_pct=args.stop, ret_threshold=args.threshold, factory_seconds=factory,
        factory_cpu_seconds=factory_cpu, engine_seconds=engine, engine_cpu_seconds=engine_cpu,
        total_seconds=factory + engine, total_cpu_seconds=factory_cpu + engine_cpu,
        factory_high_water_rss_bytes=factory_rss, run_high_water_rss_bytes=run_rss,
        worker_peak_rss_bytes=rss(), trades=result.trades.height, frames=frames,
    ))


def supervised(args, job, cwd, campaign_started):
    import psutil

    command = [sys.executable, str(Path(__file__).resolve()), "--repo", str(args.repo),
               "--evidence", str(args.evidence), "--job", job["job"], "--variant", job["variant"],
               "--case", job["case"], "--pair", str(job["pair"]),
               "--stop", str(job["stop"]), "--threshold", str(job["threshold"])]
    maximum = 0
    started = time.monotonic()
    with (args.evidence / f"{job['job']}.log").open("w") as log:
        process = subprocess.Popen(command, cwd=cwd, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            while process.poll() is None:
                try:
                    parent = psutil.Process(process.pid)
                    current = parent.memory_info().rss + sum(p.memory_info().rss for p in parent.children(recursive=True))
                    maximum = max(maximum, current)
                    if current > 512 * 1024**2 or time.monotonic() - started > 60 or time.monotonic() - campaign_started > 300:
                        raise RuntimeError("declared watchdog ceiling exceeded")
                except psutil.NoSuchProcess:
                    pass
                time.sleep(.025)
            if process.returncode:
                raise RuntimeError(f"worker exit {process.returncode}")
        except BaseException as exc:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
            write(args.evidence / "failure.json", dict(job=job, error=repr(exc), sampled_peak_rss_bytes=maximum))
            raise
    return dict(job=job["job"], worker_wall_seconds=time.monotonic() - started, sampled_peak_rss_bytes=maximum)


def parent(args):
    import gambit.compute_pnl as native
    import numpy as np
    import polars as pl

    helper = args.repo / "examples/notebooks/build_example_strategy.py"
    data = helper.parent / "data/AAPL.csv.gz"
    sources = [args.repo / f"src/gambit/{name}.py" for name in
               ["strategy", "account", "account_rollback", "contract_pnl", "execution_identity", "backtest_result", "pq_utils"]]
    sources += [helper, data, Path(native.__file__)]
    jobs = []
    for case, count in [("root", 10), ("notebooks", 5)]:
        for pair in range(count):
            for variant in (["before", "after"] if pair % 2 == 0 else ["after", "before"]):
                jobs.append(dict(job=f"{case}-{pair}-{variant}", case=case, pair=pair,
                                 variant=variant, stop=-.002, threshold=.002))
    for pair, (stop, threshold) in enumerate([(-.003, .001), (-.001, .004)]):
        for variant in ["before", "after"]:
            jobs.append(dict(job=f"parameters-{pair}-{variant}", case="parameters", pair=pair,
                             variant=variant, stop=stop, threshold=threshold))
    jobs.append(dict(job="foreign-after", case="foreign", pair=0, variant="after", stop=-.002, threshold=.002))
    plan = dict(date="2026-12-30", revision="c387de4", python=sys.version, platform=platform.platform(),
                numpy=np.__version__, polars=pl.__version__, workers=len(jobs),
                sources={str(path.relative_to(args.repo)): digest(path) for path in sources},
                variants={v: digest(args.evidence / f"build_example_strategy_{v}.py") for v in ["before", "after"]},
                harness_sha256=digest(Path(__file__)), jobs=jobs,
                worker_timeout_seconds=60, rss_ceiling_bytes=512 * 1024**2, campaign_timeout_seconds=300,
                timer_boundary="factory and engine measured separately; imports precede timing; frame exports follow timing")
    assert plan["variants"]["before"] == "653721427fed74c7648616ccdf360a8dc4f04232dedf3a0db8f03e411b302cf0"
    assert plan["variants"]["after"] == digest(helper)
    assert digest(data) == "1df918ee9249a368cbe9efee095c114d0c6af31959e7e646094001ea3a870c54"
    write(args.evidence / "plan.json", plan)
    records, progress = [], []
    campaign_started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="gambit-sp03-foreign-") as foreign:
        (Path(foreign) / "AAPL.csv.gz").write_bytes(b"misleading unrelated input")
        for job in jobs:
            cwd = helper.parent if job["case"] == "notebooks" else Path(foreign) if job["case"] == "foreign" else args.repo
            progress.append(supervised(args, job, cwd, campaign_started))
            records.append(json.loads((args.evidence / f"{job['job']}.json").read_text()))
            write(args.evidence / "progress.json", progress)
            print(job["job"], flush=True)
    for candidate in [r for r in records if r["variant"] == "after" and r["case"] != "foreign"]:
        baseline = next(r for r in records if r["variant"] == "before" and (r["case"], r["pair"]) == (candidate["case"], candidate["pair"]))
        assert baseline["frames"] == candidate["frames"]
    reference = next(r for r in records if r["case"] == "root" and r["variant"] == "after")
    assert reference["frames"] == records[-1]["frames"]
    summary = []
    for case in ["root", "notebooks"]:
        row = dict(case=case)
        for variant in ["before", "after"]:
            workers = [r for r in records if r["case"] == case and r["variant"] == variant]
            row[variant] = dict(workers=len(workers))
            for metric in ["factory_seconds", "engine_seconds", "total_seconds", "factory_cpu_seconds", "engine_cpu_seconds",
                           "total_cpu_seconds", "factory_high_water_rss_bytes", "run_high_water_rss_bytes", "worker_peak_rss_bytes"]:
                values = [r[metric] for r in workers]
                row[variant][metric] = dict(median=statistics.median(values), minimum=min(values), maximum=max(values))
        row["factory_reduction_percent"] = 100 * (1 - row["after"]["factory_seconds"]["median"] / row["before"]["factory_seconds"]["median"])
        summary.append(row)
    assert all(digest(args.repo / name) == expected for name, expected in plan["sources"].items())
    assert digest(Path(__file__)) == plan["harness_sha256"]
    write(args.evidence / "results.json", dict(status="completed", workers=len(records), complete_frame_parity=True,
          source_input_harness_unchanged=True, elapsed_seconds=time.monotonic() - campaign_started,
          summary=summary, records=records))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--job")
    parser.add_argument("--variant", choices=["before", "after"])
    parser.add_argument("--case", choices=["root", "notebooks", "parameters", "foreign"], default="root")
    parser.add_argument("--pair", type=int, default=0)
    parser.add_argument("--stop", type=float, default=-.002)
    parser.add_argument("--threshold", type=float, default=.002)
    arguments = parser.parse_args()
    sys.path.insert(0, str(arguments.repo / "src"))
    if arguments.job:
        worker(arguments)
    else:
        parent(arguments)
