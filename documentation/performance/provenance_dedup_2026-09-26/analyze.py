"""Analyze the fixed paired screen; no selective removal or extension."""
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import polars as pl
from polars.testing import assert_frame_equal

ROOT = Path(__file__).resolve().parent
REPO = Path('/Users/jkm0607/Projects/gambit')
plan = json.loads((ROOT / 'plan.json').read_text())
complete = json.loads((ROOT / 'complete.json').read_text())
assert complete['workers'] == 2 * plan['pairs']
records = {variant: [json.loads((ROOT / f'{pair:02d}-{variant}' / 'result.json').read_text())
                     for pair in range(plan['pairs'])] for variant in ('baseline', 'candidate')}
rng = np.random.default_rng(plan['bootstrap']['seed'])
indices = rng.integers(0, plan['pairs'], (plan['bootstrap']['resamples'], plan['pairs']))


def summarize(values):
    return dict(median=float(np.median(values)), p95=float(np.quantile(values, .95)),
                minimum=float(np.min(values)), maximum=float(np.max(values)))


def compare(baseline, candidate):
    b, c = np.array(baseline), np.array(candidate)
    improvements = 100 * (1 - c / b)
    interval = np.quantile(np.median(improvements[indices], axis=1), [.025, .975])
    return dict(baseline=summarize(b), candidate=summarize(c),
                paired_median_improvement_pct=float(np.median(improvements)),
                paired_bootstrap_95_ci_pct=interval.tolist(),
                p95_change_pct=float(100 * (np.quantile(c, .95) / np.quantile(b, .95) - 1)),
                maximum_change_pct=float(100 * (np.max(c) / np.max(b) - 1)))


metrics = {}
for key in ('run_seconds', 'factory_seconds', 'combined_seconds', 'peak_rss_bytes'):
    metrics[key] = compare(*[[r[key] for r in records[v]] for v in ('baseline', 'candidate')])
metrics['provenance_seconds'] = compare(*[
    [r['coarse_timings']['capture_execution_provenance'] for r in records[v]]
    for v in ('baseline', 'candidate')])

expected = records['baseline'][0]
frame_comparisons = 0
for variant, rows in records.items():
    for pair, record in enumerate(rows):
        for key in ('controls', 'telemetry', 'final_pnl'):
            assert record[key] == expected[key]
        assert {k: v for k, v in record['provenance'].items() if k != 'captured_at'} == {
            k: v for k, v in expected['provenance'].items() if k != 'captured_at'}
        for name in expected['controls']:
            frame = pl.read_ipc(ROOT / f'{pair:02d}-{variant}' / (name + '.arrow'))
            assert_frame_equal(frame, pl.read_ipc(ROOT / '00-baseline' / (name + '.arrow')), check_exact=True)
            frame_comparisons += 1

trades = pl.read_ipc(ROOT / '00-baseline/trades.arrow').to_dicts()
cash = -math.fsum(r['qty'] * r['price'] + r['commission'] + r['fee'] for r in trades)
assert abs(cash - expected['final_pnl'][0]['net_pnl']) < 1e-8
assert math.fsum(r['qty'] for r in trades) == 0

identity = json.loads((ROOT / 'identity-before.json').read_text())
changed = [p for p, digest in identity.items() if hashlib.sha256((REPO / p).read_bytes()).hexdigest() != digest]
assert sorted(changed) == ['src/gambit/execution_identity.py', 'src/gambit/strategy.py']
for name in ('execution_identity.py', 'strategy.py'):
    assert (REPO / 'src/gambit' / name).read_bytes() == (ROOT / 'candidate/gambit' / name).read_bytes()
limits = plan['acceptance']
gates = dict(
    run_median=metrics['run_seconds']['paired_median_improvement_pct'] >= limits['paired_median_run_improvement_minimum_pct'],
    run_interval=metrics['run_seconds']['paired_bootstrap_95_ci_pct'][0] > 0,
    combined_median=metrics['combined_seconds']['paired_median_improvement_pct'] > 0,
    combined_interval=metrics['combined_seconds']['paired_bootstrap_95_ci_pct'][0] > 0,
    run_p95=metrics['run_seconds']['p95_change_pct'] <= limits['p95_regression_maximum_pct'],
    combined_p95=metrics['combined_seconds']['p95_change_pct'] <= limits['p95_regression_maximum_pct'],
    peak_rss=metrics['peak_rss_bytes']['maximum_change_pct'] <= limits['peak_rss_regression_maximum_pct'],
    result_and_identity_parity=True,
)
summary = dict(metrics=metrics, gates=gates, screen_passed=all(gates.values()),
               frame_comparisons=frame_comparisons, source_changes=changed,
               telemetry=expected['telemetry'], final_pnl=expected['final_pnl'],
               run_fingerprint=expected['provenance']['run_fingerprint'],
               limitation='30 local pairs: bootstrap assumes independent pairs; no production/tail qualification.')
(ROOT / 'analysis.json').write_text(json.dumps(summary, indent=2, sort_keys=True) + '\n')
print(json.dumps(summary, indent=2))
