"""Untimed full-stream byte parity across read-ahead modes and chunk boundaries."""
import hashlib
import json
import sys
from pathlib import Path

import pyarrow.parquet as pq

repo=Path('/Users/jkm0607/Projects/gambit')
sys.path.insert(0,str(repo/'benchmarks'))
import binance_trade_replay as replay

root=Path('/Volumes/HBK_ARCHIVE/singapore_swindler/binance_spot_ticks/top50_2025-09_2026-08')
output=Path(__file__).parent
results=[]
for symbol in ('BTCUSDT','ETHUSDT'):
    receipt=json.loads((root/f'receipts/{symbol}-2025-09.json').read_text())
    source=root/receipt['parquet_path']
    assert replay.sha256(source)==receipt['parquet_sha256']
    for pre_buffer,chunk in ((True,65536),(False,65521)):
        digest=hashlib.sha256()
        processor=replay.TickFactorProcessor()
        count=gaps=0
        last_id=last_time=None
        with pq.ParquetFile(source,pre_buffer=pre_buffer,page_checksum_verification=True) as parquet:
            for raw in parquet.iter_batches(batch_size=chunk,columns=replay.COLUMNS,use_threads=False):
                records,control=replay.normalize(raw,count,last_id,last_time)
                digest.update(memoryview(records).cast('B'))
                processor.process_batch(records)
                if count==0:
                    assert control['first_trade_id']==receipt['first_trade_id']
                    assert control['first_timestamp_us']==receipt['first_timestamp_us']
                last_id,last_time=control['last_trade_id'],control['last_timestamp_us']
                gaps+=control['missing_trade_ids_within_archive']
                count+=len(records)
        assert (count,last_id,last_time,gaps)==(receipt['rows'],receipt['last_trade_id'],receipt['last_timestamp_us'],receipt['missing_trade_ids_within_archive'])
        factors={k:v for k,v in processor.snapshot.items() if k not in replay.UNAVAILABLE}
        historical=json.loads((repo/f'documentation/performance/binance_trade_speed_2026-09-21/{symbol}-direct-1.json').read_text())
        assert factors==historical['factors']
        results.append(dict(symbol=symbol,pre_buffer=pre_buffer,decode_batch=chunk,rows=count,
                            normalized_sha256=digest.hexdigest(),factors=factors))
        print(json.dumps(results[-1]),flush=True)
    assert results[-1]['normalized_sha256']==results[-2]['normalized_sha256']
(output/'stream-parity.json').write_text(json.dumps(results,indent=2)+'\n')
