"""Predeclared thirty-pair full-volume probe comparison on frozen candidate."""
import json
import os
from pathlib import Path
import sys

root = Path(__file__).parent
candidate = Path('/Users/jkm0607/Projects/gambit-lat09-probe-cadence')
os.environ['PYTHONPATH'] = str(candidate / 'src')
sys.path[:0] = [str(candidate / 'src'), str(candidate / 'benchmarks')]
from controlled_replay import identity, reference_matches, build_attested, run_trial, observe_conditions
from profile_replay import overhead_summary, clock_calibration
from replay_contract import workload, write_json

build = json.loads((root.parent / 'lat09-2026-09-20/retained-native-build.json').read_text())
observed = identity()
assert reference_matches(observed), observed
assert observed['revision'] == 'ce10163012bdfca2cb67c471145da1b39fd79bdf'
assert observed['dirty_state'] == ''
assert build_attested(build, observed)
conditions = observe_conditions()
assert conditions['power'] == "Now drawing from 'AC Power'"
assert 'lowpowermode         0' in conditions['power_settings']
assert 'Error:' not in conditions['thermal']
output = root / 'full-volume-overhead'
output.mkdir(exist_ok=False)
spec = workload('fifo-3y-sparse-v1')
write_json(output / 'experiment.json', dict(planned_pairs=30, workload=spec, identity=observed,
    conditions_before=observe_conditions(), clock_calibration=clock_calibration(),
    acceptance=dict(execution_overhead_upper_95_bound=.01, bootstrap_resamples=10000, bootstrap_seed=20260920, planned_pairs=30, require_canonical_controls=True),
    candidate_change='pace parent RSS at independent 20 ms deadlines; retain immediate fixed batch JSON and all watchdog limits',
    prior_campaign='qualification_followup_2026-09-21 and lat09-probe-overhead-2026-09-22 both inconclusive; retained separately, not pooled',
    interpretation='diagnostic only; no selective extension or removal of pairs; no overhead subtraction'))
trials = []
for pair in range(30):
    for mode in (('timers_only', 'full') if pair % 2 == 0 else ('full', 'timers_only')):
        trial = run_trial(output / f'{pair+1:03d}-{mode}', spec,
            session_id='lat09-fixed-rss-cadence-full-volume-overhead', build_manifest=build,
            diagnostic=dict(instrumentation=mode, prefix_ticks=spec['ticks']))
        trials.append(trial)
        print(json.dumps(dict(pair=pair+1, mode=mode, status=trial['status'],
                              measurement=trial['measurement'])), flush=True)
        if trial['status'] != 'ok' or trial['identity'] != observed or not trial['build_attested'] or not trial['reference_host_matches']:
            write_json(output / 'failure.json', trial)
            raise SystemExit(1)
summary = overhead_summary(trials)
summary.update(full_volume=True, measured_ticks_per_trial=spec['ticks'],
               conditions_after=observe_conditions())
write_json(output / 'summary.json', summary)
print(json.dumps(summary), flush=True)
