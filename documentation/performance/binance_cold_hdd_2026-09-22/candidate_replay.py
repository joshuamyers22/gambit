"""Stream verified Binance individual-trade Parquet through native tick factors.

Optional benchmark dependency: pyarrow. No quotes, receive latency, fills or
strategy P&L are inferred from trades. Run in a subprocess with an outer timeout
because filesystem reads themselves cannot be cancelled by the worker deadline.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import queue
import resource
import sys
import threading
import time
from pathlib import Path

import numpy as np

from gambit import _factor_cache
from gambit.factor_cache import TICK_DTYPE, TickFactorProcessor, TickRing

COLUMNS = ["trade_id", "timestamp", "price", "quantity", "is_buyer_maker", "is_best_match"]
UNAVAILABLE = ["mean_spread", "mean_mid", "maximum_latency_ns"]
PREPARATIONS = ("baseline", "dictionary", "reuse", "optimized")


class RecordWorkspace:
    """Producer-owned scratch; returned records are valid until the next call."""

    def __init__(self, capacity):
        if type(capacity) is not int or not 0 < capacity <= 1048576:
            raise ValueError("invalid workspace capacity")
        self.records = np.empty(capacity, dtype=TICK_DTYPE)
        self.ordinals = np.arange(capacity, dtype=np.uint64)
        self.flags = np.empty(capacity, dtype=np.uint32)


def cast_prices(values, dictionary_prices):
    """Reuse Arrow's exact cast for repeated prices; never approximate decimals."""
    import pyarrow as pa
    import pyarrow.compute as pc

    if dictionary_prices and values.type == pa.decimal128(38, 18) and len(values) >= 4096:
        # A cheap guard avoids hashing every price in obviously high-cardinality
        # batches. It is a heuristic, not a throughput guarantee for other feeds.
        sample = values.slice(0, 1024).dictionary_encode()
        if len(sample.dictionary) <= 512:
            encoded = values.dictionary_encode()
            return pc.take(encoded.dictionary.cast(pa.float64()), encoded.indices)
    return values.cast(pa.float64())


def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def normalize(batch, offset, previous_id=None, previous_time=None, *,
              workspace=None, dictionary_prices=False):
    """Validate source order and convert one bounded batch to the public tick ABI.

    Decimal price/quantity become float64, as required by the existing factor ABI.
    Sequence is replay ordinal; source IDs are separately audited, including gaps.
    Zero bid/ask and receive=event are explicitly unsupported-field placeholders.
    """
    import pyarrow as pa

    if not len(batch) or any(batch.column(name).null_count for name in COLUMNS):
        raise ValueError("empty batch or null trade field")
    if batch.schema.field("timestamp").type != pa.timestamp("us", tz="UTC"):
        raise ValueError("expected UTC microsecond timestamp")
    ids = batch.column("trade_id").to_numpy()
    stamps = batch.column("timestamp").cast(pa.int64()).to_numpy()
    if (ids[0] < 0 or np.any(ids[1:] <= ids[:-1]) or
            previous_id is not None and ids[0] <= previous_id):
        raise ValueError("trade IDs must increase")
    if (stamps[0] < 0 or stamps[-1] > np.iinfo(np.int64).max // 1000 or
            np.any(stamps[1:] < stamps[:-1]) or
            previous_time is not None and stamps[0] < previous_time):
        raise ValueError("invalid or decreasing timestamps")
    if workspace is None:
        records = np.zeros(len(batch), dtype=TICK_DTYPE)
        records["sequence"] = np.arange(offset, offset + len(batch), dtype=np.uint64)
        records["event_time_ns"] = stamps * 1000
    else:
        if len(batch) > len(workspace.records):
            raise ValueError("batch exceeds workspace capacity")
        records = workspace.records[:len(batch)]
        np.add(workspace.ordinals[:len(batch)], np.uint64(offset), out=records["sequence"])
        np.multiply(stamps, 1000, out=records["event_time_ns"])
        records["bid"] = records["ask"] = 0.
    records["receive_time_ns"] = records["event_time_ns"]
    for name in ("price", "quantity"):
        column = batch.column(name)
        values = (cast_prices(column, dictionary_prices) if name == "price"
                  else column.cast(pa.float64())).to_numpy()
        if not np.all(np.isfinite(values) & (values > 0)):
            raise ValueError(f"invalid {name}")
        records[name] = values
    records["instrument_id"] = 1  # one symbol per replay
    records["flags"] = batch.column("is_buyer_maker").to_numpy(zero_copy_only=False)
    best = batch.column("is_best_match").to_numpy(zero_copy_only=False)
    if workspace is None:
        records["flags"] |= best.astype(np.uint32) << 1
    else:
        flags = workspace.flags[:len(batch)]
        np.left_shift(best, 1, out=flags, casting="unsafe")
        np.bitwise_or(records["flags"], flags, out=records["flags"])
    gaps = int(ids[-1]) - int(ids[0]) + 1 - len(ids)
    if previous_id is not None:
        gaps += int(ids[0]) - previous_id - 1
    return records, dict(first_trade_id=int(ids[0]), last_trade_id=int(ids[-1]),
                         first_timestamp_us=int(stamps[0]), last_timestamp_us=int(stamps[-1]),
                         missing_trade_ids_within_archive=gaps)


