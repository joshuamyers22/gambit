"""Freeze source-exact actual packages for an SP-07 paired comparison."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[3]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--baseline',type=Path,required=True)
args=parser.parse_args()
args.output.mkdir(parents=True,exist_ok=True)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for variant in ['before','after']:
    out=args.output/variant;out.mkdir(exist_ok=False)
    shutil.copytree(ROOT/'src',out/'src',ignore=shutil.ignore_patterns('__pycache__','*.egg-info'))
    source=out/'src/gambit/portfolio.py'
    if variant=='before':shutil.copy2(args.baseline,source)
    (out/'identity.json').write_text(json.dumps(dict(source_sha256=sha(source),python=sys.version,
        starting_revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        inventory={str(p.relative_to(out/'src')):sha(p) for p in sorted((out/'src').rglob('*')) if p.is_file()}),indent=2)+'\n')
print(args.output)
