"""Reproduce conversion micro-screen; keep separate from whole-file timings."""
import json
import statistics
import time
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

root=Path('/Volumes/HBK_ARCHIVE/singapore_swindler/binance_spot_ticks/top50_2025-09_2026-08')
results=[]
for symbol in ('BTCUSDT','ETHUSDT'):
    receipt=json.loads((root/f'receipts/{symbol}-2025-09.json').read_text())
    with pq.ParquetFile(root/receipt['parquet_path'],pre_buffer=False) as parquet:
        for group in (0,parquet.num_row_groups//2,parquet.num_row_groups-1):
            batch=next(parquet.iter_batches(batch_size=65536,row_groups=[group],use_threads=False))
            for field in ('price','quantity'):
                values=batch.column(field)
                expected=values.cast(pa.float64())
                def dictionary():
                    encoded=pc.dictionary_encode(values)
                    return pc.take(encoded.dictionary.cast(pa.float64()),encoded.indices)
                def runs():
                    encoded=pc.run_end_encode(values)
                    return pc.run_end_decode(pa.RunEndEncodedArray.from_arrays(encoded.run_ends,encoded.values.cast(pa.float64())))
                row=dict(symbol=symbol,row_group=group,field=field,rows=len(values),
                         unique=len(pc.dictionary_encode(values).dictionary),
                         runs=len(pc.run_end_encode(values).values),methods={})
                for name,fn in dict(plain=lambda:values.cast(pa.float64()),dictionary=dictionary,runs=runs).items():
                    assert fn().to_numpy().tobytes()==expected.to_numpy().tobytes()
                    times=[]
                    for repeat in range(9):
                        started=time.perf_counter()
                        for index in range(10):fn()
                        times.append((time.perf_counter()-started)/10)
                    row['methods'][name]=statistics.median(times)
                results.append(row)
(Path(__file__).parent/'reproduced-conversion-screen.json').write_text(json.dumps(results,indent=2)+'\n')
