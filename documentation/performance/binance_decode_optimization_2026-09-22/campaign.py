"""Six balanced full-file pairs per symbol/path; fresh subprocess for every trial."""
import hashlib
import json
import os
import random
import statistics
import subprocess
import time
from pathlib import Path

repo = Path('/Users/jkm0607/Projects/gambit')
output = Path(__file__).parent
root = Path('/Volumes/HBK_ARCHIVE/singapore_swindler/binance_spot_ticks/top50_2025-09_2026-08')
runner = repo / 'benchmarks/binance_trade_replay.py'
env = dict(os.environ, PYTHONPATH=str(repo/'src'))
rng = random.Random(20260922)
manifest = dict(started=time.time(), runner_sha256=hashlib.sha256(runner.read_bytes()).hexdigest(),
                baseline_runner_sha256=hashlib.sha256((output/'baseline_replay.py').read_bytes()).hexdigest(),
                trials=[], pairs=6, cache='SHA256 pre-read for each trial; uncontrolled OS cache',
                acceptance=dict(minimum_median_paired_wall_reduction_percent=15,
                                minimum_median_read_decode_reduction_percent=30,
                                maximum_peak_rss_mib=384,
                                maximum_median_paired_cpu_increase_percent=20,
                                exact_factor_and_source_controls=True),
                scope='Parallel Parquet column-decode engineering screen only; no FIFO qualification or tail inference')
(output/'campaign.json').write_text(json.dumps(manifest,indent=2)+'\n')
for pair in range(1,7):
    cases=[(s,p) for s in ('BTCUSDT','ETHUSDT') for p in ('direct','in_place')]
    rng.shuffle(cases)
    for symbol,path in cases:
        modes = ('baseline','optimized') if pair % 2 else ('optimized','baseline')
        for mode in modes:
            name=f'{symbol}-{path}-{pair}-{mode}'
            command=[str(repo/'.venv/bin/python'),str(runner),'--root',str(root),
                     '--receipt',str(root/f'receipts/{symbol}-2025-09.json'),
                     '--path',path,'--output',str(output/f'{name}.json')]
            command.extend(['--decode-threads','1' if mode=='baseline' else '4'])
            print('START',name,flush=True)
            before=time.monotonic()
            with (output/f'{name}.log').open('w') as log:
                result=subprocess.run(command,cwd=repo,env=env,stdout=log,stderr=subprocess.STDOUT,timeout=900)
            manifest['trials'].append(dict(name=name,pair=pair,symbol=symbol,path=path,mode=mode,
                                            command=command,exit_code=result.returncode,
                                            worker_wall_seconds=time.monotonic()-before))
            (output/'campaign.json').write_text(json.dumps(manifest,indent=2)+'\n')
            print((output/f'{name}.log').read_text(),flush=True)
            if result.returncode:raise SystemExit(result.returncode)
summary=[]
for symbol in ('BTCUSDT','ETHUSDT'):
    expected=json.loads((repo/f'documentation/performance/binance_trade_speed_2026-09-21/{symbol}-direct-1.json').read_text())
    for path in ('direct','in_place'):
        rows={mode:[json.loads((output/f'{symbol}-{path}-{i}-{mode}.json').read_text()) for i in range(1,7)]
              for mode in ('baseline','optimized')}
        for results in rows.values():
            for r in results:
                assert r['factors']==expected['factors'] and r['controls']==expected['controls']
                assert r['native_sha256']==expected['native_sha256'] and r['source_sha256']==expected['source_sha256']
        base,bounded=rows['baseline'],rows['optimized']
        wall_effect=[(b['wall_seconds']/a['wall_seconds']-1)*100 for a,b in zip(base,bounded)]
        rss_effect=[(1-b['peak_rss_bytes']/a['peak_rss_bytes'])*100 for a,b in zip(base,bounded)]
        result=dict(symbol=symbol,path=path,median_paired_wall_effect_percent=statistics.median(wall_effect),
                    median_paired_rss_reduction_percent=statistics.median(rss_effect),
                    wall_effect_percent=wall_effect,rss_reduction_percent=rss_effect,
                    median_paired_read_decode_reduction_percent=statistics.median((1-b['stages']['read_decode_seconds']/a['stages']['read_decode_seconds'])*100 for a,b in zip(base,bounded)),
                    median_paired_cpu_increase_percent=statistics.median((b['cpu_seconds']/a['cpu_seconds']-1)*100 for a,b in zip(base,bounded)),
                    modes={mode:dict(cpu_median=statistics.median(r['cpu_seconds'] for r in rs),wall_median=statistics.median(r['wall_seconds'] for r in rs),
                                     wall_min=min(r['wall_seconds'] for r in rs),wall_max=max(r['wall_seconds'] for r in rs),
                                     rss_median_mib=statistics.median(r['peak_rss_bytes']/2**20 for r in rs),
                                     rss_max_mib=max(r['peak_rss_bytes']/2**20 for r in rs),
                                     stages_median={k:statistics.median(r['stages'][k] for r in rs) for k in rs[0]['stages']})
                           for mode,rs in rows.items()})
        result['screen_pass']=(result['median_paired_wall_effect_percent']<=-15 and result['modes']['optimized']['rss_max_mib']<=384 and result['median_paired_read_decode_reduction_percent']>=30 and result['median_paired_cpu_increase_percent']<=20)
        summary.append(result)
manifest['finished']=time.time()
manifest['exact_factors_and_controls']='pass across every trial and original historical baseline'
(output/'campaign.json').write_text(json.dumps(manifest,indent=2)+'\n')
(output/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2),flush=True)
