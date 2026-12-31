#!/bin/sh
set -eu
export DEBIAN_FRONTEND=noninteractive OPENBLAS_NUM_THREADS=1 POLARS_MAX_THREADS=1
apt-get update -qq
apt-get install -y -qq --no-install-recommends libzip-dev procps > /evidence/linux-packages.log 2>&1
/tools/bin/uv pip install --python /runtime/bin/python 'Cython==3.3.2' wheel 'statsmodels==0.15.0' 'pytest==9.1.1' 'polars[rtcompat]==1.44.1' 'PyYAML==6.0.3' 'python-dateutil==2.9.0.post0' 'sortedcontainers==2.4.0' > /evidence/linux-python-packages.log 2>&1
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
/runtime/bin/python -m pytest -q tests/test_regression_diagnostics.py tests/test_regression_diagnostics_io.py tests/test_public_api.py > /evidence/linux-focused.log 2>&1
/runtime/bin/python examples/research/regression_diagnostics.py --plan /source/documentation/research/qp03_regression_2026-12-31/analysis-plan.md --output /evidence/linux-example-final > /evidence/linux-example-final.log 2>&1
/runtime/bin/python - <<'IDENTITY'
from pathlib import Path
import hashlib,json,platform,numpy,polars,statsmodels
from gambit import RegressionDiagnosticResult
r=RegressionDiagnosticResult.load('/evidence/linux-example-final/influential.qp03')
mac=RegressionDiagnosticResult.load('/evidence/example-final/influential.qp03')
numpy.testing.assert_allclose(r.table('coefficients')['estimate'],mac.table('coefficients')['estimate'],atol=1e-10,rtol=1e-10)
numpy.testing.assert_allclose(r.report['model']['covariance'],mac.report['model']['covariance'],atol=1e-10,rtol=1e-9)
assert r.report['summary']==mac.report['summary']
assert r.table('observations').filter(polars.col('fit_used')).sort('cooks_distance',descending=True)['row_id'][0]=='synthetic-17'
Path('/evidence/linux-identity.json').write_text(json.dumps({'python':platform.python_version(),'platform':platform.platform(),'numpy':numpy.__version__,'polars':polars.__version__,'statsmodels':statsmodels.__version__,'input_sha256':r.data.input_sha256,'fit_sha256':r.report['fit_sha256'],'results_sha256':r.results_sha256,'mac_artifact_loaded':mac.results_sha256,'cross_platform_numerical_parity':'coefficients/covariance within 1e-10 absolute, 1e-9 relative; identical decisions','source_sha256':{n:hashlib.sha256((Path('/work/src/gambit')/n).read_bytes()).hexdigest() for n in ('regression_diagnostics.py','_regression_fit.py','regression_diagnostics_io.py')}},indent=2)+'\n')
IDENTITY
