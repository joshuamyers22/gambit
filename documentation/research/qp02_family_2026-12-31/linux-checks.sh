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
/runtime/bin/python -m pytest -q tests/test_family_randomization.py tests/test_family_randomization_io.py tests/test_randomization.py tests/test_randomization_io.py tests/test_research_workers.py tests/test_public_api.py > /evidence/linux-focused.log 2>&1
/runtime/bin/python examples/research/strategy_family_randomization.py --trials 99 --workers 2 --output /evidence/linux-example > /evidence/linux-example.log 2>&1
/runtime/bin/python - <<'IDENTITY'
from pathlib import Path
import hashlib,json,platform,numpy,polars
from gambit import FamilyRandomizationResult
r=FamilyRandomizationResult.load('/evidence/linux-example/family.qp02')
Path('/evidence/linux-identity.json').write_text(json.dumps({'python':platform.python_version(),'platform':platform.platform(),'numpy':numpy.__version__,'polars':polars.__version__,'design_sha256':r.design_sha256,'results_sha256':r.results_sha256,'source_sha256':{n:hashlib.sha256((Path('/work/src/gambit')/n).read_bytes()).hexdigest() for n in ('family_randomization.py','family_randomization_io.py','randomization.py','research_workers.py')}},indent=2)+'\n')
IDENTITY
