"""Failure-atomic admission and retained-history resource regressions."""
from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from sortedcontainers import SortedDict

import gambit.contract_pnl as contract_pnl_module
from gambit.account import Account
from gambit.account_rollback import SortedDictJournal, discard_from
from gambit.pq_types import Contract, ContractGroup, MarketOrder, Trade

pytestmark = pytest.mark.native


def fill(contract, timestamp, qty=1, price=100.0):
    order = MarketOrder(contract=contract, timestamp=timestamp, qty=qty * 2)
    return Trade(contract, order, timestamp, qty, price, -.1, .25,
                 properties=SimpleNamespace(terms={"partial": [1, 2]}))


def freeze(value):
    if isinstance(value, np.datetime64):
        return str(value), str(value.dtype)
    if isinstance(value, np.ndarray):
        return str(value.dtype), tuple(freeze(item) for item in value)
    if isinstance(value, (float, np.floating)) and math.isnan(value):
        return "NaN"
    if isinstance(value, dict):
        return tuple((freeze(key), freeze(item)) for key, item in value.items())
    if isinstance(value, (tuple, list)):
        return tuple(freeze(item) for item in value)
    return value


def account_state(account):
    """Read owned state directly; never use the production rollback machinery."""
    return freeze({
        "contracts": [(key, id(value)) for key, value in account.contracts.items()],
        "symbols": [(key, id(value)) for key, value in account.symbol_pnls.items()],
        "groups": [(key, [id(value) for value in values])
                   for key, values in account.symbol_pnls_by_contract_group.items()],
        "trades": [(id(t), id(t.order), t.timestamp, t.qty, t.price, t.fee, t.commission,
                    vars(t.properties)) for t in account._trades],
        "dates": [(key, [id(t) for t in values]) for key, values in account._trades_for_date.items()],
        "pnl": list(account._pnl.items()),
        "ledgers": {symbol: (list(ledger._trade_pnl.items()), list(ledger._net_pnl.items()),
                              ledger.open_qtys, ledger.open_prices, ledger.first_trade_timestamp,
                              ledger.final_pnl, ledger.new_trades_added)
                    for symbol, ledger in account.symbol_pnls.items()},
    })


def scenario():
    timestamps = np.array(["2026-01-05T09:30", "2026-01-05T15:59", "2026-01-05T16:00",
                           "2026-01-06T09:30"], dtype="datetime64[ns]")
    group, other = ContractGroup.get("undo-main"), ContractGroup.get("undo-new")
    first = Contract.create("UNDO-A", group, multiplier=10, expiry=timestamps[2])
    second = Contract.create("UNDO-B", group, multiplier=5)
    new = Contract.create("UNDO-C", other)
    account = Account([group, other], timestamps, lambda *_: 110.0, SimpleNamespace())
    account.add_trades([fill(first, timestamps[0], 3), fill(second, timestamps[0], -2, 200.0)])
    account.equity(timestamps[-1])  # Includes a frozen expiry value and future cache entries.
    trades = [fill(first, timestamps[1], -1, 120.0), fill(new, timestamps[1]),
              fill(second, timestamps[1], -1, 201.0), fill(first, timestamps[2], 1, 130.0),
              fill(second, timestamps[2], 1, 190.0), fill(second, timestamps[3], 1, 195.0)]
    return account, timestamps, first, second, new, trades


class Interrupted(BaseException):
    pass


@pytest.mark.parametrize("error", [RuntimeError, MemoryError, KeyboardInterrupt, Interrupted, OverflowError])
def test_late_callback_failure_restores_expiry_caches_and_registrations(error):
    account, timestamps, first, second, new, trades = scenario()
    before = account_state(account)
    marks = []

    def price(contract, _timestamps, index, _context):
        marks.append((contract.symbol, index))
        if contract is second and index == 2:
            if error is OverflowError:
                return 1e308
            raise error("late valuation failure")
        return 110.0

    for ledger in account.symbol_pnls.values():
        ledger._price_function = price
    account._price_function = price
    with pytest.raises(error):
        account.add_trades(trades)
    assert (first.symbol, 2) in marks and (new.symbol, 1) in marks
    assert account_state(account) == before
    assert getattr(account, "_trade_journal", None) is None
    assert all(getattr(ledger, "_trade_journal", None) is None for ledger in account.symbol_pnls.values())
    for ledger in account.symbol_pnls.values():
        ledger._price_function = lambda *_: 110.0
    account._price_function = lambda *_: 110.0
    account.add_trades(trades)
    assert account.trade_count == 8
    assert np.isfinite(account.equity(timestamps[-1]))


class FailList(list):
    def append(self, value):
        super().append(value)
        if getattr(self, "armed", False):
            self.armed = False
            raise MemoryError("after append")

    def __iadd__(self, values):
        super().__iadd__(values)
        if getattr(self, "armed", False):
            self.armed = False
            raise MemoryError("after history publication")
        return self


