import cProfile,json,os,pstats,sys
from pathlib import Path
root=Path(__file__).parent
candidate=Path(sys.argv[1])
name=sys.argv[2]
os.environ['PYTHONPATH']=str(candidate/'src')
sys.path[:0]=[str(candidate/'src'),str(candidate/'benchmarks')]
from controlled_replay import run_trial
from replay_contract import workload
profile=cProfile.Profile()
profile.enable()
trial=run_trial(root/name,workload('fifo-3y-sparse-v1'),session_id='parent-profile',diagnostic=dict(instrumentation='full',prefix_ticks=100000000))
profile.disable()
profile.dump_stats(str(root/(name+'.pstats')))
assert trial['status']=='ok',trial['failure_reason']
rows=[dict(file=k[0],line=k[1],function=k[2],calls=v[1],self_seconds=v[2],cumulative_seconds=v[3]) for k,v in pstats.Stats(profile).stats.items()]
rows.sort(key=lambda x:x['self_seconds'],reverse=True)
(root/(name+'-profile.json')).write_text(json.dumps(dict(scope='diagnostic supervisor cProfile; prefix timings excluded from full-volume gate',functions=rows),indent=2)+'\n')
print(json.dumps(dict(name=name,controls=trial['measurement']['controls'],memory_info=[r for r in rows if r['function']=='memory_info'],rss_poll_count=trial['supervisor'].get('rss_poll_count'))))
