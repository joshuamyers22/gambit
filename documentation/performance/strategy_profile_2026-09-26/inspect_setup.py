"""Supplemental setup profile and source-inspection counts; no caching changes."""
import cProfile
import hashlib
import json
import pstats
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = Path('/Users/jkm0607/Projects/gambit')
sys.path.insert(0, str(REPO / 'examples/notebooks'))
from build_example_strategy import build_example_strategy  # noqa: E402

from gambit import execution_identity  # noqa: E402

profile = cProfile.Profile()
strategy = profile.runcall(build_example_strategy)
profile.dump_stats(str(ROOT / 'setup.pstats'))
with (ROOT / 'setup-profile.txt').open('w') as output:
    pstats.Stats(profile, stream=output).sort_stats('cumulative').print_stats(45)
stats = pstats.Stats(profile)
rows = [dict(file=k[0], line=k[1], function=k[2], calls=v[1], self_seconds=v[2], cumulative_seconds=v[3])
        for k, v in stats.stats.items()]
(ROOT / 'setup-profile.json').write_text(json.dumps(dict(total_seconds=stats.total_tt, functions=rows), indent=2) + '\n')
original = execution_identity.inspect.getsource
calls = []


def counted(target):
    call = dict(target=f'{target.__module__}.{target.__qualname__}', object_id=id(target))
    calls.append(call)
    try:
        source = original(target)
    except (OSError, TypeError) as error:
        call['error'] = type(error).__name__
        raise
    call['source_sha256'] = hashlib.sha256(source.encode()).hexdigest()
    return source


execution_identity.inspect.getsource = counted
try:
    provenance = strategy.capture_execution_provenance()
finally:
    execution_identity.inspect.getsource = original
ordinary = strategy.capture_execution_provenance()
assert provenance.execution_manifest_json == ordinary.execution_manifest_json
counts = Counter(c['target'] for c in calls)
record = dict(diagnostic_only=True, calls=calls, by_target=dict(counts), total_calls=len(calls),
              unique_target_objects=len({c['object_id'] for c in calls}), manifest_unchanged=True,
              recommendation='Consider source-only deduplication within a single provenance capture; continue describing current parameters and registrations.')
(ROOT / 'source-inspection.json').write_text(json.dumps(record, indent=2, sort_keys=True) + '\n')
print(json.dumps(dict(total_calls=len(calls), unique_targets=record['unique_target_objects'], by_target=dict(counts))))
