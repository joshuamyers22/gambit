"""Balanced verified cold/warm HDD comparison; four pairs per symbol/path/state."""
import hashlib
import json
import os
import random
import statistics
import subprocess
import time
from pathlib import Path

repo=Path('/Users/jkm0607/Projects/gambit')
output=Path(__file__).parent
root=Path('/Volumes/HBK_ARCHIVE/singapore_swindler/binance_spot_ticks/top50_2025-09_2026-08')
runner=repo/'benchmarks/binance_trade_replay.py'
env=dict(os.environ,PYTHONPATH=str(repo/'src'))
rng=random.Random(20260922)
manifest=dict(started=time.time(),runner_sha256=hashlib.sha256(runner.read_bytes()).hexdigest(),
              cache_helper_sha256=hashlib.sha256((repo/'benchmarks/cold_file_cache.py').read_bytes()).hexdigest(),
              repetitions=4,trials=[],disk_entry_id=4294969792,
              acceptance=dict(cold_resident_pages=0,warm_resident_fraction=1,
                              cold_minimum_physical_to_projected_ratio=.95,
                              warm_maximum_physical_bytes='max(1 MiB, 1% projected compressed bytes)',
                              quiet_seconds=.5,quiet_read_write_limit_bytes=1048576,
                              maximum_trial_write_bytes=1048576,maximum_candidate_rss_mib=384,
                              maximum_io_errors_or_retries=0,exact_factors=True,
                              cold_parallel_minimum_median_paired_improvement_percent=5),
              scope='OS-file-cache cold versus verified warm; hardware cache uncontrolled; no FIFO qualification')
(output/'campaign.json').write_text(json.dumps(manifest,indent=2)+'\n')
for repeat in range(1,5):
    cases=[(s,p) for s in ('BTCUSDT','ETHUSDT') for p in ('direct','in_place')]
    rng.shuffle(cases)
    for symbol,path in cases:
        states=('cold','warm') if repeat % 2 else ('warm','cold')
        for state in states:
            modes=('serial','parallel') if repeat % 2 else ('parallel','serial')
            for mode in modes:
                name=f'{symbol}-{path}-{state}-{repeat}-{mode}'
                command=[str(repo/'.venv/bin/python'),str(runner),'--root',str(root),
                         '--receipt',str(root/f'receipts/{symbol}-2025-09.json'),
                         '--path',path,'--decode-threads','1' if mode=='serial' else '4',
                         '--cache-mode',state,'--disk-entry-id','4294969792',
                         '--output',str(output/f'{name}.json')]
                print('START',name,flush=True)
                before=time.monotonic()
                with (output/f'{name}.log').open('w') as log:
                    result=subprocess.run(command,cwd=repo,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=900)
                manifest['trials'].append(dict(name=name,repeat=repeat,symbol=symbol,path=path,
                                               cache=state,mode=mode,command=command,
                                               exit_code=result.returncode,worker_wall_seconds=time.monotonic()-before))
                (output/'campaign.json').write_text(json.dumps(manifest,indent=2)+'\n')
                print((output/f'{name}.log').read_text(),flush=True)
                if result.returncode:raise SystemExit(result.returncode)
summary=[]
for symbol in ('BTCUSDT','ETHUSDT'):
    expected=json.loads((repo/f'documentation/performance/binance_trade_speed_2026-09-21/{symbol}-direct-1.json').read_text())
    for path in ('direct','in_place'):
        for state in ('cold','warm'):
            rows={mode:[json.loads((output/f'{symbol}-{path}-{state}-{i}-{mode}.json').read_text()) for i in range(1,5)] for mode in ('serial','parallel')}
            for mode,results in rows.items():
                for r in results:
                    assert r['status']=='ok' and r['storage']['cache_and_io_gate']
                    assert r['factors']==expected['factors'] and r['controls']==expected['controls']
                    assert r['source_sha256']==expected['source_sha256'] and r['native_sha256']==expected['native_sha256']
                    assert r['arrow_cpu_threads']==(1 if mode=='serial' else 4)
                    assert r['preparation']=='optimized' and r['pre_buffer'] is False
            effects=[(1-b['wall_seconds']/a['wall_seconds'])*100 for a,b in zip(rows['serial'],rows['parallel'])]
            item=dict(symbol=symbol,path=path,cache=state,paired_wall_reduction_percent=effects,
                      median_paired_wall_reduction_percent=statistics.median(effects),
                      modes={mode:dict(wall_median=statistics.median(r['wall_seconds'] for r in rs),
                                       wall_min=min(r['wall_seconds'] for r in rs),wall_max=max(r['wall_seconds'] for r in rs),
                                       rss_max_mib=max(r['peak_rss_bytes']/2**20 for r in rs),
                                       device_bytes_read=[r['storage']['counter_delta']['Bytes (Read)'] for r in rs],
                                       read_operations=[r['storage']['counter_delta']['Operations (Read)'] for r in rs],
                                       median_device_mb_per_replay_second=statistics.median(r['storage']['device_read_mb_per_replay_second'] for r in rs),
                                       stages_median={k:statistics.median(r['stages'][k] for r in rs) for k in rs[0]['stages']}) for mode,rs in rows.items()})
            item['parallel_screen_pass']=item['median_paired_wall_reduction_percent']>=5 and item['modes']['parallel']['rss_max_mib']<=384
            summary.append(item)
manifest['finished']=time.time()
manifest['storage_and_factor_validation']='all trials passed'
(output/'campaign.json').write_text(json.dumps(manifest,indent=2)+'\n')
(output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2),flush=True)
