"""SP-04 bounded, paired full-extension and public-accounting comparison."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import statistics
import subprocess
import sys
import time

CASES = ['native_append32', 'native_append4096', 'native_offset4096', 'native_large_open_one',
         'account_append32', 'account_append4096', 'account_sparse128', 'account_large_open_one']
ROOT = Path(__file__).resolve().parents[3]


def digest(value):
    return hashlib.sha256(value).hexdigest()


def worker(case, expected):
    import numpy as np
    import gambit.compute_pnl as native
    assert digest(Path(native.__file__).read_bytes()) == expected
    times, cpus = [], []
    if case.startswith('native'):
        size = 32 if case.endswith('32') else 4096
        old = 2048 if case.endswith('one') else (4096 if 'offset' in case else 0)
        new = 1 if case.endswith('one') else size
        q, p = np.ones(old, dtype=int), np.full(old, 100.)
        nq = np.full(new, -1 if 'offset' in case else 1, dtype=int)
        np_ = np.full(new, 101.)
        inputs = [a.copy() for a in (q, p, nq, np_)]
        start, cpu = time.perf_counter(), time.process_time()
        for _ in range(3000):
            result = native.calc_trade_pnl(q, p, nq, np_, 10.)
        times.append((time.perf_counter() - start) / 3000)
        cpus.append((time.process_time() - cpu) / 3000)
        oq, op, realized = result
        if 'offset' in case:
            assert not len(oq) and not len(op) and realized == 40960.
        else:
            assert np.array_equal(oq, np.ones(old + new, dtype=int))
            assert np.array_equal(op, np.r_[p, np_]) and realized == 0.
        assert all(np.array_equal(a, b) for a, b in zip(inputs, (q, p, nq, np_)))
        output = digest(oq.tobytes() + op.tobytes() + repr(realized).encode())
        scope = '3000 complete allocating FIFO calls; seconds per call'
    else:
        from types import SimpleNamespace
        from gambit.account import Account
        from gambit.pq_types import Contract, ContractGroup, MarketOrder, Trade
        count = 128 if 'sparse' in case else (1 if case.endswith('one') else (32 if case.endswith('32') else 4096))
        ts = np.datetime64('2026-01-05T09:30', 'ns') + np.arange(max(count, 2)) * np.timedelta64(1, 'm')
        for rep in range(3):
            group = ContractGroup.get(f'sp04-{rep}')
            contract = Contract.create(f'SP04-{rep}', group, multiplier=10.)
            account = Account([group], ts, lambda *_: 110., SimpleNamespace())
            def fill(t, qty=1, price=100.):
                return Trade(contract, MarketOrder(contract=contract, timestamp=t, qty=qty), t, qty, price, .01, .02)
            seeded = case.endswith('one')
            if seeded:
                account.add_trades([fill(ts[0]) for _ in range(2048)])
            sparse = 'sparse' in case
            fills = [fill(ts[i] if sparse else ts[int(seeded)], -1 if sparse and i % 2 else 1,
                          101. if seeded else 100.) for i in range(count)]
            last = fills[-1].timestamp
            start, cpu = time.perf_counter(), time.process_time()
            if sparse:
                for trade in fills:
                    account.add_trades([trade])
            else:
                account.add_trades(fills)
            equity = account.equity(last)
            times.append(time.perf_counter() - start)
            cpus.append(time.process_time() - cpu)
            expected_position = 2049 if seeded else (0 if sparse else count)
            assert account.position(group, last) == expected_position
            expected_equity = account.starting_equity + (204890. if seeded else expected_position * 100.) - (.03 * (2048 + count) if seeded else .03 * count)
            assert np.isclose(equity, expected_equity, rtol=1e-12, atol=1e-8), (equity, expected_equity)
        # Exports happen after all timing, avoiding influence on later repetitions.
        frames = [account.df_trades(), account.df_pnl(), account.df_account_pnl(), account.df_roundtrip_trades()]
        # Normalize only synthetic per-repetition symbol/group strings; both variants use identical names.
        table_payload = [frame.write_json() for frame in frames]
        ledger = account.symbol_pnls[contract.symbol]
        output = digest(json.dumps(table_payload).encode() + ledger.open_qtys.tobytes() + ledger.open_prices.tobytes())
        scope = 'median of 3 complete public admissions plus final equity; seed/setup/export excluded'
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if sys.platform != 'darwin':
        rss *= 1024
    print(json.dumps(dict(case=case, native_sha256=expected, wall_seconds=statistics.median(times),
                         cpu_seconds=statistics.median(cpus), peak_rss_bytes=rss, output_sha256=output,
                         wall_samples=times, cpu_samples=cpus, scope=scope)))


def campaign(args):
    import psutil
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    manifests = {name: json.loads((path / 'build.json').read_text()) for name, path in [('before', args.before), ('after', args.after)]}
    plan = dict(cases=CASES, pairs=args.pairs, mode=args.mode, order='alternating before/after each pair',
                worker_seconds=60, worker_mib=512, campaign_seconds=300,
                platform=platform.platform(), python=sys.version, builds=manifests,
                harness_sha256=digest(Path(__file__).read_bytes()))
    (out / 'campaign.json').write_text(json.dumps(plan, indent=2) + '\n')
    started = time.monotonic()
    rows = []
    cases = CASES if args.mode == 'all' else args.mode.split(',')
    for case in cases:
        for pair in range(args.pairs):
            for variant in (['before', 'after'] if pair % 2 == 0 else ['after', 'before']):
                assert time.monotonic() - started < 300, 'campaign deadline'
                path = getattr(args, variant).resolve()
                log = out / f'{case}-{pair:02}-{variant}.log'
                env = dict(os.environ, PYTHONPATH=str(path / 'src'), POLARS_MAX_THREADS='1', OPENBLAS_NUM_THREADS='1')
                command = [sys.executable, str(Path(__file__).resolve()), '--worker', case, '--expected', manifests[variant]['native_sha256']]
                launch = time.monotonic()
                peak = 0
                with log.open('w') as stream:
                    process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT, start_new_session=True)
                    try:
                        while process.poll() is None:
                            try:
                                peak = max(peak, psutil.Process(process.pid).memory_info().rss)
                            except psutil.NoSuchProcess:
                                pass
                            if peak > 512 * 1024**2 or time.monotonic() - launch > 60 or time.monotonic() - started > 300:
                                raise RuntimeError('declared resource ceiling')
                            time.sleep(.01)
                        assert process.returncode == 0, log.read_text()
                    finally:
                        if process.poll() is None:
                            process.kill()
                            process.wait()
                result = json.loads(log.read_text().strip().splitlines()[-1])
                result.update(variant=variant, pair=pair, sampled_peak_rss_bytes=peak)
                rows.append(result)
                (out / 'rows.json').write_text(json.dumps(rows, indent=2) + '\n')
    summary = {}
    for case in cases:
        selected = [r for r in rows if r['case'] == case]
        assert len({r['output_sha256'] for r in selected}) == 1, f'output mismatch: {case}'
        stats = {v: {key: statistics.median(r[key] for r in selected if r['variant'] == v)
                      for key in ['wall_seconds', 'cpu_seconds', 'peak_rss_bytes']} for v in ['before', 'after']}
        gains = {key: 100 * (1 - stats['after'][key] / stats['before'][key]) for key in stats['before']}
        summary[case] = dict(medians=stats, improvement_percent=gains, output_sha256=selected[0]['output_sha256'])
    (out / 'summary.json').write_text(json.dumps(dict(elapsed_seconds=time.monotonic() - started, workers=len(rows), cases=summary), indent=2) + '\n')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker', choices=CASES)
    parser.add_argument('--expected')
    parser.add_argument('--before', type=Path)
    parser.add_argument('--after', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--pairs', type=int, default=10)
    parser.add_argument('--mode', default='all')
    args = parser.parse_args()
    worker(args.worker, args.expected) if args.worker else campaign(args)
