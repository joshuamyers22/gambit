#!/bin/sh
set -eu
export DEBIAN_FRONTEND=noninteractive OPENBLAS_NUM_THREADS=1 POLARS_MAX_THREADS=1
apt-get update -qq
apt-get install -y -qq --no-install-recommends libzip-dev procps > /evidence/linux-packages.log 2>&1
/tools/bin/uv pip install --python /runtime/bin/python 'Cython==3.3.2' wheel 'pytest==9.1.1' 'polars[rtcompat]==1.44.1' 'PyYAML==6.0.3' 'python-dateutil==2.9.0.post0' 'sortedcontainers==2.4.0' > /evidence/linux-python-packages.log 2>&1
/runtime/bin/python - <<'COPY'
from pathlib import Path
import shutil
source=Path('/source');work=Path('/work');work.mkdir()
for name in ['version.txt','setup.py','pyproject.toml','uv.lock','LICENSE.txt','THIRD_PARTY_NOTICES.md','README.rst','MANIFEST.in']:
 shutil.copy2(source/name,work/name)
for name in ['src','tests','examples','benchmarks']:
 shutil.copytree(source/name,work/name,ignore=shutil.ignore_patterns('*.so','*.o','__pycache__','compute_pnl.cpp'))
COPY
cd /work
/tools/bin/uv pip install --python /runtime/bin/python --no-build-isolation --no-deps -e . > /evidence/linux-build.log 2>&1
/runtime/bin/python -m pytest -q tests/test_quote_replay.py tests/test_fifo_backtest.py tests/test_top_of_book_backtest.py tests/test_public_api.py > /evidence/linux-focused.log 2>&1
/runtime/bin/python examples/research/quote_replay.py /evidence/linux-example > /evidence/linux-example.log 2>&1
/runtime/bin/python - <<'IDENTITY'
from pathlib import Path
import hashlib,json,platform
linux=json.loads(Path('/evidence/linux-example/result.json').read_text())
mac=json.loads(Path('/evidence/example/result.json').read_text())
assert linux==mac
Path('/evidence/linux-identity.json').write_text(json.dumps({'python':platform.python_version(),'platform':platform.platform(),'source_sha256':{n:hashlib.sha256((Path('/work/src/gambit')/n).read_bytes()).hexdigest() for n in ('quote_replay.py','quote_replay_io.py')},'source_linux_results':'exactly equal including manifest/projection/origin/native hashes and all results'},indent=2)+'\n')
IDENTITY
