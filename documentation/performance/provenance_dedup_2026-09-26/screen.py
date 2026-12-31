"""Alternating fresh-process AAPL screen; verification is outside all timers."""
import functools
import hashlib
import io
import json
import os
import resource
import subprocess
import sys
import time
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = Path('/Users/jkm0607/Projects/gambit')


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, default=str) + '\n')


def worker(variant, output):
    sys.path.insert(0, str(REPO / 'examples/notebooks'))
    from build_example_strategy import build_example_strategy

    import gambit
    from gambit.backtest_result import _FRAME_NAMES

    assert Path(gambit.__file__).parent == ROOT / variant / 'gambit'
    output.mkdir()
    started = time.perf_counter()
    strategy = build_example_strategy()
    factory_seconds = time.perf_counter() - started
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
                    timings[name] = time.perf_counter() - before
            return measured

        setattr(strategy, name, wrap(method, name))
    started = time.perf_counter()
    result = strategy.run()
    run_seconds = time.perf_counter() - started
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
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
    write(output / 'result.json', dict(
        variant=variant, run_seconds=run_seconds, factory_seconds=factory_seconds,
        combined_seconds=factory_seconds + run_seconds, coarse_timings=timings,
        stages=stages, telemetry=telemetry, controls=controls, peak_rss_bytes=rss,
        provenance=result.provenance.snapshot(), final_pnl=result.pnl.tail(1).to_dicts(),
    ))


def parent():
    plan = json.loads((ROOT / 'plan.json').read_text())
    progress = []
    expected = None
    for pair in range(plan['pairs']):
        sequence = ('baseline', 'candidate') if pair % 2 == 0 else ('candidate', 'baseline')
        for variant in sequence:
            name = f'{pair:02d}-{variant}'
            env = os.environ.copy()
            env['PYTHONPATH'] = str(ROOT / variant)
            env['PYTHONDONTWRITEBYTECODE'] = '1'
            env['PYTHONHASHSEED'] = '0'
            with (ROOT / (name + '.log')).open('x') as log:
                proc = subprocess.run([sys.executable, str(Path(__file__)), 'worker', variant, str(ROOT / name)],
                                      cwd=REPO, env=env, stdout=log, stderr=subprocess.STDOUT,
                                      timeout=plan['timeout_seconds'])
            progress.append(dict(pair=pair, variant=variant, returncode=proc.returncode))
            write(ROOT / 'progress.json', progress)
            proc.check_returncode()
            record = json.loads((ROOT / name / 'result.json').read_text())
            control = {key: record[key] for key in ('controls', 'telemetry', 'provenance', 'final_pnl')}
            # Capture time differs by construction and is excluded from run identity.
            control['provenance'].pop('captured_at')
            if expected is None:
                expected = control
            assert control == expected, name
        print(f'pair {pair + 1}/{plan["pairs"]}: all frames, provenance, counters and P&L match', flush=True)
    write(ROOT / 'complete.json', dict(workers=len(progress), parity='all controls match', progress=progress))


if __name__ == '__main__':
    if len(sys.argv) == 1:
        parent()
    else:
        worker(sys.argv[2], Path(sys.argv[3]))