class FailDict(dict):
    def __setitem__(self, key, value):
        super().__setitem__(key, value)
        if key == getattr(self, "fail_key", None):
            self.fail_key = None
            raise MemoryError("after registration")


class FailSortedDict(SortedDict):
    def __setitem__(self, key, value):
        super().__setitem__(key, value)
        if getattr(self, "fail_set", False):
            self.fail_set = False
            raise MemoryError("after ledger write")

    def __delitem__(self, key):
        super().__delitem__(key)
        if getattr(self, "fail_delete", False):
            self.fail_delete = False
            raise MemoryError("after cache removal")

    def popitem(self, index=-1):
        item = super().popitem(index)
        if getattr(self, "fail_delete", False):
            self.fail_delete = False
            raise MemoryError("after cache removal")
        return item


@pytest.mark.parametrize("stage", ["contract", "symbol", "group", "old-date", "new-date", "history",
                                  "trade-ledger", "net-ledger", "net-invalidation", "account-invalidation", "kernel"])
def test_one_shot_allocation_failure_after_mutation_rolls_back(stage, monkeypatch):
    account, timestamps, first, _second, new, trades = scenario()
    ledger = account.symbol_pnls[first.symbol]
    if stage in {"contract", "symbol"}:
        mapping = FailDict(account.contracts if stage == "contract" else account.symbol_pnls)
        mapping.fail_key = new.symbol
        if stage == "contract":
            account.contracts = mapping
        else:
            account.symbol_pnls = mapping
    elif stage == "group":
        group = first.contract_group.name
        # New symbol in an existing group: test truncation, not only key removal.
        replacement = Contract.create("UNDO-D", first.contract_group)
        trades = [fill(replacement, trade.timestamp, trade.qty, trade.price) if trade.contract is new else trade
                  for trade in trades]
        account.symbol_pnls_by_contract_group[group] = FailList(account.symbol_pnls_by_contract_group[group])
        account.symbol_pnls_by_contract_group[group].armed = True
    elif stage == "old-date":
        key = first.symbol, timestamps[0].astype("datetime64[D]")
        account._trades_for_date[key] = FailList(account._trades_for_date[key])
        account._trades_for_date[key].armed = True
    elif stage == "new-date":
        armed = True

        def new_bucket():
            nonlocal armed
            bucket = FailList()
            bucket.armed = armed
            armed = False
            return bucket
        account._trades_for_date = defaultdict(new_bucket, account._trades_for_date)
    elif stage == "history":
        account._trades = FailList(account._trades)
        account._trades.armed = True
    elif stage in {"trade-ledger", "net-ledger", "net-invalidation", "account-invalidation"}:
        attribute = "_trade_pnl" if stage == "trade-ledger" else "_pnl" if stage == "account-invalidation" else "_net_pnl"
        owner = account if stage == "account-invalidation" else ledger
        mapping = FailSortedDict(getattr(owner, attribute))
        setattr(owner, attribute, mapping)
        if stage.endswith("invalidation"):
            mapping.fail_delete = True
        else:
            mapping.fail_set = True
    else:
        original = contract_pnl_module.calculate_trade_pnl
        calls = 0

        def fail_kernel(*args):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise MemoryError("second timestamp kernel allocation")
            return original(*args)
        monkeypatch.setattr(contract_pnl_module, "calculate_trade_pnl", fail_kernel)

    before = account_state(account)
    with pytest.raises(MemoryError):
        account.add_trades(trades)
    assert account_state(account) == before
    assert getattr(account, "_trade_journal", None) is None
    account.add_trades(trades)
    assert account.trade_count == 8


def test_undo_preparation_allocation_failure_does_not_leave_active_state():
    account, _timestamps, _first, second, _new, trades = scenario()

    class FailCopy(np.ndarray):
        def copy(self, *args, **kwargs):
            raise MemoryError("lot undo allocation")

    ledger = account.symbol_pnls[second.symbol]
    ledger.open_qtys = ledger.open_qtys.view(FailCopy)
    before = account_state(account)
    with pytest.raises(MemoryError, match="lot undo"):
        account.add_trades(trades)
    assert account_state(account) == before
    assert getattr(account, "_trade_journal", None) is None
    assert all(getattr(item, "_trade_journal", None) is None for item in account.symbol_pnls.values())
    ledger.open_qtys = np.asarray(ledger.open_qtys)
    account.add_trades(trades)
    assert account.trade_count == 8


