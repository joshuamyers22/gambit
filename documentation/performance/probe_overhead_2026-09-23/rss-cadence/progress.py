import json,time
from pathlib import Path
p=Path(__file__).parent/'full-volume-overhead'
a=json.loads((p/'experiment.json').read_text())
rows=[json.loads(f.read_text()) for f in sorted(p.glob('*/trial.json'))]
conditions=[c for r in rows for c in (r['conditions_before'],r['conditions_after'])]
print(json.dumps(dict(completed=len(rows),planned=60,failures=[r['trial_id'] for r in rows if r['status']!='ok'],identity_changes=sum(r['identity']!=a['identity'] for r in rows),native_attested=all(r['build_attested'] for r in rows),ac_power=all(c['power']=="Now drawing from 'AC Power'" for c in conditions),thermal_observations=sorted(set(c['thermal'] for c in conditions)),active=[d.name for d in p.iterdir() if d.is_dir() and not (d/'trial.json').exists()],summary_ready=(p/'summary.json').exists()),indent=2))
