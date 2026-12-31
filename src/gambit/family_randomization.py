"""QP-02: declared candidate families, synchronized nulls and Holm correction."""

from __future__ import annotations

import json
import math
import platform
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from importlib.metadata import version
from pathlib import Path
from typing import Any

import numpy as np

from gambit.randomization import (
    NULL_ID,
    STATISTIC_ID,
    RandomizationConfig,
    RandomizationData,
    _array_sha,
    _group_size,
    _json,
    _permutation,
    _sha,
    _time_array,
)
from gambit.research_workers import run_research_tasks

MAX_FAMILY_EVALUATIONS = 50000
METHOD = "holm-bonferroni-v1"
SELECTION_RULE = "max-observed-mean-net-return-then-lexical-candidate-id-v1"


def holm_adjusted_pvalues(pvalues: Mapping[str, float]) -> dict[str, float]:
    """Strong FWER adjustment if each true-null marginal p-value is valid.

    Arbitrary between-test dependence is allowed. Missing/nonfinite values are
    rejected; callers must declare the whole family, including failed members.
    """
    if not isinstance(pvalues, Mapping) or not 1 <= len(pvalues) <= 32:
        raise ValueError("declare between 1 and 32 p-values")
    for name, value in pvalues.items():
        if not isinstance(name, str) or not 0 < len(name) <= 128:
            raise ValueError("candidate IDs must be nonempty bounded strings")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1:
            raise ValueError("all declared p-values must be finite numbers in [0,1]")
    ordered = sorted(pvalues, key=lambda name: (pvalues[name], name))
    adjusted: dict[str, float] = {}
    running = 0.
    for rank, name in enumerate(ordered):
        running = max(running, min(1., (len(ordered)-rank) * pvalues[name]))
        adjusted[name] = running
    return {name: adjusted[name] for name in sorted(adjusted)}


@dataclass(frozen=True)
class StrategyFamilyCandidate:
    """One predeclared equal-asset lagged-sign return rule and turnover cost."""

    candidate_id: str
    lag: int = 1
    direction: int = 1
    cost_bps: float = 1.

    def __post_init__(self) -> None:
        if not isinstance(self.candidate_id, str) or not 0 < len(self.candidate_id) <= 128:
            raise ValueError("candidate_id must be a bounded nonempty string")
        if type(self.lag) is not int or not 1 <= self.lag <= 64:
            raise ValueError("lag must be an integer in [1,64]")
        if type(self.direction) is not int or self.direction not in (-1, 1):
            raise ValueError("direction must be -1 or 1")
        if (isinstance(self.cost_bps, bool) or not isinstance(self.cost_bps, (int, float))
                or not math.isfinite(self.cost_bps) or not 0 <= self.cost_bps <= 10000):
            raise ValueError("cost_bps must be finite and in [0,10000]")
        object.__setattr__(self, "cost_bps", float(self.cost_bps))

    @property
    def identity(self) -> dict[str, Any]:
        return {"strategy": "family-lagged-sign-return-v1", **asdict(self),
                "weights": "1/declared_asset_count", "block_reset": True, "terminal_liquidation": True}


@dataclass(frozen=True)
class FamilyResearchContext:
    """Caller-attested selection evidence and a separate untouched holdout.

    selection_evidence_sha256 can reference a P1.6 manifest stored alongside this
    artifact. The reference is retained, not proof that an external family is complete.
    No held-out values are accepted or read by the family runner.
    """

    selection_evidence_sha256: str
    heldout_id: str
    heldout_start: str

    def __post_init__(self) -> None:
        if not _digest_valid(self.selection_evidence_sha256):
            raise ValueError("selection_evidence_sha256 must be a SHA-256 identity")
        if not isinstance(self.heldout_id, str) or not 0 < len(self.heldout_id) <= 512:
            raise ValueError("heldout_id must be a bounded nonempty string")
        if not isinstance(self.heldout_start, str) or not 0 < len(self.heldout_start) <= 64:
            raise ValueError("heldout_start must be an explicit datetime string")
        time = _time_array(np.asarray(np.datetime64(self.heldout_start)), (), "heldout_start").item()
        object.__setattr__(self, "heldout_start", str(np.datetime64(time, "ns")))


