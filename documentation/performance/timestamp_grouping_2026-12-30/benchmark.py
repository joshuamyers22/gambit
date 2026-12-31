"""Bounded SP-01 admission comparison; see verification.md for the frozen plan.

Run with the repository's frozen environment, outside other builds/tests:
  python benchmark.py --evidence /path/to/evidence
Evidence must contain contract_pnl_before.py and contract_pnl_after.py. The
former is reproducible by reversing implementation.patch on the latter.
"""
from __future__ import annotations

import argparse
import cProfile
import hashlib
import importlib.util
import io
import json
import os
import platform
import pstats
import resource
import signal
import statistics
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, indent=2, default=str) + "\n")


def peak_rss():
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return value if sys.platform == "darwin" else value * 1024


def frame_hash(frame):
    buffer = io.BytesIO()
    frame.write_ipc(buffer)
    return hashlib.sha256(buffer.getvalue()).hexdigest()


def worker(args):
    import numpy as np

    import gambit.account as account_module
    from gambit.pq_types import Contract, ContractGroup, MarketOrder, Trade

    source = args.evidence / f"contract_pnl_{args.variant}.py"
    # Both variants use the same complete Account path and dependencies. Replace
    # only its ContractPNL binding with the corresponding frozen source module.
    name = "gambit._sp01_frozen_contract_pnl"
    spec = importlib.util.spec_from_file_location(name, source)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    account_module.ContractPNL = module.ContractPNL
    result = dict(variant=args.variant, mode=args.mode, n=args.n, pair=args.pair,
                  source_sha256=digest(source))
    if args.mode == "example":
        sys.path.insert(0, str(args.repo / "examples/notebooks"))
        from build_example_strategy import build_example_strategy

        from gambit.backtest_result import _FRAME_NAMES
        strategy = build_example_strategy()
        backtest = strategy.run()
        result["frames"] = {name: frame_hash(getattr(backtest, name)) for name in _FRAME_NAMES}
        result["trades"] = backtest.trades.height
    else:
        runs = []
        profile = cProfile.Profile() if args.mode == "profile" else None
        for repeat in range(1 if profile else 3):
            group = ContractGroup.get(f"sp01-{args.n}-{repeat}")
            contract = Contract.create(f"SP01-{args.n}-{repeat}", group)
            stamps = np.datetime64("2026-01-05T09:30", "ns") + np.arange(args.n) * np.timedelta64(1, "s")
            account = account_module.Account([group], stamps, lambda *_: 100.0,
                                              SimpleNamespace(), starting_equity=1e6)
            trades = [Trade(contract, MarketOrder(contract=contract, timestamp=stamp, qty=1 if i % 2 == 0 else -1),
                            stamp, 1 if i % 2 == 0 else -1, 100.0) for i, stamp in enumerate(stamps)]
            if profile:
                profile.enable()
            cpu_started = time.process_time()
            started = time.perf_counter()
            if args.mode == "stream":
                for trade in trades:
                    account.add_trades([trade])
            else:
                account.add_trades(trades)
            elapsed = time.perf_counter() - started
            cpu = time.process_time() - cpu_started
            if profile:
                profile.disable()
            admission_peak = peak_rss()
            assert account.trade_count == args.n
            assert account.equity(stamps[-1]) == 1e6
            assert account.position(group, stamps[-1]) == args.n % 2
            # Export only after the final admission, keeping earlier dataframe
            # allocations out of subsequent timing and admission RSS samples.
            frames = {}
            if profile or repeat == 2:
                frames = {"trades": frame_hash(account.df_trades()),
                          "contract_pnl": frame_hash(account.symbol_pnls[contract.symbol].df()),
                          "detailed_pnl": frame_hash(account.df_pnl()),
                          "account_pnl": frame_hash(account.df_account_pnl())}
            runs.append(dict(seconds=elapsed, cpu_seconds=cpu,
                             admission_high_water_rss_bytes=admission_peak, frames=frames))
        result["runs"] = runs
        if profile:
            rows = [dict(file=k[0], line=k[1], function=k[2], calls=v[1],
                         self_seconds=v[2], cumulative_seconds=v[3])
                    for k, v in pstats.Stats(profile).stats.items()]
            result["profile"] = sorted(rows, key=lambda row: row["cumulative_seconds"], reverse=True)[:25]
            profile.dump_stats(str(args.evidence / f"{args.variant}.pstats"))
    result["worker_peak_rss_bytes"] = peak_rss()
    write(args.evidence / f"{args.job}.json", result)


