"""Independent cold worker per symbol/decoder; hashed records are diagnostic only."""
import json
import os
import subprocess
from pathlib import Path

repo=Path('/Users/jkm0607/Projects/gambit')
output=Path(__file__).parent
root=Path('/Volumes/HBK_ARCHIVE/singapore_swindler/binance_spot_ticks/top50_2025-09_2026-08')
historical=json.loads((repo/'documentation/performance/binance_decode_optimization_2026-09-22/stream-parity.json').read_text())
results=[]
for symbol in ('BTCUSDT','ETHUSDT'):
    expected=next(r for r in historical if r['symbol']==symbol)
    for threads in (1,4):
        name=f'parity-{symbol}-{threads}'
        command=[str(repo/'.venv/bin/python'),str(repo/'benchmarks/binance_trade_replay.py'),
                 '--root',str(root),'--receipt',str(root/f'receipts/{symbol}-2025-09.json'),
                 '--decode-threads',str(threads),'--cache-mode','cold','--disk-entry-id','4294969792',
                 '--hash-records','--output',str(output/f'{name}.json')]
        with (output/f'{name}.log').open('w') as log:
            subprocess.run(command,cwd=repo,env=dict(os.environ,PYTHONPATH=str(repo/'src')),
                           stdout=log,stderr=subprocess.STDOUT,timeout=900,check=True)
        result=json.loads((output/f'{name}.json').read_text())
        assert result['normalized_sha256']==expected['normalized_sha256']
        assert result['factors']==expected['factors'] and result['storage']['cache_and_io_gate']
        results.append(dict(symbol=symbol,threads=threads,rows=result['controls']['rows'],
                            normalized_sha256=result['normalized_sha256'],physical_bytes=result['storage']['counter_delta']['Bytes (Read)']))
        print(json.dumps(results[-1]),flush=True)
(output/'cold-parity.json').write_text(json.dumps(results,indent=2)+'\n')
