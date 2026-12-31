"""Verify a built wheel's numerical/ownership tests and complete workload outputs."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

from benchmark import CASES, ROOT, sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--artifacts", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--fixtures", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    wheel, sdist = next(args.artifacts.glob("*.whl")), next(args.artifacts.glob("*.tar.gz"))
    with zipfile.ZipFile(wheel) as archive:
        archive.extractall(output)
    sources = ["src/gambit/__init__.py", "src/gambit/cpp/options/options.cpp",
               "src/gambit/cpp/options/options.hpp", "src/gambit/cpp/options/pybind_options.cpp"]
    with tarfile.open(sdist) as archive:
        for source in sources:
            name = next(n for n in archive.getnames() if n.endswith("/" + source))
            assert archive.extractfile(name).read() == (ROOT / source).read_bytes(), source
    environment = dict(os.environ, PYTHONPATH=str(output))
    imported = subprocess.check_output([sys.executable, "-c", "import gambit;print(gambit.__file__)"],
                                       env=environment, text=True)
    assert str(output) in imported
    with (output / "tests.log").open("w") as stream:
        subprocess.run([sys.executable, "-m", "pytest", "-q", "tests/test_option_batch.py",
                        "tests/test_option_numerical_qualification.py", "tests/test_public_api.py"],
                       cwd=ROOT, env=environment, stdout=stream, stderr=subprocess.STDOUT,
                       check=True, timeout=120)
    records = []
    for case in CASES:
        result = subprocess.check_output([
            sys.executable, str(Path(__file__).with_name("benchmark.py")), "worker",
            "--output", str(output / "gambit"), "--fixtures", str(args.fixtures), "--case", case, "--mode", "batch",
        ], text=True, timeout=30)
        records.append(json.loads(result.splitlines()[-1]))
    (output / "verification.json").write_text(json.dumps({
        "wheel_sha256": sha(wheel), "sdist_sha256": sha(sdist), "sdist_sources_match": sources,
        "results": records,
    }, indent=2) + "\n")
    print("Wheel numerical/ownership/public tests and all seven workload controls pass; sdist source matches")


if __name__ == "__main__":
    main()
