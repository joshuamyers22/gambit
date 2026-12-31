"""Recompute the fixed campaign's decision from every retained worker report."""
import hashlib
import json
import math
from pathlib import Path
import sys

import numpy as np

root = Path(__file__).parent
campaign = root / "full-volume-overhead"
candidate = Path('/Users/jkm0607/Projects/gambit-lat09-probe-cadence')
sys.path.insert(0, str(candidate / 'benchmarks'))
from replay_contract import EXPECTED

experiment = json.loads((campaign / 'experiment.json').read_text())
summary = json.loads((campaign / 'summary.json').read_text())
assert experiment['planned_pairs'] == summary['pairs'] == 30
assert summary['full_volume'] and summary['measured_ticks_per_trial'] == 946944000
assert len(list(campaign.glob('*/trial.json'))) == 60
assert hashlib.sha256((candidate / 'benchmarks/controlled_replay.py').read_bytes()).hexdigest() == experiment['identity']['runner_sha256']
rows = []
workers = []
for pair in range(1, 31):
    for mode in ('timers_only', 'full'):
        directory = campaign / f'{pair:03d}-{mode}'
        trial = json.loads((directory / 'trial.json').read_text())
        worker = json.loads((directory / 'worker-result.json').read_text())
        assert trial['status'] == 'ok' and worker['status'] == 'ledger_reconciled'
        assert trial['identity'] == worker['identity'] == experiment['identity']
        assert trial['workload'] == worker['workload'] == experiment['workload']
        assert trial['measurement']['controls'] == worker['controls'] == EXPECTED['fifo-3y-sparse-v1']
        assert trial['build_attested'] and trial['reference_host_matches']
        assert worker['measured_ticks'] == 946944000
        assert trial['diagnostic'] == dict(instrumentation=mode, prefix_ticks=946944000)
        assert worker['input_mode'] == 'legacy' and worker['batch_metrics'] is None
        assert trial['supervisor']['shutdown']['status'] == 'exited'
        assert trial['supervisor']['rss_poll_interval_seconds'] == .02
        assert 0 < trial['supervisor']['rss_poll_count'] <= math.ceil(trial['supervisor']['process_seconds'] / .02) + 1
        assert trial['measurement']['peak_rss_bytes'] <= 512 * 1024**2
        for conditions in (trial['conditions_before'], trial['conditions_after']):
            assert conditions['power'] == "Now drawing from 'AC Power'"
            assert 'lowpowermode         0' in conditions['power_settings']
            assert 'Error:' not in conditions['thermal']
            assert 'No thermal warning level has been recorded' in conditions['thermal']
        assert all(math.isfinite(trial['measurement'][name]) and trial['measurement'][name] > 0
                   for name in ('execution_seconds', 'harness_seconds'))
        rows.append(trial)
        workers.append(worker)

audit = dict(trials=60, pairs=30, records_per_worker=946944000,
             total_records=60 * 946944000, candidate=experiment['identity']['revision'],
             canonical_parity=True, identity_and_build_match=True,
             conditions='AC, low-power off, no reported thermal warning',
             peak_rss_mib=max(r['measurement']['peak_rss_bytes'] for r in rows) / 2**20,
             metrics={})
for name in ('execution_seconds', 'harness_seconds'):
    effects = np.array([rows[i+1]['measurement'][name] / rows[i]['measurement'][name] - 1
                        for i in range(0, 60, 2)])
    indices = np.random.default_rng(20260920).integers(0, 30, size=(10000, 30))
    interval = np.quantile(np.median(effects[indices], axis=1), [.025, .975]).tolist()
    assert effects.tolist() == summary['metrics'][name]['pair_relative_overheads']
    assert interval == summary['metrics'][name]['paired_bootstrap_95_interval']
    assert float(np.median(effects)) == summary['metrics'][name]['median_relative_overhead']
    audit['metrics'][name] = dict(median_relative_overhead=float(np.median(effects)),
                                paired_bootstrap_95_interval=interval,
                                first_half_median=float(np.median(effects[:15])),
                                second_half_median=float(np.median(effects[15:])),
                                timers_first_median=float(np.median(effects[::2])),
                                full_first_median=float(np.median(effects[1::2])),
                                minimum=float(min(effects)), maximum=float(max(effects)),
                                upper_bound_within_target=interval[1] <= .01)
audit['instrumentation_gate'] = summary['metrics']['execution_seconds']['conclusion']
audit['rss_queries'] = {mode: dict(minimum=min(r['supervisor']['rss_poll_count'] for r in rows if r['diagnostic']['instrumentation'] == mode),
                                 maximum=max(r['supervisor']['rss_poll_count'] for r in rows if r['diagnostic']['instrumentation'] == mode))
                        for mode in ('timers_only', 'full')}
with (root / 'evidence-review.json').open('x') as output:
    json.dump(audit, output, indent=2)
    output.write('\n')
print(json.dumps(audit, indent=2))