def _digest_valid(value: Any) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _family_seed(master: int, input_sha256: str, trial_id: int) -> int:
    return int.from_bytes(bytes.fromhex(_sha(_json(["qp02-shared-path-v1", master, input_sha256, NULL_ID, trial_id])))[:8], "big")


def _candidate_statistic(data: RandomizationData, candidate: StrategyFamilyCandidate, path: np.ndarray) -> float:
    rows, assets = path.shape
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        positions = np.zeros_like(path)
        for start, stop in data._slices:
            if stop-start > candidate.lag:
                positions[start+candidate.lag:stop] = (
                    candidate.direction * np.sign(path[start:stop-candidate.lag])
                    * data._arrays["eligible"][start+candidate.lag:stop] / assets)
        previous = np.zeros_like(positions)
        previous[1:] = positions[:-1]
        starts = [start for start, _ in data._slices]
        ends = [stop-1 for _, stop in data._slices]
        previous[starts] = 0
        turnover = np.sum(np.abs(positions-previous), axis=1)
        turnover[ends] += np.sum(np.abs(positions[ends]), axis=1)
        net = np.sum(positions*path, axis=1) - turnover * (candidate.cost_bps/10000)
        value = float(np.mean(net))
    if not math.isfinite(value):
        raise ValueError("nonfinite candidate statistic")
    return value


@dataclass(frozen=True)
class FamilyCandidateOutcome:
    candidate_id: str
    status: str
    statistic: float | None = None
    error_type: str | None = None
    message: str | None = None


@dataclass(frozen=True)
class FamilyRandomizationTrial:
    trial_id: int
    seed: int
    status: str
    outcomes: tuple[FamilyCandidateOutcome, ...]
    permutation_sha256: str | None = None
    path_sha256: str | None = None


@dataclass(frozen=True)
class _FamilyTask:
    data: RandomizationData
    candidates: tuple[StrategyFamilyCandidate, ...]
    config: RandomizationConfig

    def __call__(self, trial_id: int) -> dict[str, Any]:
        if self.data.fingerprint() != self.data.input_sha256:
            raise ValueError("input identity changed before family trial")
        seed = _family_seed(self.config.seed, self.data.input_sha256, trial_id)
        indices = _permutation(self.data, trial_id, seed, self.config.trials is None)
        path = self.data._arrays["returns"][indices]
        outcomes = []
        for candidate in self.candidates:
            try:
                value = _candidate_statistic(self.data, candidate, path)
                outcomes.append(FamilyCandidateOutcome(candidate.candidate_id, "completed", value))
            except Exception as error:
                outcomes.append(FamilyCandidateOutcome(candidate.candidate_id, "failed", error_type=type(error).__name__[:128],
                                                        message=str(error)[:512]))
        if self.data.fingerprint() != self.data.input_sha256:
            raise ValueError("input identity changed during family trial")
        return {"outcomes": tuple(outcomes), "permutation_sha256": _array_sha(indices), "path_sha256": _array_sha(path)}


