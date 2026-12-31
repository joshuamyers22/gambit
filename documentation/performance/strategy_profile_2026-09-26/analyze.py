"""Recompute stage timing and targeted profile observations from raw reports."""
import ast
import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = Path('/Users/jkm0607/Projects/gambit')


def read(path):
    return json.loads(path.read_text())


def distribution(values):
    return dict(count=len(values), minimum=min(values), median=statistics.median(values), maximum=max(values))


completed = read(ROOT / 'complete.json')
assert completed['status'] == 'all_result_frames_and_counts_match'
reports = [read(ROOT / r['directory'] / 'result.json') for r in completed['workers']]
assert len(reports) == 8 and all(r['controls'] == reports[0]['controls'] and r['telemetry'] == reports[0]['telemetry'] for r in reports)
baseline = [r for r in reports if r['mode'] == 'baseline']
stages = {name: distribution([next(s['elapsed_seconds'] for s in r['stages'] if s['name'] == name) for r in baseline])
          for name in [s['name'] for s in baseline[0]['stages']]}
for name in baseline[0]['coarse_timings']:
    stages[name] = distribution([r['coarse_timings'][name] for r in baseline])
for r in baseline:
    assert 0 <= r['run_unattributed_seconds'] < .001

# Resolve class methods sharing __call__/position names by their source line.
qualnames = {}
for file in (REPO / 'src/gambit').glob('*.py'):
    tree = ast.parse(file.read_text())

    def visit(node, parents=()):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                name = (*parents, child.name)
                qualnames[(str(file), child.lineno)] = '.'.join(name)
                for deco in getattr(child, 'decorator_list', []):
                    qualnames[(str(file), deco.lineno)] = '.'.join(name)
                visit(child, name)
            else:
                visit(child, parents)

    visit(tree)
target_names = {'Strategy.run_rules', 'Strategy._generate_order_iterations', 'Strategy._get_orders',
                'Strategy._sim_market', 'SimpleMarketSimulator.__call__', 'Account.position', 'Account.add_trades',
                'Account.calc', 'Strategy._backtest_result', 'Strategy.capture_execution_provenance',
                'PriceFuncDict.__call__', 'Strategy._update_current_orders'}
functions = {}
for item in completed['workers']:
    if 'profile' not in item['directory']:
        continue
    profile = read(ROOT / item['directory'] / 'profile.json')
    assert abs(sum(r['self_seconds'] for r in profile['functions']) - profile['total_seconds']) < 1e-8
    for row in profile['functions']:
        qualified = qualnames.get((row['file'], row['line']), row['function'])
        if qualified in target_names:
            functions.setdefault(qualified, []).append(row)
assert all(len(rows) == 3 for rows in functions.values())
summary = dict(diagnostic_only=True, workload='bundled AAPL example; 7410 bars, 20 trades; not production qualification',
               baseline_run_seconds=distribution([r['run_seconds'] for r in baseline]),
               baseline_factory_seconds=distribution([r['factory_seconds'] for r in baseline]),
               baseline_factory_plus_run_seconds=distribution([r['factory_seconds']+r['run_seconds'] for r in baseline]),
               baseline_stages=stages, telemetry=reports[0]['telemetry'], final_pnl=reports[0]['final_pnl'],
               baseline_peak_rss_bytes=distribution([r['peak_rss_bytes'] for r in baseline]),
               profiled_run_seconds=distribution([r['run_seconds'] for r in reports if r['mode'] == 'profile']),
               profiled_functions={name: dict(calls=distribution([r['calls'] for r in rows]),
                   cumulative_seconds=distribution([r['cumulative_seconds'] for r in rows]),
                   self_seconds=distribution([r['self_seconds'] for r in rows])) for name, rows in functions.items()},
               source_inspection=read(ROOT / 'source-inspection.json'),
               limitations='Profile cumulative times overlap; never sum them. Factory work includes indicator/signal preparation. '
                           'Coarse timings use two wrappers; standard stage telemetry retained in all modes. '
                           'Result hashing/IPC writes excluded from run timer. No speedup measured.')
(ROOT / 'analysis.json').write_text(json.dumps(summary, indent=2, sort_keys=True) + '\n')
print(json.dumps({k: v for k, v in summary.items() if k not in ('source_inspection',)}, indent=2))
