"""QP-04: bounded, causal tick-count and whole-trade volume bars."""

from __future__ import annotations

import hashlib
import json
from collections import deque
from dataclasses import asdict, dataclass
from decimal import Decimal
from typing import Any, Iterable

import polars as pl

UINT64_MAX = 2**64-1
INT64_MAX = 2**63-1
MAX_NOTIONAL = 10**38-1
MAX_FRAME_ROWS = 65536
MAX_FRAME_BYTES = 64*1024**2
TRADE_SCHEMA = {"sequence": pl.UInt64, "event_time_ns": pl.Int64, "available_at_ns": pl.Int64,
                "symbol": pl.String, "price_ticks": pl.Int64, "quantity_lots": pl.UInt64}


def _integer(value: Any, low: int, high: int, name: str) -> None:
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{name} must be an integer in [{low},{high}]")


def _time(value: Any, name: str) -> None:
    _integer(value, -INT64_MAX, INT64_MAX, name)  # Int64 minimum is the NaT sentinel.


def _name(value: Any, maximum: int, name: str) -> None:
    if not isinstance(value, str) or not 0 < len(value) <= maximum:
        raise ValueError(f"{name} must be a bounded nonempty string")


def _digest(value: Any) -> None:
    if not isinstance(value, str) or len(value) != 64 or any(c not in "0123456789abcdef" for c in value):
        raise ValueError("source/configuration fingerprint must be a lowercase SHA-256 identity")


