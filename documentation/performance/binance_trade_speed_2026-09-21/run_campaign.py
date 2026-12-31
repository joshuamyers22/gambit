import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

repo = Path('/Users/jkm0607/Projects/gambit')
output = Path(__file__).parent
root = Path('/Volumes/HBK_ARCHIVE/singapore_swindler/binance_spot_ticks/top50_2025-09_2026-08')
env = dict(os.environ, PYTHONPATH=str(repo / 'src'))
manifest = dict(started=time.time(), source_root=str(root), trials=[],
                runner_sha256=hashlib.sha256((repo/'benchmarks/binance_trade_replay.py').read_bytes()).hexdigest(),
                scope='Exploratory real-trade factor throughput; not FIFO promotion',
                outer_timeout_seconds=900, order='direct/ring then ring/direct per symbol',
                cache='Every worker verifies SHA256 before timing; no cold-cache claim')
(output/'campaign.json').write_text(json.dumps(manifest, indent=2)+'\n')
for repeat, paths in enumerate((('direct', 'in_place'), ('in_place', 'direct')), 1):
    for symbol in ('BTCUSDT', 'ETHUSDT'):
        for path in paths:
            name = f'{symbol}-{path}-{repeat}'
            command = [str(repo/'.venv/bin/python'), str(repo/'benchmarks/binance_trade_replay.py'),
                       '--root', str(root), '--receipt', str(root/f'receipts/{symbol}-2025-09.json'),
                       '--path', path, '--output', str(output/f'{name}.json')]
            print('START', name, flush=True)
            before = time.monotonic()
            with (output/f'{name}.log').open('w') as log:
                result = subprocess.run(command, cwd=repo, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=900)
            manifest['trials'].append(dict(name=name, exit_code=result.returncode, command=command,
                                            worker_wall_seconds=time.monotonic()-before))
            (output/'campaign.json').write_text(json.dumps(manifest, indent=2)+'\n')
            print((output/f'{name}.log').read_text(), flush=True)
            if result.returncode:
                raise SystemExit(result.returncode)
for symbol in ('BTCUSDT', 'ETHUSDT'):
    results = [json.loads((output/f'{trial["name"]}.json').read_text()) for trial in manifest['trials']
               if trial['name'].startswith(symbol)]
    assert all(r['factors'] == results[0]['factors'] for r in results), symbol
manifest['full_volume_native_direct_ring_parity'] = 'exact for both symbols across all four trials'
manifest['finished'] = time.time()
(output/'campaign.json').write_text(json.dumps(manifest, indent=2)+'\n')
print('COMPLETE: all full-volume native snapshots match', flush=True)
