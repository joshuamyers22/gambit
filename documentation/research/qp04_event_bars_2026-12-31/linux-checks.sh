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
for name in ['src','tests','examples']:
 shutil.copytree(source/name,work/name,ignore=shutil.ignore_patterns('*.so','*.o','__pycache__','compute_pnl.cpp'))
COPY
cd /work
/tools/bin/uv pip install --python /runtime/bin/python --no-build-isolation --no-deps -e . > /evidence/linux-build.log 2>&1
/runtime/bin/python -m pytest -q tests/test_event_bars.py tests/test_event_bar_factors.py tests/test_factor_dag.py tests/test_factor_identity.py tests/test_public_api.py > /evidence/linux-focused.log 2>&1
/runtime/bin/python examples/research/event_bars.py --output /evidence/linux-example-final > /evidence/linux-example-final.log 2>&1
/runtime/bin/python - <<'IDENTITY'
from pathlib import Path
import hashlib,json,platform,polars
r=json.loads(Path('/evidence/linux-example-final/receipt.json').read_text())
mac=json.loads(Path('/evidence/example-final/receipt.json').read_text())
assert r==mac
Path('/evidence/linux-identity.json').write_text(json.dumps({'python':platform.python_version(),'platform':platform.platform(),'polars':polars.__version__,'source_sha256':{n:hashlib.sha256((Path('/work/src/gambit')/n).read_bytes()).hexdigest() for n in ('event_bars.py','event_bar_reference.py','event_bar_factors.py')},'source_linux_example_receipts':'exactly equal including Arrow hashes and bar values'},indent=2)+'\n')
IDENTITY
