"""Build the full actual Cython P&L module in an isolated package, recording provenance."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import Cython
import numpy as np
from Cython.Build import cythonize
from setuptools import Distribution, Extension
from setuptools.command.build_ext import build_ext


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(args):
    args.output.mkdir(parents=True, exist_ok=False)
    shutil.copytree(args.repo / "src", args.output / "src", ignore=shutil.ignore_patterns("__pycache__", "*.egg-info"))
    pyx = args.output / "src/gambit/compute_pnl.pyx"
    if args.pyx:
        shutil.copyfile(args.pyx, pyx)
    original_hash = digest(pyx)
    if args.probe:
        header = args.repo / "tests/native_pnl_allocator.h"
        shutil.copyfile(header, pyx.parent / header.name)
        source = pyx.read_text()
        old = "from libc.stdlib cimport malloc, free"
        assert source.count(old) == 1
        source = source.replace(old, '''from libc.stddef cimport size_t
cdef extern from "native_pnl_allocator.h":
    void* malloc "pnl_probe_malloc"(size_t)
    void free "pnl_probe_free"(void*)
    void pnl_probe_arm(long)
    long pnl_probe_attempts()
    long pnl_probe_allocated()
    long pnl_probe_freed()
    long pnl_probe_live()
''')
        source += '''
def _allocation_probe_arm(long index):
    pnl_probe_arm(index)

def _allocation_probe_stats():
    return (pnl_probe_attempts(), pnl_probe_allocated(), pnl_probe_freed(), pnl_probe_live())
'''
        pyx.write_text(source)
    sanitizer = ["-fsanitize=address,undefined", "-fno-omit-frame-pointer"] if args.sanitize else []
    flags = ["-Wno-parentheses-equality", "-Wno-unreachable-code-fallthrough", "-O1" if args.sanitize else "-O3", *sanitizer]
    extension = Extension("gambit.compute_pnl", [str(pyx)], include_dirs=[np.get_include(), str(pyx.parent)],
                          language="c++", extra_compile_args=flags, extra_link_args=sanitizer,
                          define_macros=[("NPY_NO_DEPRECATED_API", "NPY_1_7_API_VERSION")])
    commands = []

    class RecordingBuild(build_ext):
        def build_extensions(self):
            method = "call" if hasattr(self.compiler, "call") else "spawn"
            original = getattr(self.compiler, method)

            def record(command, **kwargs):
                commands.append(list(command))
                return original(command, **kwargs)

            setattr(self.compiler, method, record)
            super().build_extensions()

    modules = cythonize([extension], compiler_directives={"language_level": "3"}, force=True)
    distribution = Distribution(dict(name="gambit-pnl-comparison", ext_modules=modules,
                                     cmdclass={"build_ext": RecordingBuild}))
    command = distribution.get_command_obj("build_ext")
    command.build_lib = str(args.output / "built")
    command.build_temp = str(args.output / "objects")
    command.force = True
    distribution.run_command("build_ext")
    native = Path(command.get_ext_fullpath("gambit.compute_pnl"))
    destination = pyx.parent / native.name
    shutil.copy2(native, str(destination) + ".new")
    os.replace(str(destination) + ".new", destination)
    manifest = dict(python=sys.version, cython=Cython.__version__, numpy=np.__version__,
                    compiler=subprocess.check_output([os.environ.get("CXX", "c++"), "--version"], text=True),
                    source_sha256=original_hash, instrumented_source_sha256=digest(pyx),
                    generated_sha256=digest(pyx.with_suffix(".cpp")), native_sha256=digest(destination),
                    sanitized=args.sanitize, test_allocator=args.probe, flags=flags, commands=commands)
    (args.output / "build.json").write_text(json.dumps(manifest, indent=2) + "\n")
    wrapper = args.output / "python"
    wrapper.write_text("#!/bin/sh\nexport PYTHONPATH=" + shlex.quote(str(args.output / "src")) +
                       "\nexec " + shlex.quote(sys.executable) + ' "$@"\n')
    wrapper.chmod(0o755)
    print(wrapper)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--pyx", type=Path)
    parser.add_argument("--sanitize", action="store_true")
    parser.add_argument("--probe", action="store_true")
    build(parser.parse_args())