@dataclass(frozen=True)
class EventBarConfig:
    """Fixed-point units and declared v1 aggregation/resource policies.

    volume bars never split trades or carry overshoot. Zero quantities count in
    tick bars and are ignored by volume bars. No session or empty-interval bars.
    """

    mode: str
    threshold: int
    price_scale: int
    quantity_scale: int
    tail_policy: str = "drop"
    max_symbols: int = 64
    max_pending_bars: int = 1024
    max_chunk_rows: int = 65536

    def __post_init__(self) -> None:
        if self.mode not in ("tick_count", "volume") or self.tail_policy not in ("drop", "emit"):
            raise ValueError("unsupported event-bar mode or tail policy")
        _integer(self.threshold, 1, UINT64_MAX, "threshold")
        for name in ("price_scale", "quantity_scale"):
            _integer(getattr(self, name), 1, 10**18, name)
        _integer(self.max_symbols, 1, 4096, "max_symbols")
        _integer(self.max_pending_bars, 1, 65536, "max_pending_bars")
        _integer(self.max_chunk_rows, 1, 65536, "max_chunk_rows")
        if self.tail_policy == "emit" and self.max_pending_bars < self.max_symbols:
            raise ValueError("atomic tail emission requires max_pending_bars >= max_symbols")

    @property
    def identity(self) -> dict[str, Any]:
        return {"format": "gambit.event-bars", "version": 1, **asdict(self), "clock": "UTC-int64-nanoseconds",
                "overshoot": "whole-crossing-trade-no-carry", "trade_splitting": "never",
                "duplicates": "reject-nonincreasing-global-sequence", "late_events": "reject",
                "availability": "closing-declared-publication-or-explicit-terminal-time",
                "zero_quantity": "counts-for-tick-bars-ignored-for-volume", "empty_intervals": "no-bars"}

    @property
    def configuration_sha256(self) -> str:
        return hashlib.sha256(json.dumps(self.identity, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


@dataclass(frozen=True)
class EventBarTrade:
    sequence: int
    event_time_ns: int
    available_at_ns: int
    symbol: str
    price_ticks: int
    quantity_lots: int

    def __post_init__(self) -> None:
        _integer(self.sequence, 0, UINT64_MAX, "sequence")
        _time(self.event_time_ns, "event_time_ns")
        _time(self.available_at_ns, "available_at_ns")
        if self.available_at_ns < self.event_time_ns:
            raise ValueError("trade publication cannot precede event time")
        _name(self.symbol, 128, "symbol")
        _integer(self.price_ticks, 1, INT64_MAX, "price_ticks")
        _integer(self.quantity_lots, 0, UINT64_MAX, "quantity_lots")
        if self.price_ticks*self.quantity_lots > MAX_NOTIONAL:
            raise OverflowError("trade notional exceeds 38-digit fixed-point budget")


@dataclass(frozen=True)
class EventBar:
    symbol: str
    bar_number: int
    emission_index: int
    first_sequence: int
    last_sequence: int
    open_time_ns: int
    close_time_ns: int
    available_at_ns: int
    open_ticks: int
    high_ticks: int
    low_ticks: int
    close_ticks: int
    quantity_lots: int
    notional_ticks_lots: int
    tick_count: int
    complete: bool
    price_scale: int
    quantity_scale: int
    source_id: str
    source_sha256: str
    configuration_sha256: str

    def __post_init__(self) -> None:
        _name(self.symbol, 128, "symbol")
        _name(self.source_id, 512, "source_id")
        _digest(self.source_sha256)
        _digest(self.configuration_sha256)
        for name in ("emission_index", "first_sequence", "last_sequence", "quantity_lots"):
            _integer(getattr(self, name), 0, UINT64_MAX, name)
        for name in ("bar_number", "tick_count"):
            _integer(getattr(self, name), 1, UINT64_MAX, name)
        for name in ("open_time_ns", "close_time_ns", "available_at_ns"):
            _time(getattr(self, name), name)
        for name in ("open_ticks", "high_ticks", "low_ticks", "close_ticks"):
            _integer(getattr(self, name), 1, INT64_MAX, name)
        for name in ("price_scale", "quantity_scale"):
            _integer(getattr(self, name), 1, 10**18, name)
        _integer(self.notional_ticks_lots, 0, MAX_NOTIONAL, "notional_ticks_lots")
        if (type(self.complete) is not bool or self.first_sequence > self.last_sequence
                or self.tick_count > self.last_sequence-self.first_sequence+1
                or not self.open_time_ns <= self.close_time_ns <= self.available_at_ns
                or not self.low_ticks <= min(self.open_ticks, self.close_ticks) <= max(self.open_ticks, self.close_ticks) <= self.high_ticks
                or not self.low_ticks*self.quantity_lots <= self.notional_ticks_lots <= self.high_ticks*self.quantity_lots):
            raise ValueError("event-bar values/ordering are inconsistent")

    @property
    def vwap(self) -> float | None:
        """Physical price; exact numerator/quantity and scales are also retained."""
        return self.notional_ticks_lots/(self.quantity_lots*self.price_scale) if self.quantity_lots else None


class EventBarCapacityError(RuntimeError):
    """Backpressure or symbol capacity; the offending trade remains unconsumed."""


class EventBarBatchError(ValueError):
    """A successful chunk prefix was consumed; retry from accepted_rows."""

    def __init__(self, accepted_rows: int, message: str) -> None:
        self.accepted_rows = accepted_rows
        super().__init__(f"event-bar chunk stopped after {accepted_rows} accepted rows: {message}")


@dataclass(frozen=True)
class _Accumulator:
    first_sequence: int
    last_sequence: int
    open_time_ns: int
    close_time_ns: int
    open_ticks: int
    high_ticks: int
    low_ticks: int
    close_ticks: int
    quantity_lots: int
    notional_ticks_lots: int
    tick_count: int

    @classmethod
    def start(cls, trade: EventBarTrade) -> _Accumulator:
        return cls(trade.sequence, trade.sequence, trade.event_time_ns, trade.event_time_ns, trade.price_ticks,
                   trade.price_ticks, trade.price_ticks, trade.price_ticks, trade.quantity_lots,
                   trade.price_ticks*trade.quantity_lots, 1)

    def add(self, trade: EventBarTrade) -> _Accumulator:
        quantity, notional, count = (self.quantity_lots+trade.quantity_lots,
                                      self.notional_ticks_lots+trade.price_ticks*trade.quantity_lots, self.tick_count+1)
        if quantity > UINT64_MAX or notional > MAX_NOTIONAL or count > UINT64_MAX:
            raise OverflowError("event-bar aggregate exceeds fixed-point budget")
        return _Accumulator(self.first_sequence, trade.sequence, self.open_time_ns, trade.event_time_ns,
                            self.open_ticks, max(self.high_ticks, trade.price_ticks), min(self.low_ticks, trade.price_ticks),
                            trade.price_ticks, quantity, notional, count)


@dataclass(frozen=True)
class _SymbolState:
    published: int = 0
    current: _Accumulator | None = None


class StreamingEventBarBuilder:
    """Single-owner online builder; no reordering, hidden sink or retained history.

    Source fingerprints are caller attestations of a corpus/manifest revision.
    Ordering and per-trade changes are failure-atomic; chunks keep their accepted
    prefix. Output backpressure requires drain() followed by retry of that trade.
    """

    def __init__(self, config: EventBarConfig, *, source_id: str, source_sha256: str) -> None:
        if not isinstance(config, EventBarConfig):
            raise TypeError("config must be EventBarConfig")
        _name(source_id, 512, "source_id")
        _digest(source_sha256)
        self._config, self._source_id, self._source_sha256 = config, source_id, source_sha256
        self._configuration_sha256 = config.configuration_sha256
        self._symbols: dict[str, _SymbolState] = {}
        self._pending: deque[EventBar] = deque()
        self._sequence: int | None = None
        self._event_time: int | None = None
        self._available: int | None = None
        self._finished = False
        self._finalized_at: int | None = None
        self._next_emission = 0
        self._counts = dict(accepted_events=0, accepted_volume_lots=0, completed_bars=0, completed_volume_lots=0,
                            completed_ticks=0, partial_emitted_bars=0, partial_emitted_volume_lots=0, partial_emitted_ticks=0,
                            discarded_tail_events=0, discarded_tail_volume_lots=0, ignored_zero_quantity_events=0,
                            symbols_high_water=0, pending_high_water=0)

    @property
    def config(self) -> EventBarConfig:
        return self._config

    @property
    def source_id(self) -> str:
        return self._source_id

    @property
    def source_sha256(self) -> str:
        return self._source_sha256

    def _bar(self, symbol: str, state: _SymbolState, current: _Accumulator, available: int,
             complete: bool, emission: int) -> EventBar:
        return EventBar(symbol=symbol, bar_number=state.published+1, emission_index=emission, **asdict(current),
                        available_at_ns=available, complete=complete, price_scale=self.config.price_scale,
                        quantity_scale=self.config.quantity_scale, source_id=self.source_id, source_sha256=self.source_sha256,
                        configuration_sha256=self._configuration_sha256)

    def push(self, trade: EventBarTrade) -> None:
        if self._finished:
            raise RuntimeError("event-bar builder is finalized")
        if not isinstance(trade, EventBarTrade):
            raise TypeError("trade must be EventBarTrade")
        trade.__post_init__()
        if self._sequence is not None and trade.sequence <= self._sequence:
            raise ValueError("duplicate/backward trade sequence")
        if self._event_time is not None and trade.event_time_ns < self._event_time:
            raise ValueError("late/backward trade event time")
        if self._available is not None and trade.available_at_ns < self._available:
            raise ValueError("backward trade publication time")
        if trade.symbol not in self._symbols and len(self._symbols) >= self.config.max_symbols:
            raise EventBarCapacityError("seen-symbol registry is full; no eviction is performed")
        if self._counts["accepted_events"] >= UINT64_MAX:
            raise OverflowError("accepted-event count exceeds UInt64")
        state = self._symbols.get(trade.symbol, _SymbolState())
        ignored = self.config.mode == "volume" and trade.quantity_lots == 0
        current = state.current
        bar = None
        if not ignored:
            current = current.add(trade) if current is not None else _Accumulator.start(trade)
            value = current.tick_count if self.config.mode == "tick_count" else current.quantity_lots
            if value >= self.config.threshold:
                if len(self._pending) >= self.config.max_pending_bars:
                    raise EventBarCapacityError("pending output is full; drain and retry this trade")
                bar = self._bar(trade.symbol, state, current, trade.available_at_ns, True, self._next_emission)
        # Commit only after validation, arithmetic, output capacity and bar construction.
        self._symbols[trade.symbol] = _SymbolState(state.published+(bar is not None), None if bar is not None else current)
        self._sequence, self._event_time, self._available = trade.sequence, trade.event_time_ns, trade.available_at_ns
        self._counts["accepted_events"] += 1
        self._counts["accepted_volume_lots"] += trade.quantity_lots
        self._counts["ignored_zero_quantity_events"] += ignored
        if bar is not None:
            self._pending.append(bar)
            self._next_emission += 1
            self._counts["completed_bars"] += 1
            self._counts["completed_volume_lots"] += bar.quantity_lots
            self._counts["completed_ticks"] += bar.tick_count
        self._counts["symbols_high_water"] = max(self._counts["symbols_high_water"], len(self._symbols))
        self._counts["pending_high_water"] = max(self._counts["pending_high_water"], len(self._pending))

    def push_frame(self, frame: pl.DataFrame) -> int:
        if self._finished:
            raise RuntimeError("event-bar builder is finalized")
        if not isinstance(frame, pl.DataFrame) or frame.schema != TRADE_SCHEMA or frame.columns != list(TRADE_SCHEMA):
            raise ValueError("event-bar chunks must use the exact fixed-point trade schema")
        if frame.height > self.config.max_chunk_rows or frame.estimated_size() > MAX_FRAME_BYTES:
            raise ValueError("event-bar input chunk row/byte budget exceeded")
        for index, values in enumerate(frame.clone().iter_rows(buffer_size=256)):
            try:
                self.push(EventBarTrade(*values))
            except (ValueError, TypeError, OverflowError, RuntimeError) as error:
                raise EventBarBatchError(index, str(error)) from error
        return frame.height

    def drain(self, limit: int | None = None) -> tuple[EventBar, ...]:
        if limit is not None:
            _integer(limit, 1, self.config.max_pending_bars, "drain limit")
        count = min(len(self._pending), limit if limit is not None else len(self._pending))
        return tuple(self._pending.popleft() for _ in range(count))

    def finish(self, as_of_ns: int) -> None:
        if self._finished:
            raise RuntimeError("event-bar builder is already finalized")
        _time(as_of_ns, "finish as_of_ns")
        if self._available is not None and as_of_ns < self._available:
            raise ValueError("finish cannot precede the last trade publication")
        tails = [(symbol, state, state.current) for symbol, state in self._symbols.items() if state.current is not None]
        tails.sort(key=lambda item: (item[2].last_sequence, item[0]))
        bars = []
        if self.config.tail_policy == "emit":
            if len(self._pending)+len(tails) > self.config.max_pending_bars:
                raise EventBarCapacityError("pending output cannot hold all terminal tails; drain then retry finish")
            for index, (symbol, state, current) in enumerate(tails):
                bars.append(self._bar(symbol, state, current, as_of_ns, False, self._next_emission+index))
        for symbol, state, current in tails:
            category = "partial_emitted" if self.config.tail_policy == "emit" else "discarded_tail"
            if category == "partial_emitted":
                self._counts["partial_emitted_bars"] += 1
                self._counts["partial_emitted_ticks"] += current.tick_count
            else:
                self._counts["discarded_tail_events"] += current.tick_count
            self._counts[category+"_volume_lots"] += current.quantity_lots
            self._symbols[symbol] = _SymbolState(state.published+(self.config.tail_policy == "emit"))
        self._pending.extend(bars)
        self._next_emission += len(bars)
        self._counts["pending_high_water"] = max(self._counts["pending_high_water"], len(self._pending))
        self._finished = True
        self._finalized_at = as_of_ns

    @property
    def metrics(self) -> dict[str, Any]:
        return {**self._counts, "registered_symbols": len(self._symbols),
                "open_bars": sum(s.current is not None for s in self._symbols.values()),
                "open_volume_lots": sum(s.current.quantity_lots for s in self._symbols.values() if s.current is not None),
                "open_ticks": sum(s.current.tick_count for s in self._symbols.values() if s.current is not None),
                "pending_bars": len(self._pending), "finished": self._finished, "finalized_as_of_ns": self._finalized_at,
                "last_sequence": self._sequence,
                "last_event_time_ns": self._event_time, "last_available_at_ns": self._available,
                "source_id": self.source_id, "source_sha256": self.source_sha256,
                "configuration_sha256": self._configuration_sha256}


BAR_SCHEMA = {"symbol": pl.String, **{n: pl.UInt64 for n in ("bar_number", "emission_index", "first_sequence", "last_sequence")},
              **{n: pl.Int64 for n in ("open_time_ns", "close_time_ns", "available_at_ns", "open_ticks", "high_ticks", "low_ticks", "close_ticks")},
              "quantity_lots": pl.UInt64, "notional_ticks_lots": pl.Decimal(38, 0), "tick_count": pl.UInt64,
              "complete": pl.Boolean, "price_scale": pl.UInt64, "quantity_scale": pl.UInt64,
              "source_id": pl.String, "source_sha256": pl.String, "configuration_sha256": pl.String, "vwap": pl.Float64}


def bars_to_frame(bars: Iterable[EventBar]) -> pl.DataFrame:
    """Materialize a bounded exact-integer bar table, with nullable physical VWAP."""
    rows: list[dict[str, Any]] = []
    budget = 0
    for bar in bars:
        if len(rows) >= MAX_FRAME_ROWS:
            raise ValueError("event-bar output frame row budget exceeded")
        if not isinstance(bar, EventBar):
            raise TypeError("bars must contain EventBar values")
        bar.__post_init__()
        budget += 400+len(bar.source_id.encode())+len(bar.symbol.encode())
        if budget > MAX_FRAME_BYTES:
            raise ValueError("event-bar output frame byte budget exceeded")
        row = asdict(bar)
        row["notional_ticks_lots"] = Decimal(bar.notional_ticks_lots)
        row["vwap"] = bar.vwap
        rows.append(row)
    return pl.DataFrame(rows, schema=BAR_SCHEMA)
