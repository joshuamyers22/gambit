"""Retain exact candidate full local validation, without rebuilding its runtime."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime, timezone

root = Path(__file__).parent
candidate = Path('/Users/jkm0607/Projects/gambit-lat09-acceptance-validation')
expected = '4e3282a2d34a878bed83a4b5c38e448f017ec971'
env = dict(os.environ, PYTHONPATH=str(candidate / 'src'))
env['PATH'] = str(Path(sys.executable).parent) + os.pathsep + env['PATH']
def git(*args):
    return subprocess.check_output(['git', *args], cwd=candidate).decode().strip()
def artifacts():
    return {str(p.relative_to(candidate)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (candidate / 'src').rglob('*.so')}
def save(name, data):
    with (root / name).open('x') as stream:
        json.dump(data, stream, indent=2)
        stream.write('\n')
assert git('rev-parse', 'HEAD') == expected and git('status', '--porcelain') == ''
before = artifacts()
assert '9bb6074a0149a302edd4a1f8ab3063f3ae830b15418342738dcacfde450ffb39' in before.values()
save('qualification-candidate.json', dict(candidate=str(candidate), candidate_commit=expected,
     candidate_tree=git('rev-parse', 'HEAD^{tree}'), artifacts=before,
     reviewer='Joshua Myers', independent_review='pending'))
lint = ['src', 'tests', 'tools'] + ['benchmarks/' + n + '.py' for n in (
    'controlled_replay', 'replay_contract', 'profile_replay', 'fifo_parity',
    'controlled_handoff', 'build_handoff_variant', 'replay_input',
    'input_comparison', 'batch_metrics', 'batch_observability')]
commands = [
    ('lock', ['uv', 'lock', '--check']),
    ('lint', [sys.executable, '-m', 'ruff', 'check', *lint]),
    ('type', [sys.executable, '-m', 'mypy']),
    ('tests', [sys.executable, '-m', 'pytest', '--cov=gambit', '--cov-report=term-missing']),
    ('coverage-policy', [sys.executable, 'tools/check_coverage_policy.py']),
    ('mutation-financial', [sys.executable, 'tools/run_financial_mutations.py']),
    ('native-warnings', [sys.executable, 'tools/check_native_warnings.py']),
    ('docs', [sys.executable, '-m', 'sphinx', '-W', '--keep-going', '-b', 'html', 'documentation/source', 'documentation/generated']),
    ('docs-clean', [sys.executable, 'tools/check_clean_paths.py', 'documentation/source']),
    ('notebook-clean', [sys.executable, 'tools/check_notebook_cleanliness.py']),
    ('build', ['uv', 'build', '--python', sys.executable]),
    ('twine', [sys.executable, '-m', 'twine', 'check', '__DISTRIBUTIONS__']),
    ('artifacts', [sys.executable, 'tools/verify_release_artifacts.py', 'dist']),
]
rows = []
for name, command in commands:
    if command[-1] == '__DISTRIBUTIONS__':
        command = command[:-1] + [str(p) for p in sorted(p for p in (candidate / 'dist').iterdir() if p.name.endswith(('.whl', '.tar.gz')))]
    print('START ' + name, flush=True)
    started = datetime.now(timezone.utc).isoformat()
    with (root / (name + '.log')).open('x') as stream:
        result = subprocess.run(command, cwd=candidate, env=env, stdout=stream, stderr=subprocess.STDOUT)
    rows.append(dict(name=name, command=command, started_at=started, returncode=result.returncode))
    print('END ' + name + ' ' + str(result.returncode), flush=True)
    if result.returncode:
        break
unchanged = before == artifacts() and git('status', '--porcelain') == '' and git('rev-parse', 'HEAD') == expected
save('local-validation.json', dict(candidate=expected, checks=rows, candidate_unchanged=unchanged,
     passed=len(rows) == len(commands) and all(r['returncode'] == 0 for r in rows) and unchanged))
raise SystemExit(0 if len(rows) == len(commands) and all(r['returncode'] == 0 for r in rows) and unchanged else 1)
