"""Build/run disposable P&L raw/NumPy allocation failures; no production hooks."""
from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parents[1]


def bounded(command, environment, log, *, timeout, memory):
    started = time.monotonic()
    maximum = 0
    with log.open("w") as output:
        process = subprocess.Popen(command, cwd=ROOT, env=environment, stdout=output,
                                   stderr=subprocess.STDOUT, start_new_session=True)
        try:
            while process.poll() is None:
                try:
                    parent = psutil.Process(process.pid)
                    rss = parent.memory_info().rss + sum(p.memory_info().rss for p in parent.children(recursive=True))
                    maximum = max(maximum, rss)
                    if rss > memory * 1024**2 or time.monotonic() - started > timeout:
                        raise RuntimeError("P&L probe exceeded declared resource ceiling")
                except psutil.NoSuchProcess:
                    pass
                time.sleep(.025)
            if process.returncode:
                raise RuntimeError(f"P&L allocation check failed: {log.name} (exit {process.returncode})")
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
    return dict(seconds=time.monotonic() - started, peak_sampled_rss_bytes=maximum, returncode=process.returncode)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--variant", type=Path)
    args = parser.parse_args()
    output = args.build_dir.resolve()
    output.mkdir(parents=True, exist_ok=False)
    normal = dict(os.environ)
    normal.pop("LD_PRELOAD", None)
    normal.pop("DYLD_INSERT_LIBRARIES", None)
    sanitized = os.environ.get("GAMBIT_SANITIZER_RUN") == "1"
    variant = args.variant.resolve() if args.variant else output / "probe"
    if not args.variant:
        command = [sys.executable, str(ROOT / "tools/build_pnl_variant.py"), "--output", str(variant), "--probe"]
        if sanitized:
            command.append("--sanitize")
        bounded(command, normal, output / "build.log", timeout=120, memory=1024)
    manifest = json.loads((variant / "build.json").read_text())
    assert manifest["test_allocator"] and manifest["sanitized"] == sanitized
    helper = output / "numpy-helper"
    script = ("import importlib.util; from pathlib import Path; "
              f"s=importlib.util.spec_from_file_location('fault_build',{str(ROOT / 'tests/native_numpy_allocator_probe.py')!r}); "
              "m=importlib.util.module_from_spec(s);s.loader.exec_module(m);"
              f"m.build(Path({str(helper)!r}))")
    bounded([sys.executable, "-c", script], normal, output / "numpy-build.log", timeout=60, memory=512)
    environment = dict(os.environ)
    environment["PYTHONPATH"] = str(variant / "src")
    environment["PYTHONFAULTHANDLER"] = "1"
    if sanitized:
        environment["ASAN_OPTIONS"] = "detect_leaks=0:halt_on_error=1:quarantine_size_mb=16"
        environment["UBSAN_OPTIONS"] = "halt_on_error=1:print_stacktrace=1"
        if sys.platform == "darwin":
            environment["DYLD_INSERT_LIBRARIES"] = subprocess.check_output(
                ["clang++", "--print-file-name=libclang_rt.asan_osx_dynamic.dylib"], text=True).strip()
        elif "LD_PRELOAD" not in environment:
            environment["LD_PRELOAD"] = ":".join(environment[name] for name in ["ASAN_LIBRARY", "CXX_LIBRARY"])
    rows = []
    for mode in ["success", "raw0", "raw1", "numpy0", "numpy1", "limits", "account0", "account1", "account-raw0", "account-raw1"]:
        command = [sys.executable, str(ROOT / "tests/native_pnl_allocator_probe.py"), "--mode", mode,
                   "--numpy-helper", str(helper), "--native-sha256", manifest["native_sha256"]]
        result = bounded(command, environment, output / f"{mode}.log", timeout=120 if sanitized else 60,
                         memory=1024 if sanitized else 512)
        rows.append(dict(mode=mode, **result, output=(output / f"{mode}.log").read_text()))
    (output / "results.json").write_text(json.dumps(dict(status="passed", sanitized=sanitized,
        native_sha256=manifest["native_sha256"], cases=rows,
        scope="test-only raw-buffer and NumPy allocation/free accounting; not a local LeakSanitizer claim"), indent=2) + "\n")
    print(f"P&L allocation checks passed: {len(rows)} cases; raw/output allocation faults, limits, rollback and retry")


if __name__ == "__main__":
    main()
