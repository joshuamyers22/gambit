"""Recheck every raw observation independently of the runner's aggregate."""
import json
import math
from datetime import datetime
from pathlib import Path

root = Path(__file__).parent
def read(path):
    return json.loads(path.read_text())
plan = read(root / 'qualification/plan.json')
rows = []
session_details = []
for session in range(1, 5):
    directory = root / f'qualification/session-{session}'
    paths = sorted(directory.glob('trial-*/trial.json'))
    assert len(paths) == 50
    evidence = read(directory / 'session-evidence.json')
    quiet_duration = (datetime.fromisoformat(evidence['quiet_period_end_utc']) -
                      datetime.fromisoformat(evidence['quiet_period_start_utc'])).total_seconds()
    assert quiet_duration >= 300
    assert evidence['ac_power'] and not evidence['low_power_mode']
    quiet = [read(directory / f'quiet-{minute}.json') for minute in range(1,6)]
    assert all(60 <= row['elapsed_seconds'] <= 90 for row in quiet)
    session_details.append(dict(session=session, quiet_seconds=quiet_duration,
        quiet_activity=[dict(at=row['observed_at'], top_cpu_deltas=row['top_cpu_deltas']) for row in quiet]))
    for path in paths:
        row = read(path)
        worker = read(path.with_name('worker-result.json'))
        assert row['status'] == 'ok' and row['failure_reason'] is None
        assert row['identity'] == worker['identity'] == plan['identity']
        assert row['identity']['dirty_state'] == ''
        assert row['measurement_profile'] == worker['measurement_profile'] == 'acceptance-v1'
        assert not row['diagnostic'] and not worker['diagnostic']
        assert row['input_mode'] == worker['input_mode'] == 'legacy'
        assert row['reference_host_matches'] and row['build_attested']
        assert row['session_evidence'] == evidence
        assert row['source']['kind'] == 'synthetic' and row['workload']['chunk_size'] == 65521
        assert row['workload']['ticks'] == worker['measured_ticks'] == worker['portfolio']['processed'] == 946944000
        assert row['measurement']['controls'] == worker['controls'] == dict(
            input_sha256='8e03b1e7d62ff6683a055718ef7818cf5188a56bf48084a1df1fb7095369465f',
            result_sha256='5e663f1117533205af50d1297faae98a791b720dff2215386fecb09272c8b2d6',
            order_count=88776, fill_count=595838)
        assert worker['validation']['ledger_reconciled'] and worker['validation']['canonical_controls_checked']
        assert worker['batch_metrics'] is None
        assert all(worker['timing'][name] is None for name in
                   ('generation_seconds','load_decode_seconds','input_hash_seconds'))
        assert row['supervisor']['shutdown']['status'] == 'exited'
        assert row['supervisor']['rss_poll_interval_seconds'] == .02 and row['supervisor']['rss_poll_count'] > 0
        for conditions in (row['conditions_before'], row['conditions_after']):
            assert 'AC Power' in conditions['power']
            assert any(line.split() == ['lowpowermode','0'] for line in conditions['power_settings'].splitlines())
            assert 'No thermal warning level has been recorded' in conditions['thermal']
            assert 'No performance warning level has been recorded' in conditions['thermal']
        rows.append(row)
assert len(rows) == len({row['trial_id'] for row in rows}) == 200
docker = [json.loads(line) for line in (root / 'docker-observations.jsonl').read_text().splitlines()]
assert len(docker) == 422 and all(row['valid'] for row in docker)
assert read(root / 'docker-restoration.json')['original_states_restored']
metrics = {}
limits = dict(execution_seconds=(5,7.5),harness_seconds=(75,90),peak_rss_bytes=(536870912,536870912))
for name,(ceiling,maximum) in limits.items():
    values = sorted(row['measurement'][name] for row in rows)
    misses = sum(value > ceiling for value in values)
    metrics[name] = dict(count=len(values), p50=values[99],p95=values[189],p99=values[197],
                         maximum=values[-1],above_primary_ceiling=misses,
                         above_maximum=sum(value > maximum for value in values))
    if name != 'peak_rss_bytes':
        metrics[name]['binomial_lower_tail_at_95pct_success'] = sum(
            math.comb(200,k) * .05**k * .95**(200-k) for k in range(misses+1))
timing_pass = all(m['above_primary_ceiling'] <= (0 if name == 'peak_rss_bytes' else 4)
                  and m['above_maximum'] == 0 for name,m in metrics.items())
summary = read(root / 'qualification/summary.json')
assert summary['timing_gate'] == ('pass' if timing_pass else 'fail')
assert not summary['ineligibility_reasons']
for name,m in metrics.items():
    for key in ('count','p50','p95','p99','maximum'):
        assert summary[name][key] == m[key]
record = dict(candidate=plan['identity']['revision'], trials=200,total_records=200*946944000,
              raw_observations_verified=True,docker_checks=len(docker),containers_restored=True,
              timing_gate=summary['timing_gate'],metrics=metrics,sessions=session_details,
              interpretation='Arithmetic and provenance audit, not independent human signoff. Confidence interpretation requires credible independence; review correlation separately.')
with (root / 'qualification/raw-audit.json').open('x') as stream:
    json.dump(record,stream,indent=2)
    stream.write('\n')
print(json.dumps(dict(trials=200,timing_gate=summary['timing_gate'],metrics=metrics),indent=2))
