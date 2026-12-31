"""Freeze full actual packages for the Python-only SP-06 comparison."""
import argparse
import hashlib
import ast
import json
from pathlib import Path
import platform
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--baseline',type=Path,required=True)
args=parser.parse_args()
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
args.output.mkdir(parents=True,exist_ok=True)
for variant in ['before','after']:
    destination=args.output/variant
    destination.mkdir(exist_ok=False)
    shutil.copytree(ROOT/'src',destination/'src',ignore=shutil.ignore_patterns('__pycache__','*.egg-info'))
    source=destination/'src/gambit/market_data.py'
    if variant=='before':shutil.copy2(args.baseline,source)
    inventory={str(p.relative_to(destination/'src')):sha(p) for p in sorted((destination/'src').rglob('*')) if p.is_file()}
    text=source.read_text();node=next(n for n in ast.parse(text).body if isinstance(n,ast.ClassDef) and n.name=='PointInTimeMarketData')
    class_source=''.join(text.splitlines(True)[node.lineno-1:node.end_lineno])
    # inspect.getsource(class) also includes its dataclass decorator.
    class_source=''.join(text.splitlines(True)[min([node.lineno]+[d.lineno for d in node.decorator_list])-1:node.end_lineno])
    (destination/'identity.json').write_text(json.dumps(dict(source_sha256=sha(source),class_source_sha256=hashlib.sha256(class_source.encode()).hexdigest(),inventory=inventory,
        starting_revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        platform=platform.platform(),python=sys.version),indent=2)+'\n')
print(args.output)
