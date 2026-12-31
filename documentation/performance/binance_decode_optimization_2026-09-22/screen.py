"""Isolated full-ETH candidate screen; monkeypatch only the frozen reader boundary."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

import baseline_replay as replay

output=Path(__file__).parent
root=Path('/Volumes/HBK_ARCHIVE/singapore_swindler/binance_spot_ticks/top50_2025-09_2026-08')
if len(sys.argv)==1:
    for threads in (1,2,4,6):
        with (output/f'screen-{threads}.log').open('w') as log:
            subprocess.run([sys.executable,__file__,str(threads)],env=os.environ,stdout=log,stderr=subprocess.STDOUT,timeout=900,check=True)
        print((output/f'screen-{threads}.log').read_text(),flush=True)
else:
    threads=int(sys.argv[1])
    pa.set_cpu_count(threads)
    original=pq.ParquetFile.iter_batches
    def batches(self,*args,**kwargs):
        kwargs['use_threads']=threads>1
        return original(self,*args,**kwargs)
    pq.ParquetFile.iter_batches=batches
    result=replay.run(root,root/'receipts/ETHUSDT-2025-09.json')
    result['decode_threads']=threads
    (output/f'screen-{threads}.json').write_text(json.dumps(result,indent=2)+'\n')
    print(threads,result['wall_seconds'],result['stages'],result['cpu_seconds'],result['peak_rss_bytes']/2**20)
