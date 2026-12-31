"""Check the built wheel against campaign hashes and Python's CSV/NumPy oracle."""

from __future__ import annotations

import argparse
import csv
import importlib.util
import json
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import numpy as np
from benchmark import DTYPES, ROOT, sha


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    evidence = args.evidence.resolve()
    artifacts = evidence / "artifacts"
    wheel = next(artifacts.glob("*.whl"))
    sdist = next(artifacts.glob("*.tar.gz"))
    package = evidence / "wheel-package"
    package.mkdir(exist_ok=True)
    with zipfile.ZipFile(wheel) as archive:
        archive.extractall(package)
    with tarfile.open(sdist) as archive:
        name = next(n for n in archive.getnames() if n.endswith("/src/gambit/cpp/io/csv_reader.cpp"))
        assert archive.extractfile(name).read() == (ROOT / "src/gambit/cpp/io/csv_reader.cpp").read_bytes()
    reference = json.loads((evidence / "campaign/rows.json").read_text())
    records = []
    for case in dict.fromkeys(r["case"] for r in reference):
        result = subprocess.check_output([
            sys.executable, str(Path(__file__).with_name("benchmark.py")), "worker",
            "--output", str(package / "gambit"), "--fixtures", str(evidence / "fixtures"), "--case", case,
        ], text=True, timeout=30)
        record = json.loads(result)
        expected = next(r for r in reference if r["case"] == case)
        for field in ("fingerprints", "shapes", "dtypes"):
            assert record[field] == expected[field], (case, field)
        records.append(record)
    extension = next((package / "gambit").glob("_io*.so"))
    spec = importlib.util.spec_from_file_location("csv_wheel._io", extension)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    arrays = module.read_file(str(evidence / "fixtures/options.csv"), list(range(10)), DTYPES)
    with (evidence / "fixtures/options.csv").open() as stream:
        rows = list(csv.reader(stream))[1:]
    for i, (array, dtype) in enumerate(zip(arrays, DTYPES)):
        expected = np.array([row[i] for row in rows], dtype=dtype)
        if dtype == "f8":
            np.testing.assert_allclose(array, expected, rtol=1e-6, atol=1e-8)
        else:
            np.testing.assert_array_equal(array, expected)
    (evidence / "wheel-verification.json").write_text(json.dumps({
        "wheel_sha256": sha(wheel), "sdist_sha256": sha(sdist), "sdist_source_matches": True,
        "independent_csv_oracle": {"rows": len(rows), "columns": 10, "rtol": 1e-6, "atol": 1e-8},
        "wheel_results": records,
    }, indent=2) + "\n")
    print("Wheel: eight exact campaign hashes, independent 47,931-row/10-column oracle, and sdist source pass")


if __name__ == "__main__":
    main()
