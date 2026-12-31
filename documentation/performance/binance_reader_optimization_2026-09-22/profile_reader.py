"""Reproduce the separate diagnostic profile, outside the timed campaign.

Run with baseline or bounded argument; frozen baseline_replay.py is retained
beside this script. PYTHONPATH must include Gambit's src directory.
"""
import cProfile
import json
import pstats
import sys
import time
from pathlib import Path

import psutil
import pyarrow as pa
import pyarrow.parquet as pq

import baseline_replay as replay

mode=sys.argv[1]
assert mode in ('baseline','bounded')
output=Path(__file__).parent
root=Path('/Volumes/HBK_ARCHIVE/singapore_swindler/binance_spot_ticks/top50_2025-09_2026-08')
constructor=pq.ParquetFile
if mode=='bounded':
    def parquet(*args,**kwargs):
        return constructor(*args,pre_buffer=False,**kwargs)
    pq.ParquetFile=parquet
process=psutil.Process()
rows=[]
original=replay.normalize

def sample(label,offset):
    rows.append(dict(label=label,offset=offset,rss=process.memory_info().rss,
                     arrow_live=pa.total_allocated_bytes(),arrow_peak=pa.default_memory_pool().max_memory(),
                     time=time.perf_counter()))

def normalize(*args):
    if args[1] % (65536*128)==0:
        sample('batch',args[1])
    return original(*args)

replay.normalize=normalize
sample('before',0)
profile=cProfile.Profile()
profile.enable()
result=replay.run(root,root/'receipts/ETHUSDT-2025-09.json')
profile.disable()
sample('after',result['controls']['rows'])
prefix=f'reproduced-{mode}-profile'
profile.dump_stats(str(output/f'{prefix}.pstats'))
with (output/f'{prefix}.txt').open('w') as stream:
    pstats.Stats(profile,stream=stream).sort_stats('tottime').print_stats(35)
(output/f'{prefix}.json').write_text(json.dumps(dict(result=result,memory=rows),indent=2)+'\n')