def run(root, receipt_path, *, path="direct", decode_batch=65536, batch=4096,
        capacity=65536, timeout=600, pre_buffer=False, preparation="optimized",
        decode_parallel=True, cache_mode="prewarm", disk_entry_id=None, hash_records=False):
    import pyarrow as pa
    import pyarrow.parquet as pq

    if (path not in ("direct", "in_place") or not 0 < batch <= capacity <= 1048576 or
            capacity < 2 or capacity & (capacity - 1) or not 0 < decode_batch <= 1048576 or
            not 0 < timeout <= 3600 or type(pre_buffer) is not bool or
            preparation not in PREPARATIONS or type(decode_parallel) is not bool or
            cache_mode not in ("prewarm", "warm", "cold") or type(hash_records) is not bool or
            cache_mode != "prewarm" and (type(disk_entry_id) is not int or disk_entry_id <= 0)):
        raise ValueError("invalid replay bounds")
    receipt_bytes = Path(receipt_path).read_bytes()
    receipt = json.loads(receipt_bytes)
    if receipt["status"] != "complete":
        raise ValueError("source receipt is not complete")
    source = Path(root) / receipt["parquet_path"]
    stat = source.stat()
    verification_started = time.perf_counter()
    digest = sha256(source)  # outside timing; cold mode invalidates these pages below
    verification_seconds = time.perf_counter() - verification_started
    if digest != receipt["parquet_sha256"] or stat.st_size != receipt["parquet_bytes"]:
        raise ValueError("source does not match receipt")
    storage_probe = None
    if cache_mode != "prewarm":
        try:
            from .cold_file_cache import StorageProbe
        except ImportError:
            from cold_file_cache import StorageProbe
        storage_probe = StorageProbe(source, cache_mode, disk_entry_id)
    record_digest = hashlib.sha256() if hash_records else None
    processor = TickFactorProcessor()
    ring = TickRing(capacity)
    stop = threading.Event()
    finished = threading.Event()
    errors = queue.Queue(maxsize=1)
    stages = dict(read_decode_seconds=0., normalize_validate_seconds=0.,
                  submit_or_native_seconds=0., drain_seconds=0.)
    count = gaps = waits = 0
    previous_id = previous_time = None
    first = None
    cpu = time.process_time()
    started = time.perf_counter()
    deadline = started + timeout

    def check():
        if stop.is_set() or time.perf_counter() > deadline:
            raise TimeoutError("streaming replay stopped or timed out")

    def consume():
        try:
            while True:
                check()
                received = ring.wait_process_batch(processor, batch, spin_count=256, timeout_seconds=.01)
                if not received and finished.is_set() and not ring.depth:
                    break
        except BaseException as exc:
            errors.put_nowait(exc)
            stop.set()
            ring.close()

    thread = threading.Thread(target=consume, daemon=True) if path == "in_place" else None
    if thread:
        thread.start()
    try:
        before = time.perf_counter()
        workspace = RecordWorkspace(decode_batch) if preparation in ("reuse", "optimized") else None
        stages["normalize_validate_seconds"] += time.perf_counter() - before
        before = time.perf_counter()
        # Arrow 25 defaults to read-ahead that retains compressed column chunks
        # across this iterator. Explicitly disable it for bounded local replay;
        # retain the old mode only for reproducible benchmark comparisons.
        parquet = pq.ParquetFile(source, page_checksum_verification=True, pre_buffer=pre_buffer)
        metadata = parquet.schema_arrow.metadata or {}
        if (metadata.get(b"symbol", b"").decode() != receipt["symbol"] or
                metadata.get(b"archive_sha256", b"").decode() != receipt["archive_sha256"] or
                parquet.metadata.num_rows != receipt["rows"]):
            raise ValueError("Parquet metadata differs from source receipt")
        projected_bytes = 0
        if storage_probe:
            for group in range(parquet.num_row_groups):
                row_group = parquet.metadata.row_group(group)
                projected_bytes += sum(row_group.column(index).total_compressed_size
                                       for index in range(row_group.num_columns)
                                       if row_group.column(index).path_in_schema in COLUMNS)
        # The CLI configures the Arrow pool once in its isolated worker. Library
        # callers retain control of their process-wide Arrow pool configuration.
        batches = iter(parquet.iter_batches(batch_size=decode_batch, columns=COLUMNS,
                                           use_threads=decode_parallel))
        stages["read_decode_seconds"] += time.perf_counter() - before
        while True:
            check()
            before = time.perf_counter()
            raw = next(batches, None)
            stages["read_decode_seconds"] += time.perf_counter() - before
            if raw is None:
                break
            before = time.perf_counter()
            records, control = normalize(raw, count, previous_id, previous_time, workspace=workspace,
                                         dictionary_prices=preparation in ("dictionary", "optimized"))
            if record_digest:
                record_digest.update(memoryview(records).cast("B"))
            if first is None:
                first = control
            previous_id, previous_time = control["last_trade_id"], control["last_timestamp_us"]
            gaps += control["missing_trade_ids_within_archive"]
            stages["normalize_validate_seconds"] += time.perf_counter() - before
            before = time.perf_counter()
            for offset in range(0, len(records), batch):
                check()
                part = records[offset:offset + batch]
                if path == "direct":
                    processor.process_batch(part)
                else:
                    while capacity - ring.depth < len(part):
                        check()
                        waits += 1
                        time.sleep(0)
                    if ring.push_batch(part) != len(part):
                        raise AssertionError("partial ring acceptance")
            count += len(records)
            stages["submit_or_native_seconds"] += time.perf_counter() - before
        before = time.perf_counter()
        finished.set()
        ring.close()
        if thread:
            thread.join(max(0., deadline - time.perf_counter()))
            if thread.is_alive():
                raise TimeoutError("consumer did not drain")
        if not errors.empty():
            raise errors.get_nowait()
        stages["drain_seconds"] = time.perf_counter() - before
        elapsed = time.perf_counter() - started
        cpu_seconds = time.process_time() - cpu
    finally:
        stop.set()
        ring.close()
        if thread:
            thread.join(.25)
    storage = storage_probe.finish(projected_bytes, elapsed) if storage_probe else None
    snapshot = processor.snapshot
    controls = dict(rows=count, first_trade_id=first["first_trade_id"] if first else None,
                    first_timestamp_us=first["first_timestamp_us"] if first else None,
                    last_trade_id=previous_id, last_timestamp_us=previous_time,
                    missing_trade_ids_within_archive=gaps)
    if any(value != receipt[key] for key, value in controls.items()):
        raise AssertionError("decoded archive controls differ from receipt")
    if snapshot["processed"] != count or snapshot["sequence_errors"]:
        raise AssertionError("factor accounting mismatch")
    metrics = ring.metrics if thread else None
    if metrics and (metrics["pushed"] != count or metrics["popped"] != count or
                    metrics["dropped"] or metrics["depth"]):
        raise AssertionError("ring accounting mismatch")
    after = source.stat()
    if (stat.st_size, stat.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise AssertionError("source changed during replay")
    return dict(status="ok" if storage is None or storage["cache_and_io_gate"] else "storage_validation_failed",
                source=str(source), symbol=receipt["symbol"], month=receipt["month"],
                source_sha256=digest, receipt_sha256=hashlib.sha256(receipt_bytes).hexdigest(),
                source_bytes=stat.st_size, controls=controls, path=path, decode_batch=decode_batch,
                batch=batch, capacity=capacity, pre_buffer=pre_buffer, preparation=preparation,
                decode_parallel=decode_parallel, arrow_cpu_threads=pa.cpu_count(),
                storage=storage, source_verification_seconds=verification_seconds,
                normalized_sha256=record_digest.hexdigest() if record_digest else None,
                wall_seconds=elapsed, cpu_seconds=cpu_seconds,
                records_per_second=count / elapsed, stages=stages, admission_waits=waits,
                peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss *
                (1 if sys.platform == "darwin" else 1024), ring_metrics=metrics,
                factors={k: v for k, v in snapshot.items() if k not in UNAVAILABLE},
                unavailable_factors=UNAVAILABLE, shutdown="joined" if thread else "no_worker",
                cache_state="SHA256 pre-read; OS cache uncontrolled; not cold-storage evidence"
                if storage is None else f"verified {cache_mode} file pages; inspect storage.cache_and_io_gate",
                native_sha256=sha256(_factor_cache.__file__), python=sys.version,
                numpy=np.__version__, pyarrow=pa.__version__, platform=platform.platform())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--path", choices=("direct", "in_place"), default="direct")
    parser.add_argument("--pre-buffer", action="store_true",
                        help="comparison only: restore Arrow compressed-column read-ahead")
    parser.add_argument("--preparation", choices=PREPARATIONS, default="optimized",
                        help="baseline, individual optimizations, or both (default)")
    parser.add_argument("--decode-threads", type=int, choices=(1, 2, 4, 6), default=4,
                        help="Arrow worker CPU pool limit; 1 restores serial column decode")
    parser.add_argument("--cache-mode", choices=("prewarm", "warm", "cold"), default="prewarm")
    parser.add_argument("--disk-entry-id", type=int, help="verified physical HDD IORegistry entry ID")
    parser.add_argument("--hash-records", action="store_true", help="diagnostic full-byte parity; adds timed work")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    import pyarrow as pa

    # This entry point owns a fresh benchmark process. Do not resize a caller's
    # global Arrow pool inside run(). Serial mode also disables column threading.
    pa.set_cpu_count(args.decode_threads)
    result = run(args.root, args.receipt, path=args.path, pre_buffer=args.pre_buffer,
                 preparation=args.preparation, decode_parallel=args.decode_threads > 1,
                 cache_mode=args.cache_mode, disk_entry_id=args.disk_entry_id, hash_records=args.hash_records)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(dict(status=result["status"], symbol=result["symbol"], path=result["path"],
                          seconds=result["wall_seconds"], ticks_per_second=result["records_per_second"])))
    if result["storage"] is not None and not result["storage"]["cache_and_io_gate"]:
        raise SystemExit("trial retained but cold/warm physical-I/O validation failed")


if __name__ == "__main__":
    main()
