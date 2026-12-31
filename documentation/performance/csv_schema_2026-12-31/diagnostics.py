"""Recreate instrumented phase diagnostics, separate from speed measurements."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from benchmark import build, sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--fixtures", required=True, type=Path)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    source = (here / "original-csv_reader.cpp.txt").read_text()
    prefix = """#include <chrono>
#include <cstdio>
struct Phase { unsigned long long ns = 0; size_t calls = 0; };
static Phase phases[4];
struct PhaseTimer {
    size_t index; std::chrono::steady_clock::time_point start;
    explicit PhaseTimer(size_t i): index(i), start(std::chrono::steady_clock::now()) {}
    ~PhaseTimer() { phases[index].ns += std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now()-start).count(); ++phases[index].calls; }
};
"""
    for index, name in enumerate(("vector<char*> tokenize_line(", "void add_line(",
                                  "ssize_t read_line(", "bool read_csv_file(")):
        pos = source.index("{", source.index(name)) + 1
        source = source[:pos] + f"\n    PhaseTimer phase({index});" + source[pos:]
    source = source.replace("output.swap(pending);", "output.swap(pending);\n"
                            '    for (size_t i=0;i<4;++i) std::fprintf(stderr,"phase %zu: %llu ns, %zu calls\\n",i,phases[i].ns,phases[i].calls);')
    path = output / "profile-csv_reader.cpp"
    path.write_text(prefix + source)
    variant = output / "extension"
    build(path, variant)
    boundary = variant / "read_file.cpp"
    source = "#include <chrono>\n#include <cstdio>\n" + boundary.read_text()
    source = source.replace("PythonOwner arrays(PyList_New(count));",
                            "auto material_start = std::chrono::steady_clock::now();\n    PythonOwner arrays(PyList_New(count));")
    source = source.replace("return arrays.release();",
                            'std::fprintf(stderr,"materialize: %lld ns\\n",static_cast<long long>(std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now()-material_start).count()));\n    return arrays.release();')
    boundary.write_text(source)
    identity = json.loads((variant / "identity.json").read_text())
    subprocess.run(identity["command"], check=True, timeout=120)
    identity["files"] = {p.name: sha(p) for p in variant.iterdir() if p.suffix in (".cpp", ".hpp", ".so")}
    (variant / "identity.json").write_text(json.dumps(identity, indent=2) + "\n")
    for case in ("full-csv", "full-zip", "one-csv"):
        result = subprocess.run([sys.executable, str(here / "benchmark.py"), "worker", "--output", str(variant),
                                 "--fixtures", str(args.fixtures), "--case", case],
                                capture_output=True, text=True, check=True, timeout=30)
        (output / f"profile-{case}.log").write_text(result.stderr + result.stdout)


if __name__ == "__main__":
    main()
