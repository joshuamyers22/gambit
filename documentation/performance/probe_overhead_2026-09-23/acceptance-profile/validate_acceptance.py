import json,os,sys
from pathlib import Path
root=Path(__file__).parent
candidate=Path('/Users/jkm0607/Projects/gambit-lat09-acceptance-probes')
os.environ['PYTHONPATH']=str(candidate/'src')
sys.path[:0]=[str(candidate/'src'),str(candidate/'benchmarks')]
from controlled_replay import identity,reference_matches,build_attested,run_trial
from replay_contract import EXPECTED,workload,write_json,summarize
build=json.loads((root.parent/'lat09-2026-09-20/retained-native-build.json').read_text())
observed=identity()
assert observed['dirty_state']=='' and reference_matches(observed) and build_attested(build,observed)
write_json(root/'validation-plan.json',dict(identity=observed,scenarios=['fifo-3y-sparse-v1','fifo-1m-dense-v1','fifo-2m-dense-v1'],purpose='acceptance-profile correctness and safety validation; not the 200-trial qualification campaign',thresholds_unchanged=True))
trials=[]
for name in ('fifo-3y-sparse-v1','fifo-1m-dense-v1','fifo-2m-dense-v1'):
 trial=run_trial(root/name,workload(name),session_id='acceptance-profile-validation',build_manifest=build)
 assert trial['status']=='ok' and trial['measurement_profile']=='acceptance-v1' and not trial['diagnostic'],trial
 assert trial['identity']==observed and trial['build_attested'] and trial['reference_host_matches']
 assert trial['measurement']['controls']==EXPECTED[name]
 worker=json.loads((root/name/'worker-result.json').read_text())
 assert worker['measured_ticks']==workload(name)['ticks']
 assert worker['measurement_profile']=='acceptance-v1' and worker['batch_metrics'] is None
 assert all(worker['timing'][key] is None for key in ('generation_seconds','load_decode_seconds','input_hash_seconds'))
 assert trial['supervisor']['shutdown']['status']=='exited'
 trials.append(trial)
 print(json.dumps(dict(scenario=name,status=trial['status'],profile=trial['measurement_profile'],measurement=trial['measurement'])),flush=True)
summary=summarize(trials)
assert summary['timing_gate']=='ineligible'
write_json(root/'validation-summary.json',dict(canonical_parity=True,ordinary_acceptance_profile=True,all_optional_batch_stage_times_null=True,thresholds_unchanged=True,qualification_summary=summary))
