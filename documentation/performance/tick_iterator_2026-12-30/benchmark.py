"""SP-05 actual-extension pipeline comparison; see verification.md for bounds."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import resource
import signal
import statistics
import subprocess
import sys
import threading
import time
from pathlib import Path

COUNT = 1_048_576
BATCH = 4096
CAPACITY = 65536


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2, default=str) + "\n")


def peak_rss():
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return value if sys.platform == "darwin" else value * 1024


def supervise(command, cwd, log, *, timeout=60, memory=512, started=None, env=None):
    """Bound aggregate process RSS/time; retain failure instead of retrying."""
    import psutil

    before = time.monotonic()
    maximum = 0
    with log.open("w") as stream:
        process = subprocess.Popen(command, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT,
                                   start_new_session=True, env=env)
        try:
            while process.poll() is None:
                try:
                    parent = psutil.Process(process.pid)
                    current = parent.memory_info().rss + sum(p.memory_info().rss for p in parent.children(recursive=True))
                    maximum = max(maximum, current)
                    if (current > memory * 1024**2 or time.monotonic() - before > timeout
                            or started is not None and time.monotonic() - started > 300):
                        raise RuntimeError("declared watchdog ceiling exceeded")
                except psutil.NoSuchProcess:
                    pass
                time.sleep(.025)
            if process.returncode:
                raise RuntimeError(f"worker exit {process.returncode}; see {log.name}")
        except BaseException as error:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
            write(log.with_suffix(".failure.json"), dict(command=command, error=repr(error), sampled_peak_rss_bytes=maximum))
            raise
    return dict(wall_seconds=time.monotonic() - before, sampled_peak_rss_bytes=maximum, returncode=process.returncode)


def compare(actual, expected):
    assert actual.keys() == expected.keys()
    for key, value in expected.items():
        if isinstance(value, int):
            assert actual[key] == value, key
        else:
            assert math.isclose(actual[key], value, rel_tol=1e-12, abs_tol=1e-12), key


def dataset(args):
    import numpy as np

    from gambit.factor_cache import TICK_DTYPE

    sys.path.insert(0, str(args.repo / "benchmarks"))
    from crypto_tick_parity import PythonTickProcessor

    index = np.arange(COUNT, dtype=np.uint64)
    ids = np.arange(args.ids, dtype=np.uint32) * np.uint32(104729)
    ids[-1] = np.iinfo(np.uint32).max
    records = np.zeros(COUNT, dtype=TICK_DTYPE)
    records["sequence"] = index
    records["event_time_ns"] = index.astype(np.int64) * 1000
    records["receive_time_ns"] = records["event_time_ns"] + (index % 17 + 1).astype(np.int64) * 10
    records["price"] = 100 + (index % 257).astype(float) / 16
    records["price"][::4093] = 0
    records["quantity"] = (index % 31).astype(float) / 8
    records["bid"] = records["price"] - .25
    records["ask"] = records["price"] + .25
    records["instrument_id"] = ids[index % args.ids]
    oracle = PythonTickProcessor()
    for offset in range(0, COUNT, BATCH):
        oracle.process(records[offset:offset + BATCH])
    raw = memoryview(records).cast("B")
    path = args.evidence / f"input-{args.ids}.bin"
    with path.open("xb") as stream:
        assert stream.write(raw) == len(raw)
    write(path.with_suffix(".json"), dict(events=COUNT, bytes=len(raw), instruments=args.ids,
          instrument_ids_sha256=hashlib.sha256(ids.tobytes()).hexdigest(),
          sha256=hashlib.sha256(raw).hexdigest(), expected=oracle.snapshot,
          oracle_source_sha256=digest(args.repo / "benchmarks/crypto_tick_parity.py")))


def ring_replay(records, processor, native, np):
    ring = native.TickRing(CAPACITY)
    publication = np.zeros((len(records) + BATCH - 1) // BATCH, dtype=np.int64)
    ages = []
    errors = []
    stop = threading.Event()

    def produce():
        try:
            for offset in range(0, len(records), BATCH):
                count = min(BATCH, len(records) - offset)
                while ring.capacity - ring.depth < count:
                    if stop.is_set():
                        return
                    time.sleep(0)
                publication[offset // BATCH] = time.perf_counter_ns()
                assert ring.push_batch(records[offset:offset + count]) == count
        except BaseException as error:
            errors.append(repr(error))
            stop.set()
        finally:
            ring.close()

    def consume():
        consumed = boundary = 0
        try:
            while consumed < len(records):
                count = ring.wait_process_batch(processor, BATCH, spin_count=256, timeout_seconds=.001,
                                                backoff_count=0, maximum_backoff_seconds=0.)
                consumed += count
                now = time.perf_counter_ns()
                while boundary < len(publication) and consumed >= min((boundary + 1) * BATCH, len(records)):
                    assert publication[boundary] > 0
                    ages.append(int(now - publication[boundary]))
                    boundary += 1
                if not count and ring.metrics["closed"] and not ring.depth:
                    break
            assert consumed == len(records)
        except BaseException as error:
            errors.append(repr(error))
            stop.set()
            ring.close()

    consumer, producer = threading.Thread(target=consume), threading.Thread(target=produce)
    consumer.start()
    producer.start()
    producer.join()
    consumer.join()
    assert not errors, errors
    metrics = ring.metrics
    assert metrics["pushed"] == metrics["popped"] == len(records)
    assert metrics["dropped"] == metrics["depth"] == 0 and metrics["closed"]
    assert len(ages) == len(publication)
    return metrics, dict(samples=len(ages), median_ns=float(np.median(ages)),
                         p99_ns=float(np.percentile(ages, 99)), maximum_ns=max(ages))


def worker(args):
    import gambit._factor_cache as native
    import numpy as np

    from gambit.factor_cache import TICK_DTYPE

    build = json.loads((args.evidence / args.variant / "build.json").read_text())
    assert digest(Path(native.__file__)) == build["native_sha256"]
    spec = json.loads((args.evidence / f"input-{args.ids}.json").read_text())
    cpu_started, started = time.process_time(), time.perf_counter()
    records = np.fromfile(args.evidence / f"input-{args.ids}.bin", dtype=TICK_DTYPE)
    assert len(records) == spec["events"]
    assert hashlib.sha256(memoryview(records).cast("B")).hexdigest() == spec["sha256"]
    loaded_seconds = time.perf_counter() - started
    processor = native.TickFactorProcessor()
    replay_cpu, replay_started = time.process_time(), time.perf_counter()
    if args.api == "direct":
        assert processor.process_batch(records) == len(records)
        metrics = age = None
    else:
        metrics, age = ring_replay(records, processor, native, np)
    replay_seconds = time.perf_counter() - replay_started
    replay_cpu_seconds = time.process_time() - replay_cpu
    snapshot = processor.snapshot
    compare(snapshot, spec["expected"])
    output = dict(input_sha256=spec["sha256"], snapshot=snapshot, ring_metrics=metrics, batch_queue_age=age)
    write(args.evidence / f"{args.job}.output.json", output)
    seconds = time.perf_counter() - started
    cpu_seconds = time.process_time() - cpu_started
    write(args.evidence / f"{args.job}.json", dict(
        variant=args.variant, api=args.api, instruments=args.ids, pair=args.pair,
        native_sha256=build["native_sha256"], events=len(records), **output,
        complete_seconds=seconds, complete_cpu_seconds=cpu_seconds,
        complete_events_per_second=len(records) / seconds, load_hash_seconds=loaded_seconds,
        replay_seconds=replay_seconds, replay_cpu_seconds=replay_cpu_seconds,
        replay_events_per_second=len(records) / replay_seconds, peak_rss_bytes=peak_rss(),
    ))


def campaign(args):
    import numpy as np

    files = [args.repo / name for name in ["src/gambit/cpp/factor_cache/tick_ring.cpp",
             "src/gambit/cpp/factor_cache/spsc_ring.hpp", "benchmarks/crypto_tick_parity.py"]]
    builds = {variant: json.loads((args.evidence / variant / "build.json").read_text()) for variant in ["before", "after"]}
    assert builds["before"]["compile_args"] == builds["after"]["compile_args"] == ["-std=c++11", "-O3"]
    assert not any(build["sanitized"] for build in builds.values())
    jobs = [dict(api=api, ids=ids, pair=pair, variant=variant, job=f"{api}-{ids}-{pair}-{variant}")
            for api in ["direct", "ring"] for ids in [1, 8, 4096]
            for pair in range(10 if ids == 8 else 5)
            for variant in (["before", "after"] if pair % 2 == 0 else ["after", "before"])]
    plan = dict(revision="950934e", date="2026-12-30", python=sys.version, numpy=np.__version__,
                platform=platform.platform(), events=COUNT, batch=BATCH, capacity=CAPACITY,
                spin_count=256, timeout_seconds=.001, backoff_count=0,
                builds=builds, sources={str(p.relative_to(args.repo)): digest(p) for p in files},
                harness_sha256=digest(Path(__file__)), jobs=jobs,
                worker_timeout_seconds=60, rss_ceiling_bytes=512 * 1024**2, campaign_timeout_seconds=300)
    write(args.evidence / "plan.json", plan)
    started = time.monotonic()
    progress, records = [], []
    for ids in [1, 8, 4096]:
        command = [sys.executable, str(Path(__file__).resolve()), "dataset", "--repo", str(args.repo),
                   "--evidence", str(args.evidence), "--ids", str(ids)]
        progress.append(supervise(command, args.repo, args.evidence / f"prepare-{ids}.log", started=started))
    for job in jobs:
        command = [str(args.evidence / job["variant"] / "python"), str(Path(__file__).resolve()), "worker",
                   "--repo", str(args.repo), "--evidence", str(args.evidence), "--job", job["job"],
                   "--variant", job["variant"], "--api", job["api"], "--ids", str(job["ids"]), "--pair", str(job["pair"])]
        progress.append(dict(job=job["job"], **supervise(command, args.repo, args.evidence / f"{job['job']}.log", started=started)))
        records.append(json.loads((args.evidence / f"{job['job']}.json").read_text()))
        write(args.evidence / "progress.json", progress)
        print(job["job"], flush=True)
    for row in [r for r in records if r["variant"] == "after"]:
        before = next(r for r in records if r["variant"] == "before" and
                      (r["api"], r["instruments"], r["pair"]) == (row["api"], row["instruments"], row["pair"]))
        assert before["snapshot"] == row["snapshot"] and before["input_sha256"] == row["input_sha256"]
    summary = []
    for api in ["direct", "ring"]:
        for ids in [1, 8, 4096]:
            entry = dict(api=api, instruments=ids)
            for variant in ["before", "after"]:
                values = [r for r in records if r["api"] == api and r["instruments"] == ids and r["variant"] == variant]
                entry[variant] = dict(workers=len(values))
                for metric in ["complete_seconds", "complete_cpu_seconds", "complete_events_per_second", "load_hash_seconds",
                               "replay_seconds", "replay_cpu_seconds", "replay_events_per_second", "peak_rss_bytes"]:
                    items = [r[metric] for r in values]
                    entry[variant][metric] = dict(median=statistics.median(items), minimum=min(items), maximum=max(items))
                if api == "ring":
                    entry[variant]["batch_queue_age"] = {key: statistics.median(r["batch_queue_age"][key] for r in values)
                                                         for key in ["median_ns", "p99_ns", "maximum_ns"]}
            summary.append(entry)
    assert digest(Path(__file__)) == plan["harness_sha256"]
    assert all(digest(args.repo / name) == value for name, value in plan["sources"].items())
    write(args.evidence / "results.json", dict(status="completed", workers=len(records), exact_snapshot_parity=True,
          sources_unchanged=True, elapsed_seconds=time.monotonic() - started, summary=summary, records=records))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["campaign", "dataset", "worker"])
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--variant", choices=["before", "after"])
    parser.add_argument("--api", choices=["direct", "ring"], default="direct")
    parser.add_argument("--ids", type=int, default=8)
    parser.add_argument("--pair", type=int, default=0)
    parser.add_argument("--job", default="smoke")
    args = parser.parse_args()
    if args.mode != "worker":
        sys.path.insert(0, str(args.repo / "src"))
    {"campaign": campaign, "dataset": dataset, "worker": worker}[args.mode](args)
