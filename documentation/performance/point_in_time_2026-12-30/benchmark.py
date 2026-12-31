"""Bounded paired SP-06 public-read/full-strategy performance and parity campaign."""
from __future__ import annotations
import argparse
import cProfile
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import platform
import pstats
import resource
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
CASES = [f'{kind}_{size}' for kind in ['exact', 'prior', 'window', 'strategy'] for size in [1000, 10000]]


def sha(value):
    return hashlib.sha256(value).hexdigest()


def fixture(size):
    import numpy as np
    import polars as pl
    count = size // 40
    origin = np.datetime64('2024-01-02T09:30', 'ns')
    observed = origin + np.arange(count) * np.timedelta64(1, 'm')
    frames = []
    for symbol in range(10):
        for field in ['price', 'volume']:
            for revision, delay in [('z-initial', 0), ('a-corrected', 180)]:
                lags = np.where(np.arange(count) % 3 == 1, 30, 0) + delay
                values = 100. + symbol * 2 + np.arange(count) * .125 + (.25 if delay else 0)
                frames.append(pl.DataFrame(dict(symbol=[f'S{symbol}'] * count, field=[field] * count,
                    observation_time=observed, available_time=observed + lags * np.timedelta64(1, 's'),
                    revision=[revision] * count, value=values)))
    frame = pl.concat(frames).sample(fraction=1, shuffle=True, seed=627)
    assert frame.height == size
    return frame, origin, count


def read_loop(data, kind, origin, count):
    import numpy as np
    from gambit.market_data import MarketDataAvailabilityPolicy
    output = []
    for index in range(50):
        requested = origin + np.timedelta64(((index * 17) % count) * 60, 's')
        heartbeat = requested + np.timedelta64((index % 5) * 30, 's')
        symbol, field = f'S{index % 10}', 'price' if index % 2 else 'volume'
        if kind == 'window':
            output.append(data.read_window(symbol, field, requested - np.timedelta64(5, 'm'), requested,
                                          as_of=heartbeat, missing_policy=MarketDataAvailabilityPolicy.SKIP))
        else:
            output.append(data.read(symbol, field, requested, as_of=heartbeat, allow_previous=kind == 'prior',
                                    missing_policy=MarketDataAvailabilityPolicy.SKIP))
    return output


def strategy_setup(data, origin):
    import numpy as np
    from gambit.market_data import PointInTimeIndicator, PointInTimePriceFunction
    from gambit.pq_types import Contract, ContractGroup, MarketOrder
    from gambit.strategy import Strategy
    from gambit.strategy_components import SimpleMarketSimulator
    Contract.clear_cache()
    ContractGroup.clear_cache()
    group = ContractGroup.get('causal')
    contract = Contract.create('S0', group, multiplier=10.)
    ts = origin + np.arange(24) * np.timedelta64(1, 'm')
    adapter = PointInTimePriceFunction(data, allow_previous=True, max_age=np.timedelta64(2, 'm'))
    indicator = PointInTimeIndicator(data, symbol='S0', allow_previous=True, max_age=np.timedelta64(2, 'm'))
    strategy = Strategy(ts, [group], adapter, starting_equity=10000., trade_lag=0, log_trades=False)
    strategy.add_indicator('causal_price', indicator)
    def signal(_group, _timestamps, indicators, _signals, _context):
        return np.isfinite(indicators.causal_price)
    def rule(_group, index, timestamps, _indicators, _signal, _account, _orders, _context):
        return [MarketOrder(contract=contract, timestamp=timestamps[index], qty=1 if index % 2 == 0 else -1,
                            reason_code='CAUSAL')]
    strategy.add_signal('rebalance', signal, depends_on_indicators=['causal_price'])
    strategy.add_rule('rebalance', rule, signal_name='rebalance')
    strategy.add_market_sim(SimpleMarketSimulator(adapter, commission=.01))
    return strategy, group


