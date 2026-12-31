"""Actual options extensions, owned-chain inputs and bounded complete batch runs."""

from __future__ import annotations

import argparse
import cProfile
import csv
import gzip
import hashlib
import importlib.util
import io
import json
import os
import platform
import pstats
import resource
import shlex
import shutil
import statistics
import subprocess
import sys
import sysconfig
import time
from pathlib import Path

import numpy as np
import psutil
import pybind11

ROOT = Path(__file__).resolve().parents[3]
NAMES = ("price", "delta", "gamma", "theta", "vega", "rho")
INPUTS = ("call", "S", "K", "t", "r", "sigma", "q")
CASES = ("chain", "large", "strided", "broadcast", "small", "scalar", "empty")


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(source, output, sanitize=False):
    output.mkdir(parents=True, exist_ok=False)
    tree = output / "cpp"
    shutil.copytree(source, tree / "options")
    shutil.copytree(ROOT / "src/gambit/cpp/lets_be_rational", tree / "lets_be_rational")
    extension = output / ("_options" + sysconfig.get_config_var("EXT_SUFFIX"))
    command = [*shlex.split(os.environ.get("CXX", "c++")), "-std=c++11", "-O1" if sanitize else "-O3",
               "-shared", "-fPIC", *(["-undefined", "dynamic_lookup"] if sys.platform == "darwin" else []),
               *(["-g", "-fsanitize=address,undefined", "-fno-omit-frame-pointer"] if sanitize else []),
               "-isystem", sysconfig.get_path("include"), "-isystem", pybind11.get_include(),
               *map(str, sorted((tree / "options").glob("*.cpp"))),
               *map(str, sorted((tree / "lets_be_rational").glob("*.cpp"))), "-o", str(extension)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=120)
    (output / "build.log").write_text(result.stdout + result.stderr)
    result.check_returncode()
    (output / "identity.json").write_text(json.dumps({
        "command": command, "python": sys.version, "numpy": np.__version__, "pybind11": pybind11.__version__,
        "platform": platform.platform(), "compiler": subprocess.check_output([command[0], "--version"], text=True),
        "sources": {str(p.relative_to(tree)): sha(p) for p in sorted(tree.rglob("*")) if p.is_file()},
        "extension_sha256": sha(extension),
    }, indent=2) + "\n")


def load(directory):
    extension = next(directory.glob("_options*.so"))
    spec = importlib.util.spec_from_file_location("sp09_benchmark._options", extension)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def prepare(output):
    output.mkdir(parents=True, exist_ok=False)
    path = ROOT / "examples/notebooks/data/spx_options.csv.gz"
    with gzip.open(path, "rt") as stream:
        rows = list(csv.DictReader(stream))
    data = {k: [] for k in INPUTS}
    excluded = {"nonpositive_iv": 0, "invalid_model_terms": 0}
    for row in rows:
        parts = row["symbol"].split("-")
        call, spot, strike, vol = parts[0] == "C", float(row["umid"]), float(parts[1]), float(row["iv"])
        maturity = float((np.datetime64("-".join(parts[2:]), "s") - np.datetime64(row["timestamp"], "s"))
                         / np.timedelta64(365 * 86400, "s"))
        if vol <= 0:
            excluded["nonpositive_iv"] += 1
            continue
        if not np.all(np.isfinite([spot, strike, vol, maturity])) or min(spot, strike, maturity) <= 0:
            excluded["invalid_model_terms"] += 1
            continue
        for name, value in zip(INPUTS, (call, spot, strike, maturity, .03, vol, .01)):
            data[name].append(value)
    arrays = {k: np.array(v, dtype=bool if k == "call" else "f8") for k, v in data.items()}
    np.savez(output / "chain.npz", **arrays)
    (output / "identity.json").write_text(json.dumps({
        "source": str(path.relative_to(ROOT)), "source_sha256": sha(path), "source_rows": len(rows),
        "accepted": len(arrays["S"]), "excluded": excluded, "fixture_sha256": sha(output / "chain.npz"),
        "convention": "date-only expiry at midnight; naive timestamps; Actual/365; r=.03,q=.01; workload only",
    }, indent=2) + "\n")


def inputs(fixtures, case):
    with np.load(fixtures / "chain.npz") as archive:
        result = {k: archive[k] for k in INPUTS}
    if case == "large":
        result = {k: np.tile(a, 4) for k, a in result.items()}
    elif case == "strided":
        result = {k: a[::2] for k, a in result.items()}
    elif case == "small":
        result = {k: a[:32] for k, a in result.items()}
    elif case == "scalar":
        result = {k: a[0].item() for k, a in result.items()}
    elif case == "empty":
        result = {k: a[:0] for k, a in result.items()}
    elif case == "broadcast":
        result = {k: a[:32, None] for k, a in result.items()}
        result["K"] = np.linspace(3000., 4500., 16)[None, :]
        result["r"], result["q"] = .03, .01
    shape = np.broadcast_shapes(*(np.shape(a) for a in result.values()))
    quantity = (np.arange(np.prod(shape, dtype=int)).reshape(shape) % 7 - 3) * 100.
    return result, quantity


