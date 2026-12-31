"""Explicit Docker state observations, without recording container secrets."""
import json
import subprocess
from datetime import datetime, timezone


def states():
    ids = subprocess.check_output(['docker', 'ps', '--no-trunc', '--format', '{{.ID}}'], text=True, timeout=30).split()
    if not ids:
        return []
    lines = subprocess.check_output(['docker', 'inspect', '--format',
        '{{.Id}} {{.Name}} {{.State.Running}} {{.State.Paused}}', *ids], text=True, timeout=30).splitlines()
    return [dict(id=i, name=n.lstrip('/'), running=r == 'true', paused=p == 'true')
            for i, n, r, p in (line.split() for line in lines)]


def check_isolation(root, label):
    initial = json.loads((root / 'docker-before.json').read_text())['containers']
    current = states()
    expected = {row['id'] for row in initial}
    valid = {row['id'] for row in current} == expected and all(row['paused'] for row in current)
    row = dict(at=datetime.now(timezone.utc).isoformat(), label=label, valid=valid, containers=current)
    with (root / 'docker-observations.jsonl').open('a') as stream:
        stream.write(json.dumps(row, sort_keys=True) + '\n')
    if not valid:
        raise RuntimeError('Docker isolation changed; retain and invalidate this campaign')
