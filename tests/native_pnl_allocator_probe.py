"""Disposable P&L fault probe; raw hooks exist only in an instrumented test build."""
from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import resource
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np


def account_failure(native, mode, helper):
    import gambit.pnl_calculation as calculation
    from gambit.account import Account
    from gambit.pq_types import Contract, ContractGroup, MarketOrder, Trade

    sys.path.insert(0, str(helper))
    probe = importlib.import_module("_gambit_numpy_allocator")
    timestamps = np.array(["2026-01-05T09:30", "2026-01-05T09:31"], dtype="datetime64[ns]")
    group = ContractGroup.get("pnl-allocation")
    contract = Contract.create("PNL-FAULT", group, multiplier=10.)
    account = Account([group], timestamps, lambda *_: 110., SimpleNamespace())

    def fill(index, qty, price):
        return Trade(contract, MarketOrder(contract=contract, timestamp=timestamps[index], qty=qty),
                     timestamps[index], qty, price, .5, .25)

    account.add_trades([fill(0, 2, 100.)])
    before_trades, before_pnl = account.df_trades(), account.df_account_pnl()
    before = account.symbol_pnls[contract.symbol]._snapshot_state()
    original_kernel = calculation.calc_trade_pnl
    original_policy = probe.current_policy()
    raw = "raw" in mode
    policy = probe.new_policy(int(mode[-1]))

    def fail(*args):
        native._allocation_probe_arm(int(mode[-1]) if raw else -1)
        return native.calc_trade_pnl(*args) if raw else probe.invoke(policy, native.calc_trade_pnl, args, {})

    calculation.calc_trade_pnl = fail
    try:
        try:
            account.add_trades([fill(1, 1, 101.)])
        except MemoryError:
            pass
        else:
            raise AssertionError("native accounting fault did not propagate")
    finally:
        calculation.calc_trade_pnl = original_kernel
    assert probe.current_policy() is original_policy
    assert account.trade_count == 1
    assert account.df_trades().equals(before_trades) and account.df_account_pnl().equals(before_pnl)
    ledger = account.symbol_pnls[contract.symbol]
    assert ledger._trade_pnl == before.trade_pnl and ledger._net_pnl == before.net_pnl
    assert np.array_equal(ledger.open_qtys, before.open_qtys) and np.array_equal(ledger.open_prices, before.open_prices)
    stats = native._allocation_probe_stats()
    assert stats[1] == stats[2] and stats[3] == 0
    policy = None
    assert probe.policy_count() == 0
    native._allocation_probe_arm(-1)
    account.add_trades([fill(1, 1, 101.)])
    assert account.trade_count == 2 and account.position(group, timestamps[-1]) == 3
    print(json.dumps(dict(mode=mode, raw_stats=stats, account_restored=True, retry_passed=True)), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=["raw0", "raw1", "numpy0", "numpy1", "success", "limits",
                                          "account0", "account1", "account-raw0", "account-raw1"], required=True)
    parser.add_argument("--numpy-helper", type=Path)
    parser.add_argument("--native-sha256")
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    import gambit.compute_pnl as native
    if args.native_sha256:
        assert hashlib.sha256(Path(native.__file__).read_bytes()).hexdigest() == args.native_sha256

    if args.mode.startswith("account"):
        account_failure(native, args.mode, args.numpy_helper)
        return

    values = (np.ones(8, dtype=int), np.full(8, 100.), np.ones(4, dtype=int), np.full(4, 101.), 10.)
    native._allocation_probe_arm(int(args.mode[-1]) if args.mode.startswith("raw") else -1)
    if args.mode == "limits":
        for position in [0, 2]:
            inputs = list(values)
            inputs[position] = inputs[position].copy()
            inputs[position][0] = np.iinfo(np.int_).min
            native._allocation_probe_arm(-1)
            try:
                native.calc_trade_pnl(*inputs)
            except OverflowError:
                pass
            else:
                raise AssertionError("non-negatable quantity accepted")
            stats = native._allocation_probe_stats()
            assert stats[1] == stats[2] and stats[3] == 0
        # Metadata-only views deliberately exceed the backing allocation. The
        # capacity guard must reject them before allocation or dereference. A
        # raw allocation is armed to fail if that ordering ever regresses.
        count = np.iinfo(np.intc).max + 1
        oversized_q = np.lib.stride_tricks.as_strided(np.array([1], dtype=int), shape=(count,), strides=(np.dtype(int).itemsize,))
        oversized_p = np.lib.stride_tricks.as_strided(np.array([100.]), shape=(count,), strides=(8,))
        empty_q, empty_p = np.array([], dtype=int), np.array([])
        one_q, one_p = np.array([1], dtype=int), np.array([100.])
        rejected = [(empty_q, empty_p, oversized_q, oversized_p),
                    (oversized_q, oversized_p, empty_q, empty_p),
                    (oversized_q[:-1], oversized_p[:-1], one_q, one_p)]
        for arrays in rejected:
            native._allocation_probe_arm(0)
            try:
                native.calc_trade_pnl(*arrays, 1.)
            except OverflowError as error:
                assert "capacity" in str(error)
            else:
                raise AssertionError("oversized FIFO index capacity accepted")
            assert native._allocation_probe_stats() == (0, 0, 0, 0)
        # Exactly INT_MAX is within the index contract. Fail its allocation
        # before dereferencing metadata-only views, proving no off-by-one reject.
        for arrays in [(empty_q, empty_p, oversized_q[:-1], oversized_p[:-1]),
                       (oversized_q[:-1], oversized_p[:-1], empty_q, empty_p)]:
            native._allocation_probe_arm(0)
            try:
                native.calc_trade_pnl(*arrays, 1.)
            except MemoryError:
                pass
            else:
                raise AssertionError("boundary allocation did not fail as armed")
            assert native._allocation_probe_stats() == (1, 0, 0, 0)
        print(json.dumps(dict(mode=args.mode, raw_stats=native._allocation_probe_stats(),
                              oversized_rejected_before_allocation=3, maximum_index_reaches_allocator=2)), flush=True)
        return
    memory_error = False
    policy_stats = None
    if args.mode.startswith("numpy"):
        assert args.numpy_helper is not None
        sys.path.insert(0, str(args.numpy_helper))
        probe = importlib.import_module("_gambit_numpy_allocator")
        original = probe.current_policy()
        policy = probe.new_policy(int(args.mode[-1]))
        try:
            result = probe.invoke(policy, native.calc_trade_pnl, values, {})
        except MemoryError:
            memory_error = True
        else:
            del result
        assert probe.current_policy() is original
        policy_stats = probe.stats(policy)
        del policy
        assert probe.policy_count() == 0
    else:
        try:
            result = native.calc_trade_pnl(*values)
        except MemoryError:
            memory_error = True
        else:
            assert result[0].tolist() == [1] * 12 and result[2] == 0
            del result
    stats = native._allocation_probe_stats()
    print(json.dumps(dict(mode=args.mode, raw_stats=stats, numpy_stats=policy_stats, memory_error=memory_error)), flush=True)
    assert memory_error == (args.mode != "success")
    assert stats[1] == stats[2] and stats[3] == 0, "raw P&L buffers retained after return/error"
    native._allocation_probe_arm(-1)
    retry = native.calc_trade_pnl(*values)
    assert retry[0].tolist() == [1] * 12
    assert native._allocation_probe_stats()[3] == 0


if __name__ == "__main__":
    main()
