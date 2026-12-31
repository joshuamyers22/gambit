"""Verify the packaged source and exercise both factor APIs from the built wheel."""
from __future__ import annotations

import argparse
import json
import os
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

from benchmark import digest, supervise, write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    wheel, = (args.repo / "dist").glob("*.whl")
    sdist, = (args.repo / "dist").glob("*.tar.gz")
    target = "src/gambit/cpp/factor_cache/tick_ring.cpp"
    with tarfile.open(sdist) as archive:
        member, = [member for member in archive.getmembers() if member.name.endswith("/" + target)]
        assert archive.extractfile(member).read() == (args.repo / target).read_bytes()
    with tempfile.TemporaryDirectory(prefix="gambit-sp05-wheel-") as directory:
        with zipfile.ZipFile(wheel) as archive:
            archive.extractall(directory)
        environment = os.environ.copy()
        environment["PYTHONPATH"] = directory
        code = ("import pathlib,sys; import gambit._factor_cache as native; "
                f"assert pathlib.Path(native.__file__).is_relative_to(pathlib.Path({directory!r})); "
                "print('WHEEL_NATIVE',native.__file__,flush=True); import pytest; "
                "sys.exit(pytest.main(['-q','tests/test_tick_factor_iterator.py']))")
        result = supervise([sys.executable, "-c", code], args.repo, args.evidence / "wheel-tests.log", env=environment)
        write(args.evidence / "wheel-smoke.json", dict(status="passed", wheel_sha256=digest(wheel),
              sdist_sha256=digest(sdist), cpp_sha256=digest(args.repo / target), result=result,
              scope="extracted built wheel, locked installed dependencies, 14 direct/original-ring cases; not a fresh dependency installation"))
    print(json.dumps(dict(status="passed", wheel=wheel.name)))


if __name__ == "__main__":
    main()
