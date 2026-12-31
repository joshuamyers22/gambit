"""QP-01: one declared return strategy, permutation null and statistic.

This research-only diagnostic reruns its owned return rule and turnover costs.
It neither refits arbitrary strategies nor simulates the order/account engine.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import math
import platform
from dataclasses import asdict, dataclass, field
from importlib.metadata import version
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl

from gambit.research_workers import ResearchExecutionLimits, run_research_tasks

NULL_ID = "synchronized-within-block-return-row-permutation-v1"
STATISTIC_ID = "mean-net-simple-period-return-greater-v1"
MAX_INPUT_BYTES = 32 * 1024**2


def _json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _array_sha(array: np.ndarray) -> str:
    return _sha(_json({"dtype": array.dtype.str, "shape": array.shape}) + array.tobytes(order="C"))


def _time_array(value: Any, shape: tuple[int, ...], name: str) -> np.ndarray:
    array = np.asarray(value)
    if array.shape != shape or array.dtype.kind != "M":
        raise TypeError(f"{name} must be a datetime64 array of shape {shape}")
    normalized = array.astype("datetime64[ns]")
    if np.isnat(normalized).any() or not np.array_equal(normalized.astype(array.dtype), array):
        raise ValueError(f"{name} must be non-NaT and exactly representable in nanoseconds")
    return normalized.view("i8").copy()


class RandomizationData:
    """Owned time grid, return matrix and explicit availability/eligibility.

    A timestamp closes a return interval; the first interval of each block is
    flat. Returns used for the following interval must be available at that close.
    Blocks and their constant eligibility must be declared by the block's first
    close. Callers must justify their exogeneity and exchangeability assumptions.
    """

    __slots__ = ("_arrays", "_symbols", "_blocks", "_source_id", "_slices", "_input_sha256")

    def __init__(self, timestamps: Any, returns: Any, *, symbols: tuple[str, ...], blocks: tuple[str, ...],
                 eligible: Any, return_available_at: Any, eligibility_available_at: Any,
                 block_available_at: Any, source_id: str) -> None:
        raw = np.asarray(returns)
        if raw.ndim != 2 or raw.dtype.kind not in "iuf" or min(raw.shape) < 1:
            raise ValueError("returns must be a nonempty real numeric (rows,assets) matrix")
        rows, assets = raw.shape
        if rows > 100000 or assets > 128 or rows * assets * 25 + rows * 20 > MAX_INPUT_BYTES:
            raise ValueError("randomization input shape/owned-byte limit exceeded")
        if (not isinstance(symbols, tuple) or len(symbols) != assets or len(set(symbols)) != assets
                or not all(isinstance(s, str) and 0 < len(s) <= 128 for s in symbols)):
            raise ValueError("symbols must be unique nonempty strings matching assets")
        if (not isinstance(blocks, tuple) or len(blocks) != rows
                or not all(isinstance(s, str) and 0 < len(s) <= 128 for s in blocks)):
            raise ValueError("blocks must contain one nonempty string per row")
        if not isinstance(source_id, str) or not 0 < len(source_id) <= 512:
            raise ValueError("source_id must be a nonempty string of at most 512 characters")
        times = _time_array(timestamps, (rows,), "timestamps")
        if np.any(times[1:] <= times[:-1]):
            raise ValueError("timestamps must be strictly increasing and unique")
        mask = np.asarray(eligible)
        if mask.dtype.kind != "b" or mask.shape != raw.shape:
            raise TypeError("eligible must be a boolean matrix matching returns")
        values = np.array(raw, dtype="<f8", order="C", copy=True)
        if not np.all(np.isfinite(values)) or np.any(values[mask] < -1):
            raise ValueError("returns must be finite and eligible simple returns cannot be below -1")
        published = _time_array(return_available_at, raw.shape, "return_available_at")
        mask_published = _time_array(eligibility_available_at, raw.shape, "eligibility_available_at")
        block_published = _time_array(block_available_at, (rows,), "block_available_at")
        if np.any(published != times[:, None]):
            raise ValueError("returns must be available exactly at their declared interval closes")
        codes = np.zeros(rows, dtype="<i4")
        slices: list[tuple[int, int]] = []
        seen: set[str] = set()
        start = 0
        for stop in range(1, rows + 1):
            if stop != rows and blocks[stop] == blocks[start]:
                continue
            label = blocks[start]
            if label in seen:
                raise ValueError("each block label must occupy one contiguous interval")
            seen.add(label)
            if not np.all(mask[start:stop] == mask[start]):
                raise ValueError("eligibility must be constant within each exchangeable block")
            if (np.any(mask_published[start:stop] > times[start])
                    or np.any(block_published[start:stop] > times[start])):
                raise ValueError("block and eligibility must be available by block start")
            codes[start:stop] = len(slices)
            slices.append((start, stop))
            start = stop
        self._arrays = {"timestamps": times, "returns": values, "eligible": mask.copy(),
                        "return_available_at": published, "eligibility_available_at": mask_published,
                        "block_available_at": block_published, "block_codes": codes}
        for array in self._arrays.values():
            array.flags.writeable = False
        self._symbols, self._blocks, self._source_id = symbols, blocks, source_id
        self._slices = tuple(slices)
        self._input_sha256 = self.fingerprint()

    @property
    def input_sha256(self) -> str:
        return self._input_sha256

    @property
    def symbols(self) -> tuple[str, ...]:
        return self._symbols

    @property
    def blocks(self) -> tuple[str, ...]:
        return self._blocks

    @property
    def source_id(self) -> str:
        return self._source_id

    @property
    def returns(self) -> np.ndarray:
        return self._arrays["returns"].copy()

    @property
    def timestamps(self) -> np.ndarray:
        return self._arrays["timestamps"].view("datetime64[ns]").copy()

    @property
    def nbytes(self) -> int:
        return sum(a.nbytes for a in self._arrays.values())

    def fingerprint(self) -> str:
        return _sha(_json({"symbols": self.symbols, "blocks": self.blocks, "source_id": self.source_id,
                           "arrays": {name: _array_sha(a) for name, a in self._arrays.items()}}))


@dataclass(frozen=True)
class LaggedSignReturnStrategy:
    """Owned equal-asset-weight lagged-sign rule with block resets and liquidation."""

    cost_bps: float = 1.0

    def __post_init__(self) -> None:
        if (isinstance(self.cost_bps, bool) or not isinstance(self.cost_bps, (int, float))
                or not math.isfinite(self.cost_bps) or not 0 <= self.cost_bps <= 10000):
            raise ValueError("cost_bps must be finite and in [0,10000]")
        object.__setattr__(self, "cost_bps", float(self.cost_bps))

    @property
    def identity(self) -> dict[str, Any]:
        return {"strategy": "lagged-sign-return-v1", "cost_bps": self.cost_bps,
                "weights": "1/declared_asset_count", "first_row": "flat", "terminal_liquidation": True}

    def evaluate(self, data: RandomizationData) -> pl.DataFrame:
        """Detached observed per-period evidence; no order-engine execution claim."""
        if not isinstance(data, RandomizationData) or data.fingerprint() != data.input_sha256:
            raise ValueError("RandomizationData identity changed")
        trace = _evaluate(data, self, data._arrays["returns"])
        return pl.DataFrame({"timestamp": data.timestamps, **trace})


def _evaluate(data: RandomizationData, strategy: LaggedSignReturnStrategy, returns: np.ndarray) -> dict[str, np.ndarray]:
    rows, assets = returns.shape
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        positions = np.zeros_like(returns)
        positions[1:] = np.sign(returns[:-1]) * data._arrays["eligible"][1:] / assets
        starts = [start for start, _ in data._slices]
        ends = [stop - 1 for _, stop in data._slices]
        positions[starts] = 0
        previous = np.zeros_like(positions)
        previous[1:] = positions[:-1]
        previous[starts] = 0
        turnover = np.sum(np.abs(positions - previous), axis=1)
        turnover[ends] += np.sum(np.abs(positions[ends]), axis=1)
        gross = np.sum(positions * returns, axis=1)
        cost = turnover * (strategy.cost_bps / 10000)
        net = gross - cost
    if not np.all(np.isfinite(net)):
        raise ValueError("nonfinite return-strategy arithmetic")
    return {"gross_return": gross, "turnover": turnover, "cost": cost, "net_return": net}


@dataclass(frozen=True)
class RandomizationConfig:
    """trials=None enumerates the full group; otherwise draw that many nulls."""

    trials: int | None = 999
    seed: int = 0
    workers: int = 1
    max_trials: int = 10000
    limits: ResearchExecutionLimits = field(default_factory=ResearchExecutionLimits)

    def __post_init__(self) -> None:
        if type(self.max_trials) is not int or not 1 <= self.max_trials <= 10000:
            raise ValueError("max_trials must be in [1,10000]")
        if self.trials is not None and (type(self.trials) is not int or not 1 <= self.trials <= self.max_trials):
            raise ValueError("trials must be None or an integer in [1,max_trials]")
        if type(self.seed) is not int or not 0 <= self.seed < 2**64:
            raise ValueError("seed must be an integer in the uint64 range")
        if type(self.workers) is not int or not 1 <= self.workers <= 64:
            raise ValueError("workers must be an integer in [1,64]")
        if not isinstance(self.limits, ResearchExecutionLimits):
            raise TypeError("limits must be ResearchExecutionLimits")


def _seed(master: int, data_sha: str, strategy_sha: str, trial_id: int) -> int:
    return int.from_bytes(hashlib.sha256(_json([master, data_sha, strategy_sha, NULL_ID, trial_id])).digest()[:8], "big")


def _group_size(data: RandomizationData, bound: int) -> int | None:
    size = 1
    for start, stop in data._slices:
        for factor in range(2, stop - start + 1):
            size *= factor
            if size > bound:
                return None
    return size


def _permutation(data: RandomizationData, trial_id: int, seed: int, exact: bool) -> np.ndarray:
    indices: np.ndarray = np.arange(len(data._arrays["timestamps"]), dtype="<i8")
    if trial_id == 0:
        return indices
    if not exact:
        rng = np.random.Generator(np.random.PCG64(seed))
        for start, stop in data._slices:
            indices[start:stop] = rng.permutation(np.arange(start, stop))
        return indices
    # Mixed-radix index over lexicographic block permutations. Identity is index
    # zero; repeated return values retain distinct group elements/multiplicity.
    rank = trial_id
    for start, stop in reversed(data._slices):
        radix = math.factorial(stop - start)
        local = rank % radix
        rank //= radix
        indices[start:stop] = next(itertools.islice(itertools.permutations(range(start, stop)), local, None))
    return indices


@dataclass(frozen=True)
class RandomizationTrial:
    trial_id: int
    seed: int
    status: str
    statistic: float | None = None
    permutation_sha256: str | None = None
    path_sha256: str | None = None
    error_type: str | None = None
    message: str | None = None


@dataclass(frozen=True)
class _TrialFunction:
    data: RandomizationData
    strategy: LaggedSignReturnStrategy
    config: RandomizationConfig

    def __call__(self, trial_id: int) -> dict[str, Any]:
        strategy_sha = _sha(_json(self.strategy.identity))
        seed = _seed(self.config.seed, self.data.input_sha256, strategy_sha, trial_id)
        if self.data.fingerprint() != self.data.input_sha256:
            raise ValueError("input identity changed before trial")
        indices = _permutation(self.data, trial_id, seed, self.config.trials is None)
        path = self.data._arrays["returns"][indices]
        trace = _evaluate(self.data, self.strategy, path)
        with np.errstate(over="raise", invalid="raise"):
            statistic = float(np.mean(trace["net_return"]))
        if not math.isfinite(statistic):
            raise ValueError("statistic must be finite")
        if self.data.fingerprint() != self.data.input_sha256:
            raise ValueError("input identity changed during trial")
        return {"statistic": statistic, "permutation_sha256": _array_sha(indices), "path_sha256": _array_sha(path)}


@dataclass(frozen=True)
class RandomizationResult:
    """Complete planned-trial inventory; incomplete runs have no p-value."""

    data: RandomizationData
    strategy: LaggedSignReturnStrategy
    config: RandomizationConfig
    trials: tuple[RandomizationTrial, ...]
    environment_json: str

    def __post_init__(self) -> None:
        if self.data.fingerprint() != self.data.input_sha256:
            raise ValueError("result input identity changed")
        expected = self.config.trials
        if expected is None:
            size = _group_size(self.data, self.config.max_trials + 1)
            if size is None:
                raise ValueError("exact group exceeds max_trials")
            expected = size - 1
        if len(self.trials) != expected + 1:
            raise ValueError("result must inventory observed and every planned null trial")
        strategy_sha = _sha(_json(self.strategy.identity))
        for index, trial in enumerate(self.trials):
            if (type(trial.trial_id) is not int or type(trial.seed) is not int or trial.trial_id != index
                    or trial.seed != _seed(self.config.seed, self.data.input_sha256, strategy_sha, index)):
                raise ValueError("trial ID/seed does not match declared design")
            if trial.status not in ("completed", "failed", "cancelled", "not_run"):
                raise ValueError("invalid trial status")
            if trial.status == "completed":
                if (not isinstance(trial.statistic, (float, int)) or isinstance(trial.statistic, bool)
                        or not math.isfinite(trial.statistic) or trial.error_type is not None or trial.message is not None):
                    raise ValueError("completed trial needs a finite statistic and no failure")
                for digest in (trial.permutation_sha256, trial.path_sha256):
                    if not isinstance(digest, str) or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
                        raise ValueError("completed trial needs transformation/path SHA-256 identities")
            elif (trial.statistic is not None or trial.permutation_sha256 is not None or trial.path_sha256 is not None
                  or not isinstance(trial.error_type, str) or not 0 < len(trial.error_type) <= 128
                  or not isinstance(trial.message, str) or len(trial.message) > 512):
                raise ValueError("incomplete trial needs a bounded failure without invented outputs")
        environment = json.loads(self.environment_json)
        if not isinstance(environment, dict):
            raise ValueError("environment must be an object")
        _json(environment)

    @property
    def summary(self) -> dict[str, Any]:
        complete = all(t.status == "completed" for t in self.trials)
        count = len(self.trials) - 1
        result: dict[str, Any] = {"status": "complete" if complete else "incomplete", "null_trials_planned": count,
                                  "completed": sum(t.status == "completed" for t in self.trials),
                                  "p_value": None, "exceedances": None, "tail_probability_bound_95": None}
        if complete:
            observed = self.trials[0].statistic
            exceedances = sum(t.statistic >= observed for t in self.trials[1:])  # type: ignore[operator]
            result.update(p_value=(1 + exceedances) / (1 + count), exceedances=exceedances)
            if self.config.trials is not None:
                fraction = exceedances / count
                radius = math.sqrt(math.log(40) / (2 * count))
                result["tail_probability_bound_95"] = [max(0., fraction-radius), min(1., fraction+radius)]
        return result

    @property
    def design(self) -> dict[str, Any]:
        return {"input_sha256": self.data.input_sha256, "strategy": self.strategy.identity,
                "null": NULL_ID, "statistic": STATISTIC_ID, "alternative": "greater", "ties": "include",
                "mode": "exact" if self.config.trials is None else "monte_carlo_with_replacement",
                "seed": self.config.seed, "null_trials": len(self.trials)-1,
                "assumptions": "predeclared blocks/eligibility; within-block return-row exchangeability; synchronized assets"}

    @property
    def design_sha256(self) -> str:
        return _sha(_json(self.design))

    @property
    def results_sha256(self) -> str:
        return _sha(_json({"design": self.design, "trials": [asdict(t) for t in self.trials], "summary": self.summary}))

    @property
    def configuration_sha256(self) -> str:
        return _sha(_json(asdict(self.config)))

    @property
    def execution_sha256(self) -> str:
        """Declared execution identity, distinct from count/worker-independent seeds."""
        return _sha(_json({"design_sha256": self.design_sha256, "configuration_sha256": self.configuration_sha256,
                           "environment": json.loads(self.environment_json)}))

    def save(self, destination: str | Path) -> Path:
        from gambit.randomization_io import save_randomization_result
        return save_randomization_result(self, destination)

    @classmethod
    def load(cls, source: str | Path) -> RandomizationResult:
        from gambit.randomization_io import load_randomization_result
        return load_randomization_result(source)


class StrategyRandomizationRunner:
    """Run the single owned QP-01 design with bounded deterministic workers."""

    def __init__(self, data: RandomizationData, strategy: LaggedSignReturnStrategy,
                 config: RandomizationConfig | None = None) -> None:
        if not isinstance(data, RandomizationData) or not isinstance(strategy, LaggedSignReturnStrategy):
            raise TypeError("runner requires RandomizationData and LaggedSignReturnStrategy")
        if config is not None and not isinstance(config, RandomizationConfig):
            raise TypeError("config must be RandomizationConfig")
        self.data, self.strategy, self.config = data, strategy, config or RandomizationConfig()

    def run(self, *, cancel_event: Any = None) -> RandomizationResult:
        config, data = self.config, self.data
        implementation = {name: _sha(Path(__file__).with_name(name).read_bytes())
                          for name in ("randomization.py", "research_workers.py")}
        if data.fingerprint() != data.input_sha256:
            raise ValueError("input identity changed before scheduling")
        count = config.trials
        if count is None:
            group = _group_size(data, config.max_trials + 1)
            if group is None:
                raise ValueError("exact permutation group exceeds max_trials; use Monte Carlo")
            count = group - 1
        if count + 1 > config.limits.max_tasks:
            raise ValueError("planned trial inventory exceeds max_tasks")
        per_worker = 2*data.nbytes + 6*data._arrays["returns"].nbytes + len(data.timestamps)*64 + 64*1024**2
        if min(config.workers, count+1) * per_worker > config.limits.memory_bytes:
            raise ValueError("owned input/scratch/import allowance exceeds configured worker memory budget")
        outcomes = run_research_tasks(_TrialFunction(data, self.strategy, config), range(count+1),
                                      limits=config.limits, workers=config.workers, cancel_event=cancel_event)
        strategy_sha = _sha(_json(self.strategy.identity))
        trials = tuple(RandomizationTrial(o.index, _seed(config.seed, data.input_sha256, strategy_sha, o.index),
                                          o.status, **(o.value if o.status == "completed" else
                                                       {"error_type": o.error_type, "message": o.message})) for o in outcomes)
        if data.fingerprint() != data.input_sha256:
            raise ValueError("input identity changed during scheduling")
        if any(_sha(Path(__file__).with_name(name).read_bytes()) != digest for name, digest in implementation.items()):
            raise ValueError("research implementation changed during scheduling")
        environment = {"package": version("gambit-markets"), "numpy": np.__version__, "python": platform.python_version(),
                       "platform": platform.platform(), "rng": "PCG64", "start_method": "spawn",
                       "source_sha256": implementation}
        return RandomizationResult(data, self.strategy, config, trials, _json(environment).decode())
