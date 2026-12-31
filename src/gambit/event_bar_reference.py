"""Independent bounded offline threshold partitioning for QP-04.

This groups source records per symbol and then reduces complete partitions. It
does not call the online accumulator, builder, or chunk-processing implementation.
"""

from __future__ import annotations

import polars as pl

from gambit.event_bars import (
    MAX_FRAME_BYTES,
    MAX_FRAME_ROWS,
    MAX_NOTIONAL,
    TRADE_SCHEMA,
    UINT64_MAX,
    EventBar,
    EventBarConfig,
    EventBarTrade,
    _digest,
    _name,
    _time,
)


def build_event_bars(frame: pl.DataFrame, config: EventBarConfig, *, source_id: str, source_sha256: str,
                     finish_as_of_ns: int) -> tuple[EventBar, ...]:
    """Independent batch reference, bounded to 200,000 trades/65,536 output bars.

    Strict input order is preserved rather than sorted/repaired. Output capacity
    controls belong to the online builder; logical bar policies match its config.
    """
    if not isinstance(config, EventBarConfig):
        raise TypeError("config must be EventBarConfig")
    _name(source_id, 512, "source_id")
    _digest(source_sha256)
    _time(finish_as_of_ns, "finish_as_of_ns")
    if (not isinstance(frame, pl.DataFrame) or frame.schema != TRADE_SCHEMA or frame.columns != list(TRADE_SCHEMA)
            or frame.height > 200000 or frame.estimated_size() > MAX_FRAME_BYTES):
        raise ValueError("batch event-bar input schema/row/byte budget exceeded")
    grouped: dict[str, list[EventBarTrade]] = {}
    last: EventBarTrade | None = None
    for values in frame.iter_rows(buffer_size=256):
        record = EventBarTrade(*values)
        if last is not None and (record.sequence <= last.sequence or record.event_time_ns < last.event_time_ns
                                 or record.available_at_ns < last.available_at_ns):
            raise ValueError("batch source has duplicate, backward or late input")
        if record.symbol not in grouped:
            if len(grouped) >= config.max_symbols:
                raise ValueError("batch source exceeds seen-symbol registry budget")
            grouped[record.symbol] = []
        if config.mode == "tick_count" or record.quantity_lots:
            grouped[record.symbol].append(record)
        last = record
    if last is not None and finish_as_of_ns < last.available_at_ns:
        raise ValueError("finish cannot precede last publication")
    partitions: list[tuple[str, list[EventBarTrade], bool]] = []
    for symbol, records in grouped.items():
        start = 0
        total = 0
        quantity = notional = 0
        for index, record in enumerate(records):
            quantity += record.quantity_lots
            notional += record.price_ticks*record.quantity_lots
            if quantity > UINT64_MAX or notional > MAX_NOTIONAL or index-start+1 > UINT64_MAX:
                raise OverflowError("batch event-bar aggregate exceeds fixed-point budget, including dropped tails")
            total += 1 if config.mode == "tick_count" else record.quantity_lots
            if total >= config.threshold:
                if len(partitions) >= MAX_FRAME_ROWS:
                    raise ValueError("batch event-bar output row budget exceeded")
                partitions.append((symbol, records[start:index+1], True))
                start, total = index+1, 0
                quantity = notional = 0
        if start < len(records) and config.tail_policy == "emit":
            if len(partitions) >= MAX_FRAME_ROWS:
                raise ValueError("batch event-bar output row budget exceeded")
            partitions.append((symbol, records[start:], False))
        if len(partitions) > MAX_FRAME_ROWS:
            raise ValueError("batch event-bar output row budget exceeded")
    # Completed partitions close in global input order; terminal tails follow in
    # last-contributing-sequence order, even when finish equals last publication.
    partitions.sort(key=lambda p: (not p[2], p[1][-1].sequence, p[0]))
    numbers: dict[str, int] = {}
    bars = []
    for emission, (symbol, records, complete) in enumerate(partitions):
        quantity = sum(t.quantity_lots for t in records)
        notional = sum(t.price_ticks*t.quantity_lots for t in records)
        if quantity > UINT64_MAX or notional > MAX_NOTIONAL or len(records) > UINT64_MAX:
            raise OverflowError("batch event-bar aggregate exceeds fixed-point budget")
        numbers[symbol] = numbers.get(symbol, 0)+1
        bars.append(EventBar(symbol, numbers[symbol], emission, records[0].sequence, records[-1].sequence,
                             records[0].event_time_ns, records[-1].event_time_ns,
                             records[-1].available_at_ns if complete else finish_as_of_ns,
                             records[0].price_ticks, max(t.price_ticks for t in records), min(t.price_ticks for t in records),
                             records[-1].price_ticks, quantity, notional, len(records), complete, config.price_scale,
                             config.quantity_scale, source_id, source_sha256, config.configuration_sha256))
    return tuple(bars)
