"""Execute the actual audit workflow command with a deterministic make stand-in."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import yaml

ROOT=Path(__file__).resolve().parents[3]
config=yaml.load((ROOT/'.github/workflows/ci.yml').read_text(),Loader=yaml.BaseLoader)
command=next(s['run'] for s in config['jobs']['dependency-audit']['steps'] if 'make audit' in s.get('run',''))
rows=[]
with tempfile.TemporaryDirectory(prefix='gambit-audit-loop-') as directory:
    root=Path(directory)
    program=root/'make'
    program.write_text('#!'+sys.executable+'\nimport os,sys\nfrom pathlib import Path\n'
        'version=next(a.split("=",1)[1] for a in sys.argv if a.startswith("AUDIT_PYTHON="))\n'
        'with Path(os.environ["GAMBIT_AUDIT_LOG"]).open("a") as f:f.write(version+"\\n")\n'
        'raise SystemExit(1 if version==os.environ["GAMBIT_FAIL_AUDIT"] else 0)\n')
    program.chmod(0o755)
    for failure in ['none','3.10','3.11','3.12']:
        log=root/f'{failure}.log'
        env=dict(os.environ,PATH=str(root)+os.pathsep+os.environ['PATH'],GAMBIT_AUDIT_LOG=str(log),GAMBIT_FAIL_AUDIT=failure)
        result=subprocess.run(['/bin/bash','-e','-c',command],cwd=ROOT,env=env,capture_output=True,text=True,timeout=10)
        assert result.returncode==(0 if failure=='none' else 1)
        assert log.read_text().splitlines()==['3.10','3.11','3.12']
        rows.append(dict(injected_failure=failure,returncode=result.returncode,all_versions_visited=True))
print(json.dumps(dict(status='passed',cases=rows)))