def worker(case, expected):
    import numpy as np
    import polars as pl
    import gambit.market_data as module
    assert sha(Path(module.__file__).read_bytes()) == expected
    kind, size_text = case.split('_')
    size = int(size_text)
    frame, origin, count = fixture(size)
    setup_wall, setup_cpu = time.perf_counter(), time.process_time()
    data = module.PointInTimeMarketData(frame, source='sp06-synthetic', dataset_revision='1')
    construction = dict(wall_seconds=time.perf_counter() - setup_wall, cpu_seconds=time.process_time() - setup_cpu)
    walls, cpus, setups = [], [], []
    if kind == 'strategy':
        for _ in range(2):
            setup_wall, setup_cpu = time.perf_counter(), time.process_time()
            strategy, group = strategy_setup(data, origin)
            setups.append(dict(wall_seconds=time.perf_counter() - setup_wall, cpu_seconds=time.process_time() - setup_cpu))
            wall, cpu = time.perf_counter(), time.process_time()
            result = strategy.run()
            walls.append(time.perf_counter() - wall)
            cpus.append(time.process_time() - cpu)
        frames = {name: frame.write_json() for name, frame in result.frames.items()}
        indicators = strategy.indicator_values[group.name].causal_price.tolist()
        assert len(result.trades) == 24 and strategy.account.position(group, strategy.timestamps[-1]) == 0
        assert result.provenance.input_fingerprints == {'market_data': data.fingerprint}
        # Independent expected prices from initial publication lags; each exact
        # heartbeat sees its own initial value unless its publication is delayed.
        expected_values = [100. + (i - 1 if i % 3 == 1 else i) * .125 for i in range(24)]
        assert indicators == expected_values
        assert result.trades['price'].to_list() == expected_values
        expected_net = sum((expected_values[i + 1] - expected_values[i]) * 10 - .02 for i in range(0, 24, 2))
        assert np.isclose(strategy.account.equity(strategy.timestamps[-1]), 10000. + expected_net)
        provenance = result.provenance.snapshot()
        provenance.pop('captured_at')
        output = dict(frames=frames, indicators=indicators,
                      input_provenance={k: provenance[k] for k in ['configuration', 'configuration_digest', 'input_fingerprints', 'package_version', 'git_commit']},
                      counters={k: v for k, v in asdict(result.telemetry).items() if k != 'stages'})
        collections = None
        scope = 'median of two complete 24-heartbeat traded Strategy.run calls; setup/export excluded'
    else:
        for _ in range(5):
            wall, cpu = time.perf_counter(), time.process_time()
            result = read_loop(data, kind, origin, count)
            walls.append(time.perf_counter() - wall)
            cpus.append(time.process_time() - cpu)
        output = [item.write_json() if isinstance(item, pl.DataFrame) else (None if item is None else asdict(item)) for item in result]
        # Count separately, after timing. Include all work inside public reads.
        profile = cProfile.Profile()
        profile.enable()
        read_loop(data, kind, origin, count)
        profile.disable()
        profile_rows = [(key, values) for key, values in pstats.Stats(profile).stats.items()
                        if "method 'collect' of 'builtins.PyLazyFrame'" in key[2]]
        assert len(profile_rows) == 1, 'native Polars collection counter missing'
        collections = profile_rows[0][1][1]
        provenance = None
        scope = 'median of five complete 50-read loops; profile and output serialization excluded'
    encoded = json.dumps(output, sort_keys=True, default=str, allow_nan=False).encode()
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * (1 if sys.platform == 'darwin' else 1024)
    print(json.dumps(dict(case=case, source_sha256=expected, wall_seconds=statistics.median(walls),
                         cpu_seconds=statistics.median(cpus), peak_rss_bytes=rss, wall_samples=walls, cpu_samples=cpus,
                         construction=construction, strategy_setup=setups, output_sha256=sha(encoded),
                         input_fingerprint=data.fingerprint, output=json.loads(encoded), provenance=provenance, collect_calls_per_50=collections,
                         polars=pl.__version__, numpy=np.__version__, scope=scope)))