@pytest.mark.parametrize("ledger_name", ["_trade_pnl", "_net_pnl"])
@pytest.mark.parametrize("phase", ["after-index-add", "during-index-expand"])
def test_partial_sorted_index_allocation_failure_restores_valid_ledgers(ledger_name, phase):
    account, _timestamps, first, _second, _new, trades = scenario()
    mapping = getattr(account.symbol_pnls[first.symbol], ledger_name)
    before = account_state(account)
    armed = True
    if phase == "after-index-add":
        original = mapping._list_add

        def fail_add(key):
            nonlocal armed
            original(key)
            if armed:
                armed = False
                raise MemoryError("between sorted index and dict insertion")
        mapping._list_add = fail_add
    else:
        original = mapping._list._expand

        def fail_expand(index):
            nonlocal armed
            if armed:
                armed = False
                raise MemoryError("after block insertion, before index size update")
            return original(index)
        mapping._list._expand = fail_expand

    with pytest.raises(MemoryError):
        account.add_trades(trades)
    assert account_state(account) == before
    for ledger in account.symbol_pnls.values():
        ledger._trade_pnl._check()
        ledger._net_pnl._check()
    account.add_trades(trades)
    assert account.trade_count == 8


def test_admission_never_copies_retained_sorted_ledgers(monkeypatch):
    account, _timestamps, _first, _second, _new, trades = scenario()

    def forbidden_copy(_self):
        raise AssertionError("retained ledger copied during admission")
    monkeypatch.setattr(SortedDict, "copy", forbidden_copy)
    account.add_trades(trades)
    assert account.trade_count == 8


@pytest.mark.parametrize("count", [32, 256])
def test_single_fill_does_not_iterate_retained_cache_prefix(count):
    class CountingDict(SortedDict):
        reads = 0

        def __iter__(self):
            for key in super().__iter__():
                type(self).reads += 1
                yield key

    timestamps = np.datetime64("2026-01-05T09:30", "ns") + np.arange(count + 1) * np.timedelta64(1, "s")
    group = ContractGroup.get("undo-linear")
    contract = Contract.create("UNDO-LINEAR", group)
    account = Account([group], timestamps, lambda *_: 100.0, SimpleNamespace())
    account.add_trades([fill(contract, timestamp) for timestamp in timestamps[:-1]])
    account.equity(timestamps[-2])
    ledger = account.symbol_pnls[contract.symbol]
    ledger._trade_pnl = CountingDict(ledger._trade_pnl)
    ledger._net_pnl = CountingDict(ledger._net_pnl)
    account._pnl = CountingDict(account._pnl)
    CountingDict.reads = 0
    account.add_trades([fill(contract, timestamps[-1])])
    assert CountingDict.reads <= 8
    assert account.trade_count == count + 1


def test_nested_admission_is_rejected_and_outer_batch_restored():
    account, timestamps, first, _second, _new, trades = scenario()
    before = account_state(account)
    attempted = False

    def price(*_args):
        nonlocal attempted
        if not attempted:
            attempted = True
            account.add_trades([fill(first, timestamps[1])])
        return 110.0

    account.symbol_pnls[first.symbol]._price_function = price
    with pytest.raises(RuntimeError, match="admission.*active"):
        account.add_trades(trades)
    assert account_state(account) == before


def test_same_time_failure_restores_overwritten_ledger_and_detached_terms():
    account, timestamps, first, second, _new, _trades = scenario()
    before = account_state(account)
    trades = [fill(first, timestamps[0], -1, 120.0), fill(first, timestamps[0], 1, 130.0),
              fill(second, timestamps[0], 1, 190.0)]
    original_terms = [vars(trade.properties).copy() for trade in trades]

    def fail(*_args):
        raise MemoryError("same timestamp after first symbol committed")

    account.symbol_pnls[second.symbol]._price_function = fail
    with pytest.raises(MemoryError):
        account.add_trades(trades)
    assert account_state(account) == before
    assert [vars(trade.properties) for trade in trades] == original_terms
    account.symbol_pnls[second.symbol]._price_function = lambda *_: 110.0
    account.add_trades(trades)
    ledger = account.symbol_pnls[first.symbol]
    assert list(ledger.open_qtys) == [2, 1]
    assert list(ledger.open_prices) == [100.0, 130.0]
    assert ledger.pnl(timestamps[0])[2] == 200.0
    trades[0].properties.terms["partial"].append(999)
    assert account.trades()[2].properties.terms["partial"] == [1, 2]


@pytest.mark.parametrize("start", ["1970-01-01T00:00", "2026-01-05T09:30"])
def test_mixed_unit_same_time_rollback_retains_original_key_units(start):
    timestamp = np.datetime64(start, "ns")
    timestamps = np.array([timestamp, timestamp + np.timedelta64(1, "m")])
    group = ContractGroup.get("undo-unit-keys")
    first, second = [Contract.create(symbol, group) for symbol in ["UNIT-A", "UNIT-B"]]
    account = Account([group], timestamps, lambda *_: 110.0, SimpleNamespace())
    account.add_trades([fill(first, timestamp), fill(second, timestamp)])
    account.equity(timestamps[-1])
    before = account_state(account)

    def fail(*_args):
        raise RuntimeError("mixed unit failure")

    account.symbol_pnls[second.symbol]._price_function = fail
    minute = timestamp.astype("datetime64[m]")
    with pytest.raises(RuntimeError, match="mixed unit"):
        account.add_trades([fill(first, minute), fill(second, minute)])
    assert account_state(account) == before


