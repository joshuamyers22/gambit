"""Bounded local ASan/UBSan extension tests and standalone SPSC TSan stress."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

from benchmark import digest, supervise, write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    build = json.loads((args.evidence / "asan/build.json").read_text())
    assert build["sanitized"] and "-fsanitize=address,undefined" in build["compile_args"]
    environment = os.environ.copy()
    runtime = subprocess.check_output(["clang++", "--print-file-name=libclang_rt.asan_osx_dynamic.dylib"], text=True).strip()
    assert sys.platform == "darwin" and Path(runtime).is_file(), "this local recipe requires the macOS ASan runtime"
    environment.update(PYTHONPATH=str(args.evidence / "asan/src"), DYLD_INSERT_LIBRARIES=runtime,
                       ASAN_OPTIONS="detect_leaks=0:halt_on_error=1:quarantine_size_mb=16",
                       UBSAN_OPTIONS="halt_on_error=1:print_stacktrace=1", GAMBIT_SANITIZER_RUN="1",
                       PYTHONFAULTHANDLER="1")
    tests = ["tests/test_tick_factor_iterator.py", "tests/test_tick_ring.py",
             "tests/test_native_reference.py", "tests/test_factor_cache.py"]
    code = ("import hashlib,pathlib,sys; import gambit._factor_cache as native; "
            f"assert hashlib.sha256(pathlib.Path(native.__file__).read_bytes()).hexdigest()=={build['native_sha256']!r}; "
            "print('SANITIZED_NATIVE',native.__file__,flush=True); import pytest; "
            f"sys.exit(pytest.main({['-q', *tests]!r}))")
    asan = supervise([sys.executable, "-c", code], args.repo, args.evidence / "asan-tests.log",
                     timeout=120, memory=1024, env=environment)
    compiler = os.environ.get("CXX", "c++")
    binary = args.evidence / "tick-ring-tsan"
    compile_command = [compiler, "-std=c++11", "-O1", "-g", "-Wall", "-Wextra", "-Wpedantic", "-Werror",
                       "-fsanitize=thread", "-fno-omit-frame-pointer", "-pthread",
                       "-I" + str(args.repo / "src/gambit/cpp/factor_cache"),
                       str(args.repo / "tests/cpp/tick_ring_tsan.cpp"), "-o", str(binary)]
    compiled = supervise(compile_command, args.repo, args.evidence / "tsan-build.log")
    tsan_env = os.environ.copy()
    tsan_env["TSAN_OPTIONS"] = "halt_on_error=1:second_deadlock_stack=1"
    tsan = supervise([str(binary)], args.repo, args.evidence / "tsan-tests.log", env=tsan_env)
    write(args.evidence / "native-checks.json", dict(
        status="passed", asan_ubsan=asan, tests=tests, sanitizer_build_sha256=digest(args.evidence / "asan/build.json"),
        native_sha256=build["native_sha256"], runtime=runtime,
        asan_options=environment["ASAN_OPTIONS"], ubsan_options=environment["UBSAN_OPTIONS"],
        scope="ASan/UBSan actual factor extension; leak detection disabled on macOS; other native dependencies remain release builds",
        tsan_compile_command=compile_command, tsan_compile=compiled, tsan=tsan,
        tsan_binary_sha256=digest(binary), tsan_records=1_800_000,
        tsan_source_sha256=digest(args.repo / "tests/cpp/tick_ring_tsan.cpp"),
        ring_header_sha256=digest(args.repo / "src/gambit/cpp/factor_cache/spsc_ring.hpp"),
        tsan_scope="unchanged standalone SPSC primitive across three capacities and consumption modes; not Python wrapper/map TSan",
    ))
    print("Actual extension ASan/UBSan tests and standalone SPSC TSan stress passed.")


if __name__ == "__main__":
    main()
