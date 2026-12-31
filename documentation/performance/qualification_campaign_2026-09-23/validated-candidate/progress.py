import json
from pathlib import Path

root = Path(__file__).parent
rows = [json.loads(p.read_text()) for p in sorted((root / 'qualification').glob('session-*/trial-*/trial.json'))]
quiet = sorted((root / 'qualification').glob('session-*/quiet-*.json'))
out = dict(completed=len(rows), failed=sum(r['status'] != 'ok' for r in rows),
           latest_quiet=str(quiet[-1].relative_to(root)) if quiet else None)
if rows:
    good = [r['measurement'] for r in rows if r['status'] == 'ok']
    out.update(last_session=rows[-1]['session_id'],
               execution_misses=sum(r['execution_seconds'] > 5 for r in good),
               harness_misses=sum(r['harness_seconds'] > 75 for r in good),
               max_execution=max(r['execution_seconds'] for r in good),
               max_harness=max(r['harness_seconds'] for r in good),
               max_rss_mib=max(r['peak_rss_bytes'] for r in good) / 1024**2)
print(json.dumps(out))
log = (root / 'campaign.log').read_text().splitlines()
print('\n'.join(log[-2:]))
