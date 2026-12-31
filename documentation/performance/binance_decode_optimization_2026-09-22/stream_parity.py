"""Untimed whole-ABI byte comparison against the frozen pre-optimization reader."""
import hashlib
import json
import sys
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import baseline_replay as baseline

repo=Path('/Users/jkm0607/Projects/gambit')
sys.path.insert(0,str(repo/'benchmarks'))
import binance_trade_replay as replay

root=Path('/Volumes/HBK_ARCHIVE/singapore_swindler/binance_spot_ticks/top50_2025-09_2026-08')
output=Path(__file__).parent
pa.set_cpu_count(4)
results=[]
historical=json.loads((repo/'documentation/performance/binance_reader_optimization_2026-09-22/stream-parity.json').read_text())
for symbol in ('BTCUSDT','ETHUSDT'):
    receipt=json.loads((root/f'receipts/{symbol}-2025-09.json').read_text())
    source=root/receipt['parquet_path']
    assert replay.sha256(source)==receipt['parquet_sha256']
    for mode,chunk in (('baseline',65536),('optimized',65521)):
        digest=hashlib.sha256()
        processor=replay.TickFactorProcessor()
        workspace=replay.RecordWorkspace(chunk) if mode=='optimized' else baseline.RecordWorkspace(chunk)
        count=gaps=0
        last_id=last_time=None
        with pq.ParquetFile(source,pre_buffer=False,page_checksum_verification=True) as parquet:
            for raw in parquet.iter_batches(batch_size=chunk,columns=replay.COLUMNS,use_threads=mode=='optimized'):
                if mode=='baseline':records,control=baseline.normalize(raw,count,last_id,last_time,workspace=workspace,dictionary_prices=True)
                else:records,control=replay.normalize(raw,count,last_id,last_time,workspace=workspace,dictionary_prices=True)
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
        reference=next(r for r in historical if r['symbol']==symbol)
        assert factors==reference['factors'] and digest.hexdigest()==reference['normalized_sha256']
        results.append(dict(symbol=symbol,decode_parallel=mode=='optimized',arrow_cpu_threads=pa.cpu_count(),decode_batch=chunk,rows=count,
                            normalized_sha256=digest.hexdigest(),factors=factors))
        print(json.dumps(results[-1]),flush=True)
    assert results[-1]['normalized_sha256']==results[-2]['normalized_sha256']
(output/'stream-parity.json').write_text(json.dumps(results,indent=2)+'\n')