@dataclass(frozen=True)
class FamilyRandomizationResult:
    """Complete rectangular evidence; incomplete families supply no inference."""

    data: RandomizationData
    candidates: tuple[StrategyFamilyCandidate, ...]
    context: FamilyResearchContext
    config: RandomizationConfig
    trials: tuple[FamilyRandomizationTrial, ...]
    environment_json: str

    def __post_init__(self) -> None:
        _validate_design(self.data, self.candidates, self.context, self.config)
        count = _trial_count(self.data, self.config)
        if not isinstance(self.trials, tuple) or len(self.trials) != count:
            raise ValueError("must retain every observed/null family trial")
        ids = tuple(c.candidate_id for c in self.candidates)
        for index, trial in enumerate(self.trials):
            if (not isinstance(trial, FamilyRandomizationTrial) or type(trial.trial_id) is not int or trial.trial_id != index
                    or type(trial.seed) is not int or trial.seed != _family_seed(self.config.seed, self.data.input_sha256, index)):
                raise ValueError("family trial ID/seed mismatch")
            if trial.status not in ("completed", "failed", "cancelled", "not_run"):
                raise ValueError("invalid family trial status")
            if not isinstance(trial.outcomes, tuple) or tuple(o.candidate_id for o in trial.outcomes) != ids:
                raise ValueError("must retain each declared candidate in every trial")
            if trial.status == "completed":
                if not _digest_valid(trial.permutation_sha256) or not _digest_valid(trial.path_sha256):
                    raise ValueError("completed family trial needs path/permutation identities")
            elif trial.permutation_sha256 is not None or trial.path_sha256 is not None:
                raise ValueError("incomplete family trial cannot invent path identities")
            for outcome in trial.outcomes:
                allowed = ("completed", "failed") if trial.status == "completed" else (trial.status,)
                if outcome.status not in allowed:
                    raise ValueError("candidate/trial status mismatch")
                if outcome.status == "completed":
                    if (isinstance(outcome.statistic, bool) or not isinstance(outcome.statistic, (int, float))
                            or not math.isfinite(outcome.statistic) or outcome.error_type is not None or outcome.message is not None):
                        raise ValueError("completed candidate needs finite statistic without error")
                elif (outcome.statistic is not None or not isinstance(outcome.error_type, str)
                      or not 0 < len(outcome.error_type) <= 128 or not isinstance(outcome.message, str) or len(outcome.message) > 512):
                    raise ValueError("incomplete candidate needs bounded failure without invented statistic")
        if not isinstance(json.loads(self.environment_json), dict):
            raise ValueError("environment must be an object")
        _json(json.loads(self.environment_json))

    @property
    def summary(self) -> dict[str, Any]:
        complete = all(o.status == "completed" for t in self.trials for o in t.outcomes)
        observed = self.trials[0].outcomes
        selected = None
        if all(o.status == "completed" for o in observed):
            selected = min(observed, key=lambda o: (-o.statistic, o.candidate_id)).candidate_id  # type: ignore[operator]
        members: dict[str, Any] = {o.candidate_id: {"observed_statistic": o.statistic, "raw_p_value": None,
                                                "adjusted_p_value": None, "exceedances": None,
                                                "simultaneous_tail_bound_95": None} for o in observed}
        if complete:
            raw = {}
            count = len(self.trials)-1
            for index, item in enumerate(observed):
                exceedances = sum(t.outcomes[index].statistic >= item.statistic for t in self.trials[1:])  # type: ignore[operator]
                raw[item.candidate_id] = (1+exceedances)/(1+count)
                members[item.candidate_id].update(raw_p_value=raw[item.candidate_id], exceedances=exceedances)
                if self.config.trials is not None:
                    radius = math.sqrt(math.log(40*len(observed))/(2*count))
                    fraction = exceedances/count
                    members[item.candidate_id]["simultaneous_tail_bound_95"] = [max(0., fraction-radius), min(1., fraction+radius)]
            for name, adjusted in holm_adjusted_pvalues(raw).items():
                members[name]["adjusted_p_value"] = adjusted
        return {"status": "complete" if complete else "incomplete", "method": METHOD, "selected_candidate": selected,
                "null_trials_planned": len(self.trials)-1, "family_size": len(observed),
                "completed_evaluations": sum(o.status == "completed" for t in self.trials for o in t.outcomes),
                "selection_rule": SELECTION_RULE, "members": members}

    @property
    def design(self) -> dict[str, Any]:
        return {"input_sha256": self.data.input_sha256, "candidates": [c.identity for c in self.candidates],
                "context": asdict(self.context), "null": NULL_ID, "statistic": STATISTIC_ID, "alternative": "greater",
                "ties": "include", "method": METHOD, "selection_rule": SELECTION_RULE, "seed": self.config.seed,
                "mode": "exact" if self.config.trials is None else "monte_carlo_with_replacement",
                "null_trials": len(self.trials)-1, "seed_namespace": "qp02-shared-path-v1",
                "assumptions": "predeclared complete family; valid marginal block-exchangeability nulls; untouched heldout"}

    @property
    def design_sha256(self) -> str:
        return _sha(_json(self.design))

    @property
    def configuration_sha256(self) -> str:
        return _sha(_json(asdict(self.config)))

    @property
    def execution_sha256(self) -> str:
        return _sha(_json({"design": self.design_sha256, "configuration": self.configuration_sha256,
                           "environment": json.loads(self.environment_json)}))

    @property
    def results_sha256(self) -> str:
        return _sha(_json({"design": self.design, "trials": [asdict(t) for t in self.trials], "summary": self.summary}))

    def save(self, destination: str | Path) -> Path:
        from gambit.family_randomization_io import save_family_randomization
        return save_family_randomization(self, destination)

    @classmethod
    def load(cls, source: str | Path) -> FamilyRandomizationResult:
        from gambit.family_randomization_io import load_family_randomization
        return load_family_randomization(source)


