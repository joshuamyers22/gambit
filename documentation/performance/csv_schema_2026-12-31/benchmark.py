"""Build isolated actual _io extensions and compare complete CSV/ZIP reads."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import importlib.util
import json
import os
import resource
import shlex
import shutil
import statistics
import subprocess
import sys
import sysconfig
import time
import zipfile
from pathlib import Path

import numpy as np
import psutil

ROOT = Path(__file__).resolve().parents[3]
DTYPES = ["S19", "S32", "f8", "f8", "f8", "f8", "i8", "f8", "f8", "f8"]
CASES = {
    "full-csv": ("options.csv", list(range(10)), DTYPES),
    "full-zip": ("options.zip:data.csv", list(range(10)), DTYPES),
    "sparse-csv": ("options.csv", [1, 5, 6], ["S32", "f8", "i8"]),
    "sparse-zip": ("options.zip:data.csv", [1, 5, 6], ["S32", "f8", "i8"]),
    "one-csv": ("options.csv", [0], ["S19"]),
    "small-csv": ("small.csv", list(range(10)), DTYPES),
    "small-zip": ("small.zip:data.csv", list(range(10)), DTYPES),
    "tail-csv": ("tail.csv", [0, 1], ["i8", "f8"]),
}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(source, output):
    output.mkdir(parents=True, exist_ok=False)
    io = ROOT / "src/gambit/cpp/io"
    for name in ("csv_reader.hpp", "read_file.cpp", "utils.hpp"):
        shutil.copy2(io / name, output / name)
    shutil.copy2(source, output / "csv_reader.cpp")
    extension = output / ("_io" + sysconfig.get_config_var("EXT_SUFFIX"))
    flags = ["-lzip"]
    if shutil.which("pkg-config"):
        flags = shlex.split(subprocess.check_output(
            ["pkg-config", "--cflags", "--libs", "libzip"], text=True))
    else:
        for prefix in (os.environ.get("LIBZIP_PREFIX"), "/opt/homebrew/opt/libzip", "/usr/local/opt/libzip"):
            if prefix and (Path(prefix) / "include").is_dir():
                flags += ["-I", str(Path(prefix) / "include"), "-L", str(Path(prefix) / "lib")]
    command = [*shlex.split(os.environ.get("CXX", "c++")), "-std=c++11", "-O3",
               "-shared", "-fPIC", "-Wall", "-Wextra", "-Werror",
               *(["-undefined", "dynamic_lookup"] if sys.platform == "darwin" else []),
               "-isystem", sysconfig.get_path("include"), "-isystem", np.get_include(),
               str(output / "read_file.cpp"), str(output / "csv_reader.cpp"),
               *flags, "-o", str(extension)]
    result = subprocess.run(command, capture_output=True, text=True, timeout=120)
    (output / "build.log").write_text(result.stdout + result.stderr)
    result.check_returncode()
    (output / "identity.json").write_text(json.dumps({
        "command": command, "python": sys.version, "numpy": np.__version__,
        "compiler": subprocess.check_output([command[0], "--version"], text=True),
        "files": {p.name: sha(p) for p in output.iterdir() if p.suffix in (".cpp", ".hpp", ".so")},
    }, indent=2) + "\n")


def prepare(output):
    output.mkdir(parents=True, exist_ok=False)
    payload = gzip.decompress((ROOT / "examples/notebooks/data/spx_options.csv.gz").read_bytes())
    small = b"\n".join(payload.splitlines()[:33]) + b"\n"
    for name, data in (("options", payload), ("small", small)):
        (output / f"{name}.csv").write_bytes(data)
        with zipfile.ZipFile(output / f"{name}.zip", "w") as archive:
            archive.writestr(zipfile.ZipInfo("data.csv", (2026, 1, 1, 0, 0, 0)), data,
                             compress_type=zipfile.ZIP_DEFLATED)
    with (output / "tail.csv").open("wb") as stream:
        stream.write(b"id,price,unselected\n")
        for row in range(4096):
            stream.write(f"{row},1.25,".encode() + b"x" * 8192 + b"\n")
    (output / "identity.json").write_text(json.dumps({
        p.name: {"bytes": p.stat().st_size, "sha256": sha(p)}
        for p in output.iterdir() if p.suffix in (".csv", ".zip")
    }, indent=2) + "\n")


def worker(extension_dir, fixtures, case):
    extension = next(extension_dir.glob("_io*.so"))
    # The extension's init suffix is _io, also the name of Python's builtin I/O
    # module. A qualified name keeps that builtin available to lazy imports.
    spec = importlib.util.spec_from_file_location("csv_benchmark._io", extension)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    source, indices, dtypes = CASES[case]
    wall, cpu = time.perf_counter_ns(), time.process_time_ns()
    arrays = module.read_file(str(fixtures / source), indices, dtypes,
                              max_input_bytes=64 * 1024**2, max_output_bytes=64 * 1024**2)
    wall, cpu = time.perf_counter_ns() - wall, time.process_time_ns() - cpu
    fingerprints = [hashlib.sha256(a.tobytes()).hexdigest() for a in arrays]
    assert all(a.flags.owndata and a.base is None for a in arrays)
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(json.dumps({"case": case, "wall_ms": wall / 1e6, "cpu_ms": cpu / 1e6,
                      "rss_mib": rss / (1024**2 if sys.platform == "darwin" else 1024),
                      "fingerprints": fingerprints, "shapes": [a.shape for a in arrays],
                      "dtypes": [a.dtype.str for a in arrays], "extension_sha256": sha(extension)}))


def campaign(variants, fixtures, output, pairs, cases):
    output.mkdir(parents=True, exist_ok=False)
    observations = []
    started = time.monotonic()
    environment = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", POLARS_MAX_THREADS="1")
    expected = {}
    for case in cases:
        for pair in range(pairs):
            order = list(variants.items())
            if pair % 2:
                order.reverse()
            for label, variant in order:
                if time.monotonic() - started > 300:
                    raise TimeoutError("campaign exceeded 300 seconds")
                command = [sys.executable, __file__, "worker", "--output", str(variant),
                           "--fixtures", str(fixtures), "--case", case]
                log = output / f"{case}-{pair:02d}-{label}.log"
                with log.open("w") as stream:
                    process = subprocess.Popen(command, stdout=stream, stderr=subprocess.STDOUT, env=environment)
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
                            raise RuntimeError(f"worker resource ceiling: {log}")
                        time.sleep(0.01)
                if process.returncode:
                    raise RuntimeError(log.read_text())
                result = json.loads(log.read_text().splitlines()[-1])
                parity = {k: result[k] for k in ("fingerprints", "shapes", "dtypes")}
                if case in expected:
                    assert parity == expected[case], (case, label, pair)
                expected[case] = parity
                result.update(variant=label, pair=pair, sampled_rss_mib=peak / 1024**2)
                observations.append(result)
    summary = {}
    for case in cases:
        summary[case] = {}
        for label in variants:
            rows = [r for r in observations if r["case"] == case and r["variant"] == label]
            summary[case][label] = {k: statistics.median(r[k] for r in rows)
                                   for k in ("wall_ms", "cpu_ms", "rss_mib", "sampled_rss_mib")}
    (output / "rows.json").write_text(json.dumps(observations, indent=2) + "\n")
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    (output / "campaign.json").write_text(json.dumps({
        "seconds": time.monotonic() - started, "pairs": pairs, "workers": len(observations),
        "variants": {k: json.loads((v / "identity.json").read_text()) for k, v in variants.items()},
        "fixtures": json.loads((fixtures / "identity.json").read_text()),
    }, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "prepare", "worker", "campaign"))
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--fixtures", type=Path)
    parser.add_argument("--case", choices=CASES, default="full-csv")
    parser.add_argument("--cases", default=",".join(CASES))
    parser.add_argument("--variants", nargs="+", help="label=absolute-build-directory")
    parser.add_argument("--pairs", type=int, default=10)
    args = parser.parse_args()
    if args.action == "build":
        build(args.source, args.output)
    elif args.action == "prepare":
        prepare(args.output)
    elif args.action == "worker":
        worker(args.output, args.fixtures, args.case)
    else:
        variants = {k: Path(v) for k, v in (s.split("=", 1) for s in args.variants)}
        campaign(variants, args.fixtures, args.output, args.pairs, args.cases.split(","))


if __name__ == "__main__":
    main()