def campaign(args):
    import psutil
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    plan = dict(cases=CASES, pairs=10, sequential=True, alternating=True, worker_seconds=60,
                worker_mib=512, campaign_seconds=300, platform=platform.platform(), python=sys.version,
                harness_sha256=sha(Path(__file__).read_bytes()), thread_counts=dict(POLARS_MAX_THREADS=1, OPENBLAS_NUM_THREADS=1),
                builds={v: json.loads((getattr(args,v) / 'identity.json').read_text()) for v in ['before', 'after']})
    (out/'campaign.json').write_text(json.dumps(plan, indent=2)+'\n')
    rows = []
    started = time.monotonic()
    for case in CASES:
        for pair in range(10):
            for variant in (['before','after'] if pair % 2 == 0 else ['after','before']):
                assert time.monotonic()-started < 300
                path = getattr(args,variant).resolve()
                log = out/f'{case}-{pair:02}-{variant}.log'
                env = dict(os.environ, PYTHONPATH=str(path/'src'), POLARS_MAX_THREADS='1', OPENBLAS_NUM_THREADS='1')
                command = [sys.executable, str(Path(__file__).resolve()), '--worker',case,'--expected',plan['builds'][variant]['source_sha256']]
                launch = time.monotonic()
                peak = 0
                with log.open('w') as stream:
                    process = subprocess.Popen(command,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
                    try:
                        while process.poll() is None:
                            try:
                                parent=psutil.Process(process.pid)
                                peak=max(peak,parent.memory_info().rss+sum(p.memory_info().rss for p in parent.children(recursive=True)))
                            except psutil.NoSuchProcess:
                                pass
                            if peak>512*1024**2 or time.monotonic()-launch>60 or time.monotonic()-started>300:
                                raise RuntimeError('declared resource ceiling')
                            time.sleep(.01)
                        assert process.returncode==0,log.read_text()
                    finally:
                        if process.poll() is None:
                            process.kill();process.wait()
                result=json.loads(log.read_text().strip().splitlines()[-1])
                result.update(variant=variant,pair=pair,sampled_peak_rss_bytes=peak)
                rows.append(result)
                (out/'rows.json').write_text(json.dumps(rows,indent=2)+'\n')
    summary={}
    for case in CASES:
        selected=[r for r in rows if r['case']==case]
        assert len({r['output_sha256'] for r in selected})==1,f'output mismatch {case}'
        assert len({r['input_fingerprint'] for r in selected})==1
        if case.startswith('strategy'):
            before_provenance = next(r['provenance'] for r in selected if r['variant']=='before').copy()
            after_provenance = next(r['provenance'] for r in selected if r['variant']=='after').copy()
            before_provenance.pop('run_fingerprint')
            after_provenance.pop('run_fingerprint')
            # Execution provenance must acknowledge the implementation change.
            # Replace only the exact PointInTimeMarketData source digest.
            before_code = plan['builds']['before']['class_source_sha256']
            after_code = plan['builds']['after']['class_source_sha256']
            assert before_code != after_code
            assert json.dumps(before_provenance, sort_keys=True).replace(before_code, after_code) == json.dumps(after_provenance, sort_keys=True), 'unexplained execution provenance difference'
        medians={v:{key:statistics.median(r[key] for r in selected if r['variant']==v)
                    for key in ['wall_seconds','cpu_seconds','peak_rss_bytes']} for v in ['before','after']}
        construction={v:{key:statistics.median(r['construction'][key] for r in selected if r['variant']==v)
                    for key in ['wall_seconds','cpu_seconds']} for v in ['before','after']}
        summary[case]=dict(medians=medians,improvement_percent={k:100*(1-medians['after'][k]/medians['before'][k]) for k in medians['before']},
                           construction=construction,collection_counts={v:sorted({r['collect_calls_per_50'] for r in selected if r['variant']==v},key=str) for v in ['before','after']},
                           output_sha256=selected[0]['output_sha256'])
    (out/'summary.json').write_text(json.dumps(dict(workers=len(rows),elapsed_seconds=time.monotonic()-started,cases=summary),indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker',choices=CASES)
    parser.add_argument('--expected')
    parser.add_argument('--before',type=Path)
    parser.add_argument('--after',type=Path)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    worker(args.worker,args.expected) if args.worker else campaign(args)