def supervised(args, job, campaign_start):
    import psutil
    command = [sys.executable, str(Path(__file__).resolve()), "--repo", str(args.repo),
               "--evidence", str(args.evidence), "--job", job["job"], "--variant", job["variant"],
               "--mode", job["mode"], "--n", str(job["n"]), "--pair", str(job["pair"])]
    started = time.monotonic()
    maximum = 0
    with (args.evidence / f"{job['job']}.log").open("w") as log:
        process = subprocess.Popen(command, cwd=args.repo, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            while process.poll() is None:
                try:
                    parent = psutil.Process(process.pid)
                    rss = parent.memory_info().rss + sum(child.memory_info().rss for child in parent.children(recursive=True))
                    maximum = max(maximum, rss)
                    if rss > 512 * 1024**2 or time.monotonic() - started > 60 or time.monotonic() - campaign_start > 300:
                        raise RuntimeError("watchdog ceiling exceeded")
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
    return dict(**job, worker_wall_seconds=time.monotonic() - started, sampled_peak_rss_bytes=maximum)


def parent(args):
    import gambit.compute_pnl as native
    import numpy as np
    import polars as pl
    sources = [args.repo / f"src/gambit/{name}" for name in
               ["account.py", "contract_pnl.py", "execution_snapshots.py", "pq_types.py", "strategy.py", "compute_pnl.pyx"]]
    sources.append(Path(native.__file__))
    plan = dict(date="2026-12-30", python=sys.version, platform=platform.platform(),
                machine=platform.machine(), numpy=np.__version__, polars=pl.__version__,
                sources={str(path.relative_to(args.repo)): digest(path) for path in sources},
                variants={variant: digest(args.evidence / f"contract_pnl_{variant}.py") for variant in ["before", "after"]},
                worker_timeout_seconds=60, campaign_timeout_seconds=300, rss_ceiling_bytes=512 * 1024**2,
                repeats_per_worker=3, allocation_scope="worker including setup, all repeats, and untimed evidence exports")
    plan["control_confirmation"] = args.control_confirmation
    assert plan["variants"]["after"] == digest(args.repo / "src/gambit/contract_pnl.py")
    assert plan["variants"]["before"] == "5b89e858863fa27dd5e73f22d23793cf75172c312ac7719859300d2bcd72c58b"
    jobs = []
    for mode, sizes in [("bulk", [128, 256, 512, 1024]), ("stream", [125, 250, 500])]:
        for n in sizes:
            for pair in range(10 if n == 1024 else 5):
                for variant in (["before", "after"] if pair % 2 == 0 else ["after", "before"]):
                    jobs.append(dict(job=f"{mode}-{n}-{pair}-{variant}", mode=mode, n=n, pair=pair, variant=variant))
    for mode, n in [("profile", 1024), ("example", 0)]:
        for variant in ["before", "after"]:
            jobs.append(dict(job=f"{mode}-{variant}", mode=mode, n=n, pair=0, variant=variant))
    if args.control_confirmation:
        jobs = [dict(job=f"stream-500-{pair}-{variant}", mode="stream", n=500, pair=pair, variant=variant)
                for pair in range(10)
                for variant in (["before", "after"] if pair % 2 == 0 else ["after", "before"])]
    plan["jobs"] = jobs
    write(args.evidence / "plan.json", plan)
    started = time.monotonic()
    progress = []
    records = []
    for job in jobs:
        progress.append(supervised(args, job, started))
        records.append(json.loads((args.evidence / f"{job['job']}.json").read_text()))
        write(args.evidence / "progress.json", progress)
        print(job["job"], flush=True)
    for mode in ["bulk", "stream", "profile", "example"]:
        before = [r for r in records if r["mode"] == mode and r["variant"] == "before"]
        after = [r for r in records if r["mode"] == mode and r["variant"] == "after"]
        for left, right in zip(before, after, strict=True):
            assert (left["n"], left["pair"]) == (right["n"], right["pair"])
            if mode == "example":
                assert left["frames"] == right["frames"]
            else:
                assert [r["frames"] for r in left["runs"]] == [r["frames"] for r in right["runs"]]
    summary = []
    for mode, sizes in [("bulk", [128, 256, 512, 1024]), ("stream", [125, 250, 500])]:
        for n in sizes:
            if not any(r["mode"] == mode and r["n"] == n for r in records):
                continue
            row = dict(mode=mode, n=n)
            for variant in ["before", "after"]:
                workers = [r for r in records if r["mode"] == mode and r["n"] == n and r["variant"] == variant]
                # Fresh worker is the sampling unit; summarize its three repeats.
                times = [statistics.median(r["seconds"] for r in w["runs"]) for w in workers]
                cpus = [statistics.median(r["cpu_seconds"] for r in w["runs"]) for w in workers]
                rss = [w["worker_peak_rss_bytes"] for w in workers]
                admission = [max(r["admission_high_water_rss_bytes"] for r in w["runs"]) for w in workers]
                row[variant] = dict(workers=len(workers), median_seconds=statistics.median(times),
                                    min_seconds=min(times), max_seconds=max(times),
                                    median_cpu_seconds=statistics.median(cpus),
                                    median_worker_peak_rss_bytes=statistics.median(rss), max_worker_peak_rss_bytes=max(rss),
                                    median_admission_high_water_rss_bytes=statistics.median(admission))
            row["wall_reduction_percent"] = 100 * (1 - row["after"]["median_seconds"] / row["before"]["median_seconds"])
            summary.append(row)
    assert all(digest(args.repo / path) == value for path, value in plan["sources"].items())
    write(args.evidence / "results.json", dict(status="completed", workers=len(records),
          complete_frame_parity=True, sources_unchanged=True, elapsed_seconds=time.monotonic() - started,
          summary=summary, records=records))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--job")
    parser.add_argument("--variant", choices=["before", "after"])
    parser.add_argument("--mode", choices=["bulk", "stream", "profile", "example"])
    parser.add_argument("--n", type=int, default=0)
    parser.add_argument("--pair", type=int, default=0)
    parser.add_argument("--control-confirmation", action="store_true",
                        help="Run the predeclared ten-pair streamed-500 control confirmation only")
    arguments = parser.parse_args()
    sys.path.insert(0, str(arguments.repo / "src"))
    if arguments.job:
        worker(arguments)
    else:
        parent(arguments)
