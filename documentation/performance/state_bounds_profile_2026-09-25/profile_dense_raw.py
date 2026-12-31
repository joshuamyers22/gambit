"""Bounded diagnostic sampling of repeated, prepared dense FIFO replays.

Run with Gambit's Python: profile_dense.py REPO NEW_OUTPUT_DIRECTORY.
This is an evidence script, not an acceptance or throughput benchmark.
"""

import hashlib
import json
import resource
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
sys.path.insert(0, str(ROOT / "benchmarks"))

from controlled_replay import identity, observe_conditions  # noqa: E402
from replay_contract import EXPECTED, digest, workload, write_json  # noqa: E402
from top_of_book_backtest import make_queue_events, reconcile  # noqa: E402

from gambit.tick_backtest import TopOfBookBacktester  # noqa: E402

NATIVE_SHA = "9bb6074a0149a302edd4a1f8ab3063f3ae830b15418342738dcacfde450ffb39"
SOURCE_SHA = "f105edf624b52419ce35d1951f3554842b9f0168eb83cbb0c857812f1eeaca37"


def result_controls(result, input_hash):
    hashed = hashlib.sha256()
    for name in ("positions", "orders", "fills", "queues"):
        hashed.update(memoryview(result[name]).cast("B"))
    scalars = {name: result[name] for name in ("processed", "cash", "equity", "net_pnl", "total_fees")}
    hashed.update(json.dumps(scalars, sort_keys=True).encode())
    return dict(input_sha256=input_hash, result_sha256=hashed.hexdigest(),
                order_count=len(result["orders"]), fill_count=len(result["fills"]))


def worker():
    spec = workload("fifo-2m-dense-v1")
    observed = identity()
    assert observed["native_extension_sha256"] == NATIVE_SHA
    assert observed["files"]["src/gambit/cpp/factor_cache/top_of_book_backtest.cpp"] == SOURCE_SHA
    chunks = []
    hashed = hashlib.sha256()
    for offset in range(0, spec["ticks"], spec["chunk_size"]):
        data = make_queue_events(offset, min(spec["chunk_size"], spec["ticks"] - offset), seed=spec["seed"])
        data.setflags(write=False)
        hashed.update(memoryview(data).cast("B"))
        chunks.append(data)
    input_hash = hashed.hexdigest()
    assert input_hash == EXPECTED[spec["scenario"]]["input_sha256"]

    def replay():
        before = time.monotonic_ns()
        engine = TopOfBookBacktester(**spec["configuration"])
        initialized = time.monotonic_ns()
        for events in chunks:
            assert engine.process_queue_batch(events) == len(events)
        processed = time.monotonic_ns()
        result = engine.result()
        materialized = time.monotonic_ns()
        assert result["processed"] == spec["ticks"]
        assert result_controls(result, input_hash) == EXPECTED[spec["scenario"]]
        verified = time.monotonic_ns()
        return result, dict(initialization_ns=initialized - before, processing_ns=processed - initialized,
                            materialization_ns=materialized - processed, hash_verification_ns=verified - materialized)

    result, warm = replay()
    reconcile(result, spec["configuration"]["cash"])
    result = None
    write_json(OUT / "ready.json", dict(identity=observed, workload=spec, controls=EXPECTED[spec["scenario"]],
                                        script_sha256=digest(Path(__file__)), warmup=warm,
                                        prepared_bytes=sum(c.nbytes for c in chunks)))
    deadline = time.monotonic() + 15
    while not (OUT / "go").exists():
        if time.monotonic() > deadline:
            raise TimeoutError("sampler failed to start")
        time.sleep(.01)
    started = time.monotonic()
    repetitions = []
    while not (OUT / "stop").exists():
        if time.monotonic() - started > 35:
            raise TimeoutError("sampler did not stop worker")
        result = None
        result, timing = replay()
        repetitions.append(timing)
    assert repetitions
    reconcile(result, spec["configuration"]["cash"])
    # Verify that native calls did not modify any prepared input bytes.
    hashed = hashlib.sha256()
    for data in chunks:
        hashed.update(memoryview(data).cast("B"))
    assert hashed.hexdigest() == input_hash
    write_json(OUT / "worker-result.json", dict(diagnostic_only=True, status="ok", repetitions=repetitions,
                                                completed_replays=len(repetitions),
                                                processed_records=spec["ticks"] * len(repetitions),
                                                controls=EXPECTED[spec["scenario"]],
                                                every_replay_controls_matched=True,
                                                first_last_ledger_reconciled=True, input_unchanged=True,
                                                peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))


def parent():
    OUT.mkdir(parents=True, exist_ok=False)
    record = dict(diagnostic_only=True, conditions_before=observe_conditions(),
                  limitations=["repeated prepared dense corpus; different cache and allocation conditions from streamed replay",
                               "includes initialization, materialization, result hashing and object cleanup between replays",
                               "sampling observations are not hardware cycle or branch-miss measurements",
                               "no qualification or speedup claim"], script_sha256=digest(Path(__file__)))
    child = sampler = None
    try:
        with (OUT / "worker-stdout.txt").open("x") as stdout, (OUT / "worker-stderr.txt").open("x") as stderr:
            command = [sys.executable, str(Path(__file__)), str(ROOT), str(OUT), "worker"]
            record["worker_command"] = command
            # Delay imports until sample preloads the process image map. This keeps
            # extension PCs unmerged; executable code and input are unchanged.
            bootstrap = "import pathlib,runpy,sys,time; p=pathlib.Path(sys.argv[1]); deadline=time.monotonic()+15\nwhile not p.exists():\n if time.monotonic()>deadline: raise TimeoutError('sampler bootstrap timeout')\n time.sleep(.01)\nsys.argv=sys.argv[2:]; runpy.run_path(sys.argv[0],run_name='__main__')"
            command = [sys.executable, '-c', bootstrap, str(OUT / 'bootstrap'), *command[1:]]
            record['worker_command'] = command
            child = subprocess.Popen(command, stdout=stdout, stderr=stderr)
            command = ["/usr/bin/sample", str(child.pid), "20", "1", "-mayDie", "-nodsyms",
                       "-file", str(OUT / "sample.txt")]
            record["sample_command"] = command
            sampler = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            time.sleep(1)
            (OUT / 'bootstrap').touch(exist_ok=False)
            deadline = time.monotonic() + 30
            while not (OUT / "ready.json").exists():
                if child.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("worker failed to prepare")
                time.sleep(.05)
            (OUT / "go").touch(exist_ok=False)
            stdout, stderr = sampler.communicate(timeout=30)
            record.update(sample_returncode=sampler.returncode, sample_stdout=stdout, sample_stderr=stderr)
            (OUT / "stop").touch(exist_ok=False)
            record["worker_returncode"] = child.wait(timeout=15)
            if sampler.returncode or child.returncode:
                raise RuntimeError("sampling or worker failed")
    except BaseException as error:
        record["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        for process in (sampler, child):
            if process is not None and process.poll() is None:
                process.kill()
                process.wait(timeout=5)
        record["conditions_after"] = observe_conditions()
        write_json(OUT / "manifest.json", record)


if __name__ == "__main__":
    worker() if sys.argv[-1] == "worker" else parent()
