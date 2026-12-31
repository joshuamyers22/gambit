"""Verify recorded frames and reconcile the flat stock portfolio outside timers."""
import hashlib
import json
import math
from pathlib import Path

import polars as pl
from polars.testing import assert_frame_equal

ROOT = Path(__file__).resolve().parent
REPO = Path('/Users/jkm0607/Projects/gambit')
identity = json.loads((ROOT / 'identity-before.json').read_text())
assert all(hashlib.sha256((REPO / k).read_bytes()).hexdigest() == v
           for k, v in identity.items())
base = ROOT / '01-baseline'
runs = sorted(p for p in ROOT.glob('[0-9][0-9]-*') if p.is_dir())
assert len(runs) == 8
count = 0
for run in runs:
    for frame in base.glob('*.arrow'):
        assert_frame_equal(pl.read_ipc(frame), pl.read_ipc(run / frame.name), check_exact=True)
        count += 1
assert count == 72
rows = pl.read_ipc(base / 'trades.arrow').to_dicts()
cash = -math.fsum(r['qty'] * r['price'] + r['fee'] + r['commission'] for r in rows)
record = json.loads((base / 'result.json').read_text())
pnl = record['final_pnl'][0]
assert len(rows) == 20 and math.fsum(r['qty'] for r in rows) == 0
assert abs(cash - pnl['net_pnl']) < 1e-8
assert abs(pnl['equity'] - record['configuration']['starting_equity'] - cash) < 1e-8
verification = dict(
    source_and_input_identities_unchanged=True, identity_file_count=len(identity),
    exact_frame_comparisons=count, workers=len(runs), trades=len(rows), terminal_position=0,
    reconciled_net_cash=cash, reported_net_pnl=pnl['net_pnl'], absolute_tolerance=1e-8,
    scope='Profiler transparency and flat-position cash reconciliation; not an independent strategy oracle or performance qualification.',
)
(ROOT / 'verification.json').write_text(json.dumps(verification, indent=2) + '\n')
print(json.dumps(verification, indent=2))
