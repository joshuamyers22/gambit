"""Import the extracted wheel and exercise admission/rollback with locked dependencies."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

SMOKE = '''import sys
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,sys.argv[1])
import gambit
import numpy as np
assert Path(gambit.__file__).is_relative_to(Path(sys.argv[1]))
from gambit.account import Account
from gambit.pq_types import Contract,ContractGroup,MarketOrder,Trade
group=ContractGroup.get("wheel-undo")
a,b=[Contract.create(s,group) for s in ["WHEEL-A","WHEEL-B"]]
ts=np.array(["2026-01-05T09:30","2026-01-05T09:31"],dtype="datetime64[ns]")
def fill(c,t): return Trade(c,MarketOrder(contract=c,timestamp=t,qty=1),t,1,100.)
account=Account([group],ts,lambda *_:110.,SimpleNamespace(),starting_equity=1000.)
account.add_trades([fill(a,ts[0]),fill(b,ts[0])])
assert account.equity(ts[0])==1020.
def fail(*_): raise MemoryError("wheel rollback")
account.symbol_pnls[b.symbol]._price_function=fail
try: account.add_trades([fill(a,ts[1]),fill(b,ts[1])])
except MemoryError: pass
else: raise AssertionError("fault was not reached")
assert account.trade_count==2 and account.position(group,ts[0])==2
assert account.equity(ts[0])==1020. and account._trade_journal is None
print("wheel import, admission and cross-symbol rollback passed")
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[3])
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    wheel, = (args.repo / "dist").glob("*.whl")
    with tempfile.TemporaryDirectory(prefix="gambit-sp02-wheel-") as directory:
        with zipfile.ZipFile(wheel) as archive:
            for name in ["account", "contract_pnl", "account_rollback"]:
                assert archive.read(f"gambit/{name}.py") == (args.repo / f"src/gambit/{name}.py").read_bytes()
            archive.extractall(directory)
        result = subprocess.run([sys.executable, "-I", "-c", SMOKE, directory], cwd=directory,
                                capture_output=True, text=True)
        assert result.returncode == 0, result.stdout + result.stderr
        evidence = dict(status="passed", wheel=wheel.name, sha256=hashlib.sha256(wheel.read_bytes()).hexdigest(),
                        stdout=result.stdout, scope="extracted wheel in isolated Python; locked environment dependencies; no clean dependency installation")
        (args.evidence / "wheel-smoke.json").write_text(json.dumps(evidence, indent=2) + "\n")
        print(result.stdout.strip())


if __name__ == "__main__":
    main()
