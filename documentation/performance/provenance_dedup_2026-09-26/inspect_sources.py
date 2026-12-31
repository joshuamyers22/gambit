"""Count source reads outside performance trials and verify capture freshness."""
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, '/Users/jkm0607/Projects/gambit/examples/notebooks')
from build_example_strategy import build_example_strategy  # noqa: E402

from gambit import execution_identity  # noqa: E402

variant = sys.argv[1]
strategy = build_example_strategy()
original = execution_identity.inspect.getsource
calls = []


def counted(target):
    calls.append(f'{target.__module__}.{target.__qualname__}')
    return original(target)


execution_identity.inspect.getsource = counted
try:
    first = strategy.capture_execution_provenance()
    first_calls = calls.copy()
    calls.clear()
    second = strategy.capture_execution_provenance()
finally:
    execution_identity.inspect.getsource = original
assert first == second
assert first_calls == calls
assert len(calls) == (30 if variant == 'baseline' else 12)
record = dict(variant=variant, calls=len(calls), targets=dict(Counter(calls)),
              fresh_on_second_capture=True, manifest=first.execution_manifest_json)
(ROOT / f'source-inspection-{variant}.json').write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps({k: v for k, v in record.items() if k != 'manifest'}, indent=2))