def _trial_count(data: RandomizationData, config: RandomizationConfig) -> int:
    if config.trials is not None:
        return config.trials+1
    group = _group_size(data, config.max_trials+1)
    if group is None:
        raise ValueError("exact family permutation group exceeds max_trials")
    return group


def _validate_design(data: RandomizationData, candidates: tuple[StrategyFamilyCandidate, ...],
                     context: FamilyResearchContext, config: RandomizationConfig) -> None:
    if not isinstance(data, RandomizationData) or data.fingerprint() != data.input_sha256:
        raise ValueError("family input identity changed")
    if not isinstance(context, FamilyResearchContext) or not isinstance(config, RandomizationConfig):
        raise TypeError("family context/config have invalid types")
    if (not isinstance(candidates, tuple) or not 1 <= len(candidates) <= 32
            or any(not isinstance(c, StrategyFamilyCandidate) for c in candidates)):
        raise ValueError("declare between 1 and 32 owned candidates")
    ids = tuple(c.candidate_id for c in candidates)
    if ids != tuple(sorted(set(ids))):
        raise ValueError("candidate IDs must be unique and canonically ordered")
    if data.timestamps[-1] >= np.datetime64(context.heldout_start, "ns"):
        raise ValueError("family input overlaps untouched heldout boundary")
    count = _trial_count(data, config)
    if count > config.limits.max_tasks or count*len(candidates) > MAX_FAMILY_EVALUATIONS:
        raise ValueError("family trial/evaluation budget exceeded")


class StrategyFamilyRandomizationRunner:
    """Rerun a complete fixed family on each shared bounded null realization."""

    def __init__(self, data: RandomizationData, candidates: tuple[StrategyFamilyCandidate, ...],
                 context: FamilyResearchContext, config: RandomizationConfig | None = None) -> None:
        if not isinstance(candidates, tuple) or any(not isinstance(c, StrategyFamilyCandidate) for c in candidates):
            raise TypeError("candidates must be a declared tuple of StrategyFamilyCandidate")
        self.data, self.candidates, self.context = data, tuple(sorted(candidates, key=lambda c: c.candidate_id)), context
        self.config = config if config is not None else RandomizationConfig()
        _validate_design(self.data, self.candidates, self.context, self.config)

    def run(self, *, cancel_event: Any = None) -> FamilyRandomizationResult:
        data, candidates, config = self.data, self.candidates, self.config
        _validate_design(data, candidates, self.context, config)
        source_names = ("family_randomization.py", "randomization.py", "research_workers.py")
        implementation = {name: _sha(Path(__file__).with_name(name).read_bytes()) for name in source_names}
        count = _trial_count(data, config)
        per_worker = 2*data.nbytes + 8*data._arrays["returns"].nbytes + len(data.timestamps)*64 + 64*1024**2
        if min(config.workers, count)*per_worker > config.limits.memory_bytes:
            raise ValueError("family input/scratch/import allowance exceeds worker memory budget")
        outcomes = run_research_tasks(_FamilyTask(data, candidates, config), range(count), limits=config.limits,
                                      workers=config.workers, cancel_event=cancel_event)
        trials = []
        for outcome in outcomes:
            contents = outcome.value if outcome.status == "completed" else {
                "outcomes": tuple(FamilyCandidateOutcome(c.candidate_id, outcome.status, error_type=outcome.error_type,
                                                          message=outcome.message) for c in candidates)}
            trials.append(FamilyRandomizationTrial(outcome.index, _family_seed(config.seed, data.input_sha256, outcome.index),
                                                   outcome.status, **contents))
        if any(_sha(Path(__file__).with_name(name).read_bytes()) != digest for name, digest in implementation.items()):
            raise ValueError("family implementation changed during execution")
        environment = {"package": version("gambit-markets"), "python": platform.python_version(), "numpy": np.__version__,
                       "platform": platform.platform(), "rng": "PCG64", "start_method": "spawn", "source_sha256": implementation}
        return FamilyRandomizationResult(data, candidates, self.context, config, tuple(trials), _json(environment).decode())