def separate(module, parameters):
    call = parameters["call"]
    args = [parameters[k] for k in INPUTS[1:]]
    result = {"price": module.black_scholes_price(call, *args), "delta": module.delta(call, *args),
              "gamma": module.gamma(*args), "theta": module.theta(call, *args), "rho": module.rho(call, *args)}
    broadcast = np.broadcast_arrays(*args)
    values = np.fromiter((module.vega(*items) for items in zip(*(a.flat for a in broadcast))),
                         dtype="f8", count=broadcast[0].size)
    result["vega"] = values.reshape(broadcast[0].shape)
    return {name: np.asarray(result[name]) for name in NAMES}


def evaluate(module, parameters, quantity, mode):
    result = separate(module, parameters) if mode == "legacy" else module.black_scholes_greeks(**parameters)
    exposure = {name: float(np.sum(result[name] * quantity)) for name in NAMES}
    return result, exposure


def worker(directory, fixtures, case, mode, profile=False):
    module = load(directory)
    parameters, quantity = inputs(fixtures, case)
    profiler = cProfile.Profile() if profile else None
    if profiler:
        profiler.enable()
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    result, exposure = evaluate(module, parameters, quantity, mode)
    wall, cpu = time.perf_counter_ns() - wall, time.process_time_ns() - cpu
    if profiler:
        profiler.disable()
        stream = io.StringIO()
        pstats.Stats(profiler, stream=stream).sort_stats("cumulative").print_stats(25)
        print(stream.getvalue())
    reference = separate(module, parameters)
    scale = np.maximum(np.maximum(parameters["S"], parameters["K"]), 1)
    errors = {}
    for name in NAMES:
        expected = reference[name]
        delta = np.abs(result[name] - expected)
        assert result[name].shape == expected.shape
        assert np.all(delta <= 2e-11 * scale + 2e-9 * np.abs(expected)), (case, mode, name)
        if mode != "legacy":
            assert result[name].flags.owndata and result[name].base is None
        errors[name] = float(np.max(delta)) if delta.size else 0.
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(json.dumps({
        "case": case, "mode": mode, "wall_ms": wall / 1e6, "cpu_ms": cpu / 1e6,
        "rss_mib": rss / (1024**2 if sys.platform == "darwin" else 1024), "rows": int(quantity.size),
        "exposure": exposure, "max_absolute_errors": errors,
        "fingerprints": {k: hashlib.sha256(result[k].tobytes()).hexdigest() for k in NAMES},
        "extension_sha256": sha(next(directory.glob("_options*.so"))),
    }))


def campaign(variants, fixtures, output, pairs, cases):
    output.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    environment = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1")
    observations = []
    for case in cases:
        for pair in range(pairs):
            order = list(variants.items())
            if pair % 2:
                order.reverse()
            for label, (directory, mode) in order:
                if time.monotonic() - started > 300:
                    raise TimeoutError("300-second campaign ceiling")
                log = output / f"{case}-{pair:02d}-{label}.log"
                with log.open("w") as stream:
                    process = subprocess.Popen([sys.executable, __file__, "worker", "--output", str(directory),
                                                "--fixtures", str(fixtures), "--case", case, "--mode", mode],
                                               stdout=stream, stderr=subprocess.STDOUT, env=environment)
                    monitor = psutil.Process(process.pid)
                    begin, peak = time.monotonic(), 0
                    while process.poll() is None:
                        try:
                            peak = max(peak, monitor.memory_info().rss)
                        except psutil.NoSuchProcess:
                            pass
                        if peak > 512 * 1024**2 or time.monotonic() - begin > 30:
                            process.kill()
                            process.wait()
                            raise RuntimeError(f"worker ceiling: {log}")
                        time.sleep(.01)
                if process.returncode:
                    raise RuntimeError(log.read_text())
                observation = json.loads(log.read_text().splitlines()[-1])
                observation.update(variant=label, pair=pair, sampled_rss_mib=peak / 1024**2)
                observations.append(observation)
    summary = {case: {label: {
        key: statistics.median(r[key] for r in observations if r["case"] == case and r["variant"] == label)
        for key in ("wall_ms", "cpu_ms", "rss_mib", "sampled_rss_mib")
    } for label in variants} for case in cases}
    for name, value in (("rows.json", observations), ("summary.json", summary), ("campaign.json", {
        "seconds": time.monotonic() - started, "pairs": pairs, "workers": len(observations),
        "variants": {k: {"mode": mode, "identity": json.loads((directory / "identity.json").read_text())}
                     for k, (directory, mode) in variants.items()},
        "fixtures": json.loads((fixtures / "identity.json").read_text()),
    })):
        (output / name).write_text(json.dumps(value, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "prepare", "worker", "campaign"))
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--fixtures", type=Path)
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--case", choices=CASES, default="chain")
    parser.add_argument("--mode", choices=("legacy", "batch"), default="batch")
    parser.add_argument("--profile", action="store_true")
    parser.add_argument("--variants", nargs="+", help="label=directory:legacy-or-batch")
    parser.add_argument("--pairs", type=int, default=10)
    parser.add_argument("--cases", default=",".join(CASES))
    args = parser.parse_args()
    if args.action == "build":
        build(args.source, args.output, args.sanitize)
    elif args.action == "prepare":
        prepare(args.output)
    elif args.action == "worker":
        worker(args.output, args.fixtures, args.case, args.mode, args.profile)
    else:
        variants = {}
        for variant in args.variants:
            label, value = variant.split("=", 1)
            directory, mode = value.rsplit(":", 1)
            variants[label] = (Path(directory), mode)
        campaign(variants, args.fixtures, args.output, args.pairs, args.cases.split(","))


if __name__ == "__main__":
    main()
