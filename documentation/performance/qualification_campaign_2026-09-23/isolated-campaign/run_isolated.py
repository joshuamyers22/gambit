"""Pause only authorized running containers; always restore prior pause state."""
import json
from pathlib import Path
import signal
import subprocess
import sys
from datetime import datetime, timezone

from docker_isolation import states, check_isolation

root = Path(__file__).parent
child = None
interrupted = False


def save(name, record):
    with (root / name).open('x') as stream:
        json.dump(record, stream, indent=2)
        stream.write('\n')


def interrupt(signum, frame):
    global interrupted
    interrupted = True
    if child is not None and child.poll() is None:
        child.send_signal(signal.SIGINT)


signal.signal(signal.SIGINT, interrupt)
signal.signal(signal.SIGTERM, interrupt)
initial = states()
save('docker-before.json', dict(at=datetime.now(timezone.utc).isoformat(), containers=initial,
     authorization='User: Pause Docker containers, then restore them (Recommended)'))
targets = [row for row in initial if not row['paused']]
exitcode = 1
restored = []
try:
    for row in targets:
        if interrupted:
            raise RuntimeError('Interrupted before campaign launch')
        subprocess.run(['docker', 'pause', row['id']], check=True, timeout=30, stdout=subprocess.DEVNULL)
    check_isolation(root, 'all-paused')
    print(json.dumps(dict(paused=[r['name'] for r in targets], retained_preexisting_pauses=[r['name'] for r in initial if r['paused']])), flush=True)
    if interrupted:
        raise RuntimeError('Interrupted before campaign launch')
    # The wrapper is held awake by caffeinate; the runner supervises and reaps
    # its own worker process groups when interrupted.
    with (root / 'campaign.log').open('x') as log:
        child = subprocess.Popen([sys.executable, str(root / 'run_qualification.py')], stdout=log, stderr=subprocess.STDOUT)
        try:
            exitcode = child.wait(timeout=18000)
        except subprocess.TimeoutExpired:
            child.send_signal(signal.SIGINT)
            child.wait(timeout=15)
            raise RuntimeError('Campaign exceeded five-hour outer safety bound')
finally:
    for row in targets:
        try:
            current = {r['id']: r for r in states()}
            if row['id'] in current and current[row['id']]['paused']:
                subprocess.run(['docker', 'unpause', row['id']], check=True, timeout=30, stdout=subprocess.DEVNULL)
            after = {r['id']: r for r in states()}
            ok = row['id'] in after and after[row['id']]['running'] and not after[row['id']]['paused']
            restored.append(dict(id=row['id'], name=row['name'], restored=ok))
        except Exception as error:
            restored.append(dict(id=row['id'], name=row['name'], restored=False, error=str(error)))
    final = states()
    unchanged = {r['id']:(r['running'],r['paused']) for r in initial} == {r['id']:(r['running'],r['paused']) for r in final}
    save('docker-restoration.json', dict(at=datetime.now(timezone.utc).isoformat(), containers=final,
         restoration=restored, original_states_restored=unchanged, campaign_exitcode=exitcode))
    print(json.dumps(dict(campaign_exitcode=exitcode, original_container_states_restored=unchanged)), flush=True)
    if not unchanged:
        raise RuntimeError('Container restoration requires follow-up; inspect docker-restoration.json')
raise SystemExit(exitcode)