def test_callback_valuation_reads_restore_old_gaps_and_untouched_symbol():
    timestamps = np.datetime64("2026-01-05T09:30", "ns") + np.arange(6) * np.timedelta64(1, "m")
    group = ContractGroup.get("undo-callback-read")
    first, second, untouched = [Contract.create(symbol, group) for symbol in ["READ-A", "READ-B", "READ-C"]]
    account = Account([group], timestamps, lambda *_: 110.0, SimpleNamespace())
    account.add_trades([fill(contract, timestamps[0]) for contract in [first, second, untouched]])
    account.equity(timestamps[-1])
    before = account_state(account)
    reading = False

    def price(contract, _timestamps, i, _context):
        nonlocal reading
        if not reading:
            reading = True
            account.equity(timestamps[1])  # Adds cache keys before the batch's first timestamp.
        if contract is second and i == 4:
            raise RuntimeError("after reentrant valuation read")
        return 110.0

    for ledger in account.symbol_pnls.values():
        ledger._price_function = price
    with pytest.raises(RuntimeError, match="valuation read"):
        account.add_trades([fill(first, timestamps[3]), fill(second, timestamps[3]), fill(second, timestamps[4])])
    assert account_state(account) == before
    assert all(ledger._trade_journal is None for ledger in account.symbol_pnls.values())


@pytest.mark.parametrize("fail_at", [1, 2, 5])
def test_undo_record_allocation_failure_precedes_ledger_mutation(fail_at, monkeypatch):
    account, _timestamps, _first, _second, _new, trades = scenario()
    before = account_state(account)
    original = SortedDictJournal.record
    calls = 0

    def fail_after_record(self, key):
        nonlocal calls
        original(self, key)
        calls += 1
        if calls == fail_at:
            raise MemoryError("undo allocation")

    monkeypatch.setattr(SortedDictJournal, "record", fail_after_record)
    with pytest.raises(MemoryError, match="undo allocation"):
        account.add_trades(trades)
    assert account_state(account) == before
    account.add_trades(trades)
    assert account.trade_count == 8


@pytest.mark.parametrize("after_record", [False, True])
def test_date_undo_allocation_failure_before_publication_restores_ledgers(after_record, monkeypatch):
    account, _timestamps, _first, _second, _new, trades = scenario()
    before = account_state(account)
    original = account._prepare_trade_journal
    armed = True

    class FailDateUndo(dict):
        def __setitem__(self, key, value):
            nonlocal armed
            if after_record:
                super().__setitem__(key, value)
            if armed:
                armed = False
                raise MemoryError("date undo allocation")
            super().__setitem__(key, value)

    def prepare(*args):
        return replace(original(*args), date_lengths=FailDateUndo())

    monkeypatch.setattr(account, "_prepare_trade_journal", prepare)
    with pytest.raises(MemoryError, match="date undo"):
        account.add_trades(trades)
    assert account_state(account) == before
    account.add_trades(trades)
    assert account.trade_count == 8


@pytest.mark.parametrize("initial_count", [0, 8])
@pytest.mark.parametrize("key_kind", ["integer", "epoch-datetime", "modern-datetime"])
def test_ordered_journal_restores_seeded_overwrites_appends_deletions_and_gaps(initial_count, key_kind):
    rng = np.random.default_rng(20261230)
    origin = np.datetime64("1970-01-01T00:00" if key_kind == "epoch-datetime" else "2026-01-05T09:30", "ns")

    def key_for(number, unit="ns"):
        return number if key_kind == "integer" else (origin + np.timedelta64(number, "m")).astype(f"datetime64[{unit}]")

    for _ in range(100):
        initial = {key_for(int(key)): (int(key), "original") for key in rng.choice(40, size=initial_count, replace=False)}
        mapping = SortedDict(initial)
        journal = SortedDictJournal(mapping)
        for sequence in range(30):
            key = key_for(int(rng.integers(0, 60)), str(rng.choice(["m", "s", "ns"])))
            operation = int(rng.integers(0, 3))
            if operation == 0:
                discard_from(mapping, key, journal)
            else:
                journal.record(key)
                if operation == 1:
                    mapping[key] = (sequence, "new")
                else:
                    mapping.pop(key, None)
        journal.rollback()
        assert dict(mapping) == initial
        assert list(mapping) == sorted(initial)
        assert freeze(list(mapping.items())) == freeze(sorted(initial.items()))
        mapping._check()
