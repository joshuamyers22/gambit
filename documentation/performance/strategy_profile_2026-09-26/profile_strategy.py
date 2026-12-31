"""Profile the existing notebook strategy in isolated, bounded workers."""
import cProfile
import functools
import hashlib
import io
import json
import logging
import platform
import pstats
import resource
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = Path('/Users/jkm0607/Projects/gambit')
sys.path.insert(0, str(REPO / 'examples/notebooks'))
from build_example_strategy import build_example_strategy  # noqa: E402

from gambit.backtest_result import _FRAME_NAMES  # noqa: E402


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, default=str) + '\n')


def worker(mode, output):
    output.mkdir(exist_ok=False)
    # Keep the example's configured log flags. Record the logger's effective level.
    level = logging.getLogger('gambit').getEffectiveLevel()
    started = time.perf_counter()
    strategy = build_example_strategy()
    prepared = time.perf_counter()
    timings = {}
    for name in ('capture_execution_provenance', '_backtest_result'):
        method = getattr(strategy, name)

        def wrap(method, name):
            @functools.wraps(method)
            def measured(*args, **kwargs):
                before = time.perf_counter()
                try:
                    return method(*args, **kwargs)
                finally:
                    timings[name] = timings.get(name, 0.0) + time.perf_counter() - before
            return measured

        setattr(strategy, name, wrap(method, name))
    profile = cProfile.Profile() if mode == 'profile' else None
    cpu_before = time.process_time()
    before = time.perf_counter()
    if profile:
        profile.enable()
    result = strategy.run()
    if profile:
        profile.disable()
    elapsed = time.perf_counter() - before
    cpu_seconds = time.process_time() - cpu_before
    controls = {}
    for name in _FRAME_NAMES:
        frame = getattr(result, name)
        buffer = io.BytesIO()
        frame.write_ipc(buffer)
        data = buffer.getvalue()
        (output / (name + '.arrow')).write_bytes(data)
        controls[name] = dict(sha256=hashlib.sha256(data).hexdigest(), shape=frame.shape,
                              schema={k: str(v) for k, v in frame.schema.items()})
    telemetry = asdict(result.telemetry)
    stages = telemetry.pop('stages')
    final_pnl = result.pnl.tail(1).to_dicts()
    record = dict(status='ok', mode=mode, factory_seconds=prepared-started, run_seconds=elapsed,
                  run_cpu_seconds=cpu_seconds, stages=stages, coarse_timings=timings,
                  run_unattributed_seconds=elapsed - sum(s['elapsed_seconds'] for s in stages) - sum(timings.values()),
                  telemetry=telemetry, controls=controls, final_pnl=final_pnl,
                  starting_equity=strategy.account.starting_equity if hasattr(strategy.account, 'starting_equity') else 1e6,
                  timestamps=dict(count=len(strategy.timestamps), first=str(strategy.timestamps[0]), last=str(strategy.timestamps[-1])),
                  configuration=asdict(result.provenance.configuration),
                  logger_effective_level=level, peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  environment=dict(python=platform.python_version(), platform=platform.platform()),
                  limitations='Example input; profiled times perturbed; imports and output verification excluded from run timer.')
    if profile:
        profile.dump_stats(str(output / 'run.pstats'))
        stats = pstats.Stats(profile)
        rows = [dict(file=k[0], line=k[1], function=k[2], primitive_calls=v[0], calls=v[1],
                     self_seconds=v[2], cumulative_seconds=v[3],
                     callers=[dict(file=c[0], line=c[1], function=c[2], stats=values)
                              for c, values in v[4].items()]) for k, v in stats.stats.items()]
        rows.sort(key=lambda r: r['self_seconds'], reverse=True)
        write(output / 'profile.json', dict(total_seconds=stats.total_tt, functions=rows))
        with (output / 'profile.txt').open('w') as stream:
            pstats.Stats(profile, stream=stream).sort_stats('cumulative').print_stats(50)
    write(output / 'result.json', record)


def parent():
    plan = json.loads((ROOT / 'plan.json').read_text())
    controls = telemetry = None
    progress = []
    for i, mode in enumerate(plan['sequence']):
        out = ROOT / f'{i+1:02d}-{mode}'
        with (ROOT / (out.name + '.log')).open('x') as log:
            command = [sys.executable, str(Path(__file__)), 'worker', mode, str(out)]
            started = time.monotonic()
            result = subprocess.run(command, cwd=REPO, stdout=log, stderr=subprocess.STDOUT,
                                    timeout=plan['timeout_seconds_per_worker'])
        progress.append(dict(directory=out.name, returncode=result.returncode, worker_seconds=time.monotonic()-started))
        write(ROOT / 'progress.json', progress)
        result.check_returncode()
        record = json.loads((out / 'result.json').read_text())
        if controls is None:
            controls, telemetry = record['controls'], record['telemetry']
        assert controls == record['controls'] and telemetry == record['telemetry']
        print(json.dumps(dict(directory=out.name, run_seconds=record['run_seconds'],
                              factory_seconds=record['factory_seconds'], stages=record['stages'],
                              coarse_timings=record['coarse_timings'], telemetry=record['telemetry'])), flush=True)
    write(ROOT / 'complete.json', dict(status='all_result_frames_and_counts_match', workers=progress))


if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'worker':
        worker(sys.argv[2], Path(sys.argv[3]))
    else:
        parent()
