"""SP-07 full-portfolio profiles and bounded paired scheduling comparison."""
from __future__ import annotations
import argparse
import cProfile
from dataclasses import asdict
import hashlib
import json
import logging
import os
from pathlib import Path
import platform
import pstats
import resource
import statistics
import subprocess
import sys
import time
import tracemalloc

ROOT=Path(__file__).resolve().parents[3]
CASES={'disjoint32':(32,512,'disjoint'),'disjoint64':(64,1024,'disjoint'),
       'overlap32':(32,512,'overlap'),'aligned32':(32,512,'aligned'),
       'single':(1,4096,'aligned'),'bounded32':(32,512,'bounded')}
sha=lambda value:hashlib.sha256(value).hexdigest()


def grids_for(case):
    import numpy as np
    count,length,kind=CASES[case]
    origin=np.datetime64('2024-01-02T09:30','ns')
    grids=[]
    for rank in range(count):
        offset=0 if kind=='aligned' else (rank//8 if kind=='overlap' else rank)
        grids.append(origin+(np.arange(length)*count+offset)*np.timedelta64(1,'s'))
    start,end=np.datetime64('NaT','ns'),np.datetime64('NaT','ns')
    if kind=='bounded':
        start=origin+np.timedelta64((length//3)*count,'s')
        end=start+np.timedelta64(16*count-1,'s')
    return grids,start,end


def fixture(case):
    import numpy as np
    from gambit.execution_costs import PerUnitCharge
    from gambit.portfolio import Portfolio
    from gambit.pq_types import Contract,ContractGroup,MarketOrder
    from gambit.strategy import Strategy
    from gambit.strategy_components import SimpleMarketSimulator
    logging.getLogger('pq').setLevel(logging.WARNING)
    Contract.clear_cache();ContractGroup.clear_cache()
    grids,start,end=grids_for(case)
    portfolio=Portfolio('sp07')
    trace=[]
    preparations=[]
    def make(rank,grid):
        group=ContractGroup.get(f'G{rank:03}')
        contract=Contract.create(f'S{rank:03}',group,multiplier=10.)
        def price(_contract,_timestamps,index,_context):
            return 100.+rank*.25+index*.125
        def indicator(_group,timestamps,_parents,_context):
            return np.arange(len(timestamps),dtype=float)
        def signal(_group,timestamps,_indicators,_signals,_context):
            return np.arange(len(timestamps))%64==1
        def rule(_group,index,timestamps,_indicators,_signal,_account,_orders,_context):
            quantity=1 if (index//64)%2==0 else -1
            return [MarketOrder(contract=contract,timestamp=timestamps[index],qty=quantity,reason_code='SP07')]
        strategy=Strategy(grid,[group],price,starting_equity=10000.,trade_lag=1,log_trades=False)
        strategy.add_indicator('index',indicator)
        strategy.add_signal('trade',signal,depends_on_indicators=['index'])
        strategy.add_rule('trade',rule,signal_name='trade')
        strategy.add_market_sim(SimpleMarketSimulator(price,commission=.01,fee_model=PerUnitCharge(.005)))
        strategy.record_input_fingerprint('grid',sha(grid.tobytes()))
        strategy.capture_execution_provenance()
        original_prepare=strategy._generate_order_iterations
        original_run=strategy._run_iteration
        def prepare(*args,**kwargs):
            preparations.append(rank)
            return original_prepare(*args,**kwargs)
        def run(index):
            assert len(preparations)==len(grids), 'dispatch before all strategy preparation'
            trace.append((int(strategy.timestamps[index].astype('datetime64[ns]').astype(np.int64)),rank,index))
            original_run(index)
        strategy._generate_order_iterations=prepare
        strategy._run_iteration=run
        return strategy
    for rank,grid in enumerate(grids):portfolio.add_strategy(f's{rank:03}',make(rank,grid))
    return portfolio,grids,start,end,trace,preparations


def schedule_profile(case):
    import numpy as np
    from gambit.portfolio import Portfolio
    grids,start,end=grids_for(case)
    class Grid:
        def __init__(self,values):self.timestamps=values
        def _generate_order_iterations(self,**kwargs):pass
    strategies=[Grid(grid) for grid in grids]
    tracemalloc.start()
    before=tracemalloc.get_traced_memory()[0]
    wall,cpu=time.perf_counter(),time.process_time()
    schedule=Portfolio._generate_order_iterations(None,strategies,start,end)
    elapsed,used_cpu=time.perf_counter()-wall,time.process_time()-cpu
    current,peak=tracemalloc.get_traced_memory()
    if isinstance(schedule,tuple):
        union,indices=schedule
        count=sum(np.count_nonzero(np.isin(grid,union)) for grid in grids)
        dense_bytes=union.nbytes+sum(index.nbytes for _,index in indices)
    else:
        count=sum(1 for _ in schedule)
        dense_bytes=0
    tracemalloc.stop()
    return dict(prepare_wall_seconds=elapsed,prepare_cpu_seconds=used_cpu,retained_traced_bytes=current-before,
                peak_prepare_traced_bytes=peak-before,dense_union_and_index_bytes=dense_bytes,heartbeat_count=int(count))


def worker(case,expected,profile):
    import numpy as np
    import polars as pl
    import gambit.portfolio as module
    assert sha(Path(module.__file__).read_bytes())==expected
    wall,cpu=time.perf_counter(),time.process_time()
    portfolio,grids,start,end,trace,preparations=fixture(case)
    setup=dict(wall_seconds=time.perf_counter()-wall,cpu_seconds=time.process_time()-cpu)
    profiler=cProfile.Profile() if profile else None
    if profiler:profiler.enable()
    wall,cpu=time.perf_counter(),time.process_time()
    portfolio.run(start_date=start,end_date=end)
    elapsed,used_cpu=time.perf_counter()-wall,time.process_time()-cpu
    if profiler:
        profiler.disable()
        stats=pstats.Stats(profiler)
        relevant=[dict(file=key[0],line=key[1],function=key[2],calls=value[1],own_seconds=value[2],cumulative_seconds=value[3])
                  for key,value in stats.stats.items() if key[2] in ['_generate_order_iterations','run_rules','_run_iteration','union1d','searchsorted']]
    else:relevant=None
    expected_events=sorted((int(timestamp.astype('datetime64[ns]').astype(np.int64)),rank,index)
        for rank,grid in enumerate(grids) for index,timestamp in enumerate(grid)
        if (np.isnat(start) or timestamp>=start) and (np.isnat(end) or timestamp<=end))
    assert trace==expected_events and preparations==list(range(len(grids)))
    trace_digest=sha(json.dumps(trace,separators=(',',':')).encode())
    financial={};provenance={};indicators={};states={}
    for rank,(name,strategy) in enumerate(portfolio.strategies.items()):
        grid=grids[rank]
        final=grid[-1] if np.isnat(end) else grid[np.searchsorted(grid,end,side='right')-1]
        assert final in strategy.account._pnl
        # Public output tables plus detached nine-frame result snapshot.
        result=strategy._backtest_result(())
        financial[name]={k:v.write_json() for k,v in result.frames.items()}
        financial[name]['account_pnl']=strategy.account.df_account_pnl().write_json()
        financial[name]['roundtrips']=strategy.account.df_roundtrip_trades().write_json()
        indicators[name]=strategy.indicator_values[strategy.contract_groups[0].name].index.tolist()
        prov=strategy.provenance.snapshot();prov.pop('captured_at');provenance[name]=prov
        trades=strategy.trades()
        if CASES[case][2]=='bounded':assert not trades
        else:
            assert len(trades)==len(grid)//64
            expected_net=(len(grid)//128)*80.-len(trades)*.015
            assert np.isclose(strategy.account.equity(final),10000.+expected_net)
            assert strategy.account.position(strategy.contract_groups[0],final)==0
        states[name]=dict(equity=strategy.account.equity(final),trade_count=len(trades),
                          final_timestamp=str(final),open_orders=len(strategy._current_orders))
    returns=portfolio.df_returns().write_json()
    output=dict(financial=financial,provenance=provenance,indicators=indicators,states=states,returns=returns,trace_sha256=trace_digest)
    encoded=json.dumps(output,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)
    scheduling=schedule_profile(case) if profile else None
    print(json.dumps(dict(case=case,source_sha256=expected,wall_seconds=elapsed,cpu_seconds=used_cpu,
        setup=setup,peak_rss_bytes=rss,heartbeat_count=len(trace),trace_sha256=trace_digest,output_sha256=sha(encoded),
        output=output,profile=relevant,scheduler_profile=scheduling,numpy=np.__version__,polars=pl.__version__)))


def campaign(args):
    import psutil
    out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
    plan=dict(cases=CASES,pairs=10,alternating=True,sequential=True,worker_seconds=60,worker_mib=512,
        campaign_seconds=300,python=sys.version,platform=platform.platform(),harness_sha256=sha(Path(__file__).read_bytes()),
        builds={v:json.loads((getattr(args,v)/'identity.json').read_text()) for v in ['before','after']})
    (out/'campaign.json').write_text(json.dumps(plan,indent=2)+'\n')
    rows=[];started=time.monotonic()
    for case in CASES:
        for pair in range(10):
            for variant in (['before','after'] if pair%2==0 else ['after','before']):
                path=getattr(args,variant).resolve();log=out/f'{case}-{pair:02}-{variant}.log'
                env=dict(os.environ,PYTHONPATH=str(path/'src'),POLARS_MAX_THREADS='1',OPENBLAS_NUM_THREADS='1')
                command=[sys.executable,str(Path(__file__).resolve()),'--worker',case,'--expected',plan['builds'][variant]['source_sha256']]
                launch=time.monotonic();peak=0
                with log.open('w') as stream:
                    process=subprocess.Popen(command,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,start_new_session=True)
                    try:
                        while process.poll() is None:
                            try:
                                parent=psutil.Process(process.pid)
                                peak=max(peak,parent.memory_info().rss+sum(p.memory_info().rss for p in parent.children(recursive=True)))
                            except psutil.NoSuchProcess:pass
                            if peak>512*1024**2 or time.monotonic()-launch>60 or time.monotonic()-started>300:
                                raise RuntimeError('declared resource ceiling')
                            time.sleep(.01)
                        assert process.returncode==0,log.read_text()[-6000:]
                    finally:
                        if process.poll() is None:process.kill();process.wait()
                row=json.loads(log.read_text().strip().splitlines()[-1]);row.update(variant=variant,pair=pair,sampled_peak_rss_bytes=peak)
                rows.append(row)
                # Full synthetic outputs live in raw worker logs; compact index avoids duplicating them.
                (out/'rows.json').write_text(json.dumps([{k:v for k,v in r.items() if k!='output'} for r in rows],indent=2)+'\n')
    summary={}
    for case in CASES:
        selected=[r for r in rows if r['case']==case]
        assert len({r['output_sha256'] for r in selected})==1,f'output mismatch: {case}'
        medians={v:{key:statistics.median(r[key] for r in selected if r['variant']==v) for key in ['wall_seconds','cpu_seconds','peak_rss_bytes']} for v in ['before','after']}
        setup={v:{key:statistics.median(r['setup'][key] for r in selected if r['variant']==v) for key in ['wall_seconds','cpu_seconds']} for v in ['before','after']}
        summary[case]=dict(medians=medians,setup=setup,improvement_percent={k:100*(1-medians['after'][k]/medians['before'][k]) for k in medians['before']},
                           output_sha256=selected[0]['output_sha256'],trace_sha256=selected[0]['trace_sha256'],heartbeats=selected[0]['heartbeat_count'])
    (out/'summary.json').write_text(json.dumps(dict(workers=len(rows),elapsed_seconds=time.monotonic()-started,cases=summary),indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--worker',choices=CASES);parser.add_argument('--expected');parser.add_argument('--profile',action='store_true')
    parser.add_argument('--before',type=Path);parser.add_argument('--after',type=Path);parser.add_argument('--output',type=Path)
    args=parser.parse_args();worker(args.worker,args.expected,args.profile) if args.worker else campaign(args)
