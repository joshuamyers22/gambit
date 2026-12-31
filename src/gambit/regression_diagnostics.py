"""QP-03: explicit point-in-time inputs and descriptive pooled regression evidence."""

from __future__ import annotations

import hashlib
import json
import math
import platform
from dataclasses import asdict, dataclass, field
from importlib.metadata import version
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping

import numpy as np
import polars as pl

from gambit.configuration import _git_commit, fingerprint_polars_frame

MAX_ROWS = 20000
MAX_TABLE_BYTES = 64*1024**2
TABLE_NAMES = ("coefficients", "observations", "features", "correlations", "bins")


def _json(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _time(value: Any) -> np.datetime64:
    raw = np.asarray(np.datetime64(value) if isinstance(value, str) else value)
    if raw.shape != () or raw.dtype.kind != "M":
        raise ValueError("cutoff must be an explicit datetime64 or datetime string")
    normalized = raw.astype("datetime64[ns]")
    if np.isnat(normalized) or normalized.astype(raw.dtype) != raw:
        raise ValueError("cutoff must be non-NaT and exactly representable in nanoseconds")
    return normalized[()]


@dataclass(frozen=True)
class RegressionDiagnosticSchema:
    """Explicit numeric features and separate forward-label/publication columns."""

    features: tuple[str, ...]
    feature_available_at: tuple[str, ...]
    feature_units: tuple[str, ...]
    label_unit: str
    timestamp: str = "timestamp"
    symbol: str = "symbol"
    row_id: str = "row_id"
    label: str = "label"
    label_end: str = "label_end"
    label_available_at: str = "label_available_at"
    clock: str = "UTC"

    def __post_init__(self) -> None:
        if self.clock != "UTC":
            raise ValueError("diagnostic timestamps must declare the UTC clock")
        if (not isinstance(self.features, tuple) or not 1 <= len(self.features) <= 32
                or not isinstance(self.feature_available_at, tuple) or len(self.feature_available_at) != len(self.features)):
            raise ValueError("declare 1–32 features and one publication column per feature")
        if (not isinstance(self.feature_units, tuple) or len(self.feature_units) != len(self.features)
                or any(not isinstance(unit, str) or not 0 < len(unit) <= 128 for unit in (*self.feature_units, self.label_unit))):
            raise ValueError("declare explicit bounded feature and label units")
        if "intercept" in self.features:
            raise ValueError("intercept is reserved for the explicit constant term")
        metadata = (self.timestamp, self.symbol, self.row_id, self.label, self.label_end, self.label_available_at)
        if any(not isinstance(n, str) or not 0 < len(n) <= 128 for n in (*metadata, *self.features, *self.feature_available_at)):
            raise ValueError("column names must be bounded nonempty strings")
        if len(set((*metadata, *self.features))) != len(metadata)+len(self.features):
            raise ValueError("feature and metadata columns must be distinct")
        if set(self.feature_available_at).intersection((*self.features, self.label, self.label_end, self.label_available_at)):
            raise ValueError("feature publication columns cannot be feature or forward-label columns")

    @property
    def columns(self) -> tuple[str, ...]:
        return tuple(dict.fromkeys((self.timestamp, self.symbol, self.row_id, self.label, self.label_end,
                                    self.label_available_at, *self.features, *self.feature_available_at)))


class RegressionDiagnosticData:
    """Owned UTC-naive snapshot; labels never enter feature-only access."""

    __slots__ = ("_frame", "schema", "source_id", "label_id", "_input_sha256")

    def __init__(self, frame: pl.DataFrame, schema: RegressionDiagnosticSchema, *, source_id: str, label_id: str) -> None:
        if not isinstance(frame, pl.DataFrame) or not isinstance(schema, RegressionDiagnosticSchema):
            raise TypeError("require a Polars DataFrame and RegressionDiagnosticSchema")
        if not 1 <= frame.height <= MAX_ROWS or frame.estimated_size() > MAX_TABLE_BYTES:
            raise ValueError("regression input row/byte budget exceeded")
        if any(not isinstance(value, str) or not 0 < len(value) <= 512 for value in (source_id, label_id)):
            raise ValueError("source_id and label_id must be bounded nonempty strings")
        if not set(schema.columns).issubset(frame.columns):
            raise ValueError("regression input is missing declared columns")
        owned = frame.select(schema.columns).clone()
        times = tuple(dict.fromkeys((schema.timestamp, schema.label_end, schema.label_available_at, *schema.feature_available_at)))
        for name in times:
            if not isinstance(owned.schema[name], pl.Datetime) or owned.schema[name].time_zone is not None:
                raise TypeError(f"{name} must be an explicit timezone-free Polars Datetime")
            raw = owned[name].to_numpy()
            normalized = raw.astype("datetime64[ns]")
            if np.isnat(normalized).any() or not np.array_equal(normalized.astype(raw.dtype), raw):
                raise ValueError(f"{name} has NaT or nonrepresentable timestamps")
            owned = owned.with_columns(pl.col(name).cast(pl.Datetime("ns")))
        for name in (schema.row_id, schema.symbol):
            if owned.schema[name] != pl.String or owned[name].null_count():
                raise TypeError(f"{name} must contain nonnull strings")
            lengths = owned[name].str.len_chars()
            if lengths.min() < 1 or lengths.max() > 128:
                raise ValueError(f"{name} must contain bounded nonempty identities")
        if owned[schema.row_id].n_unique() != owned.height:
            raise ValueError("row IDs must be unique")
        if owned.select(pl.struct([schema.timestamp, schema.symbol]).is_duplicated().any()).item():
            raise ValueError("require one row per timestamp and symbol")
        for name in (*schema.features, schema.label):
            dtype = owned.schema[name]
            if not (dtype.is_integer() or dtype.is_float() or dtype == pl.Null):
                raise TypeError(f"{name} must be real numeric, not boolean/object/category")
            owned = owned.with_columns(pl.col(name).cast(pl.Float64))
        if owned.select((pl.col(schema.label_end) <= pl.col(schema.timestamp)).any()).item():
            raise ValueError("forward-label horizon must end after the feature observation")
        if owned.select((pl.col(schema.label_available_at) < pl.col(schema.label_end)).any()).item():
            raise ValueError("label publication cannot precede its horizon end")
        for name in schema.feature_available_at:
            if owned.select((pl.col(name) > pl.col(schema.timestamp)).any()).item():
                raise ValueError("feature publication after its observation would leak future information")
        self._frame = owned.sort(schema.timestamp, schema.symbol, schema.row_id)
        self.schema, self.source_id, self.label_id = schema, source_id, label_id
        self._input_sha256 = self.fingerprint()

    def fingerprint(self) -> str:
        return _sha(_json({"schema": asdict(self.schema), "source_id": self.source_id, "label_id": self.label_id,
                           "frame": fingerprint_polars_frame(self._frame)}))

    @property
    def input_sha256(self) -> str:
        return self._input_sha256

    def diagnostic_frame(self) -> pl.DataFrame:
        """Detached retrospective input snapshot, explicitly including forward labels."""
        return self._frame.clone()

    def features_as_of(self, as_of: Any) -> pl.DataFrame:
        """Feature-only observations published by as_of; never returns labels/horizons."""
        _check_input(self)
        names = tuple(dict.fromkeys((self.schema.timestamp, self.schema.symbol, self.schema.row_id,
                                     *self.schema.features, *self.schema.feature_available_at)))
        return self._frame.filter(pl.col(self.schema.timestamp) <= _time(as_of)).select(names).clone()


@dataclass(frozen=True)
class RegressionDiagnosticConfig:
    fit_cutoff: str
    analysis_as_of: str
    analysis_plan_sha256: str
    covariance: str = "HC3"
    hac_lags: int | None = None
    cluster_by: str | None = None
    missing: str = "drop"
    standardize: bool = True
    bins: int = 5
    alpha: float = .05

    def __post_init__(self) -> None:
        if (not isinstance(self.analysis_plan_sha256, str) or len(self.analysis_plan_sha256) != 64
                or any(c not in "0123456789abcdef" for c in self.analysis_plan_sha256)):
            raise ValueError("analysis_plan_sha256 must identify the declared analysis plan")
        for name in ("fit_cutoff", "analysis_as_of"):
            object.__setattr__(self, name, str(_time(getattr(self, name))))
        if _time(self.analysis_as_of) < _time(self.fit_cutoff):
            raise ValueError("analysis_as_of cannot precede fit_cutoff")
        if self.covariance not in ("HC3", "HAC", "cluster") or self.missing not in ("drop", "error"):
            raise ValueError("unsupported covariance or missing-data policy")
        if type(self.standardize) is not bool or type(self.bins) is not int or not 1 <= self.bins <= 20:
            raise ValueError("standardize must be boolean; bins must be in [1,20]")
        if isinstance(self.alpha, bool) or not isinstance(self.alpha, (float, int)) or not math.isfinite(self.alpha) or not 0 < self.alpha < 1:
            raise ValueError("alpha must be finite and in (0,1)")
        object.__setattr__(self, "alpha", float(self.alpha))
        if self.covariance == "HAC":
            if type(self.hac_lags) is not int or not 0 <= self.hac_lags <= 1000 or self.cluster_by is not None:
                raise ValueError("HAC requires explicit lags in [0,1000] and no cluster setting")
        elif self.hac_lags is not None:
            raise ValueError("hac_lags is only applicable to HAC")
        if self.covariance == "cluster":
            if self.cluster_by not in ("symbol", "timestamp"):
                raise ValueError("cluster requires explicit symbol or timestamp groups")
        elif self.cluster_by is not None:
            raise ValueError("cluster_by is only applicable to cluster covariance")


def _check_input(data: RegressionDiagnosticData) -> None:
    if not isinstance(data, RegressionDiagnosticData) or data.fingerprint() != data.input_sha256:
        raise ValueError("regression input identity changed")


def _admission(data: RegressionDiagnosticData, config: RegressionDiagnosticConfig) -> dict[str, Any]:
    frame, s = data._frame, data.schema
    x = frame.select(s.features).to_numpy()
    y = frame[s.label].to_numpy()
    times, published = frame[s.timestamp].to_numpy(), frame[s.label_available_at].to_numpy()
    complete = np.isfinite(x).all(axis=1)
    labels = np.isfinite(y)
    fit_cutoff, analysis_as_of = _time(config.fit_cutoff), _time(config.analysis_as_of)
    training_candidate = (times <= fit_cutoff) & (published <= fit_cutoff)
    if config.missing == "error" and np.any(training_candidate & ~(complete & labels)):
        raise ValueError("nonfinite/missing training feature or label under error policy")
    training = training_candidate & complete & labels
    partitions, reasons = [], []
    for i, time in enumerate(times):
        if time > analysis_as_of:
            partition, reason = "unseen", "after_analysis_cutoff"
        elif time <= fit_cutoff and not training_candidate[i]:
            partition, reason = "purged", "label_unavailable_at_fit"
        elif not complete[i]:
            partition, reason = "excluded", "nonfinite_feature"
        elif training_candidate[i] and not labels[i]:
            partition, reason = "excluded", "nonfinite_label"
        elif training[i]:
            partition, reason = "training", "admitted"
        else:
            partition = "evaluation"
            reason = ("label_unavailable_at_analysis" if published[i] > analysis_as_of
                      else "nonfinite_label" if not labels[i] else "scored")
        partitions.append(partition)
        reasons.append(reason)
    known = (times <= analysis_as_of) & (published <= analysis_as_of) & labels
    return {"x": x, "y": y, "training": training, "complete": complete, "known": known,
            "partition": partitions, "reason": reasons}


def _result_digest(data: RegressionDiagnosticData, config: RegressionDiagnosticConfig, report: str,
                   tables: Mapping[str, pl.DataFrame]) -> str:
    return _sha(_json({"input_sha256": data.input_sha256, "config": asdict(config), "report": json.loads(report),
                       "tables": {name: fingerprint_polars_frame(tables[name]) for name in TABLE_NAMES}}))


def _training_identity(data: RegressionDiagnosticData, mask: np.ndarray) -> str:
    return _sha(_json({"frame": fingerprint_polars_frame(data._frame.filter(pl.Series(mask))), "schema": asdict(data.schema),
                       "source_id": data.source_id, "label_id": data.label_id}))


def _fit_identity(training_sha: str, config: RegressionDiagnosticConfig, preprocessing: Any, model: Any, uncertainty: Any) -> str:
    fit_config = {key: value for key, value in asdict(config).items() if key != "analysis_as_of"}
    return _sha(_json({"training_sha256": training_sha, "config": fit_config, "preprocessing": preprocessing,
                       "model": model, "uncertainty": uncertainty}))


@dataclass(frozen=True)
class RegressionDiagnosticResult:
    """Detached descriptive evidence, without an executable fitted model."""

    data: RegressionDiagnosticData
    config: RegressionDiagnosticConfig
    report_json: str
    environment_json: str
    _tables: Mapping[str, pl.DataFrame] = field(repr=False)
    _results_sha256: str = field(init=False, repr=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "_tables", MappingProxyType({name: table.clone() for name, table in self._tables.items()}))
        self._validate()
        object.__setattr__(self, "_results_sha256", _result_digest(self.data, self.config, self.report_json, self._tables))

    def _validate(self) -> None:
        _check_input(self.data)
        if not isinstance(self.config, RegressionDiagnosticConfig) or set(self._tables) != set(TABLE_NAMES):
            raise ValueError("invalid regression configuration or table inventory")
        report = json.loads(self.report_json)
        _json(report)
        environment = json.loads(self.environment_json)
        if not isinstance(environment, dict):
            raise ValueError("regression environment must be an object")
        _json(environment)
        required = {"method", "input_sha256", "training_sha256", "fit_sha256", "preprocessing", "model", "uncertainty", "summary", "warnings"}
        if not isinstance(report, dict) or set(report) != required or report["method"] != "pooled-ols-v1":
            raise ValueError("invalid regression report schema")
        if report["input_sha256"] != self.data.input_sha256:
            raise ValueError("regression report input identity mismatch")
        if sum(t.estimated_size() for t in self._tables.values()) > MAX_TABLE_BYTES:
            raise ValueError("regression output table byte budget exceeded")
        for table in self._tables.values():
            for name, dtype in table.schema.items():
                if dtype.is_float() and table.select(pl.col(name).is_infinite().any() | pl.col(name).is_nan().any()).item():
                    raise ValueError("regression output must use null for undefined numbers")
        rows = self._tables["observations"]
        expected_columns = ["row_id", "timestamp", "symbol", "partition", "reason", "fit_used", "label_known", "label_value",
                            "prediction", "residual", "baseline_prediction", "baseline_residual", "leverage", "studentized_residual", "cooks_distance",
                            *("bin::"+name for name in self.data.schema.features)]
        if rows.columns != expected_columns or rows.height != self.data._frame.height:
            raise ValueError("regression observation inventory/schema mismatch")
        if rows["row_id"].to_list() != self.data._frame[self.data.schema.row_id].to_list():
            raise ValueError("regression row identity/order mismatch")
        admitted = _admission(self.data, self.config)
        if (rows["fit_used"].to_list() != admitted["training"].tolist()
                or rows["partition"].to_list() != admitted["partition"] or rows["reason"].to_list() != admitted["reason"]):
            raise ValueError("regression admission decisions do not reconcile")
        expected_summary = {name: admitted["partition"].count(name) for name in ("training", "evaluation", "purged", "excluded", "unseen")}
        expected_summary["rows"] = rows.height
        if _json(report["summary"]) != _json(expected_summary):
            raise ValueError("regression summary does not reconcile")
        if self._tables["features"]["feature"].to_list() != list(self.data.schema.features):
            raise ValueError("regression feature inventory mismatch")
        if self._tables["coefficients"]["term"].to_list() != report["model"]["terms"]:
            raise ValueError("regression coefficient inventory mismatch")
        if len(report["preprocessing"]) != len(self.data.schema.features):
            raise ValueError("regression preprocessing inventory mismatch")
        if [p["feature"] for p in report["preprocessing"]] != list(self.data.schema.features):
            raise ValueError("regression preprocessing order mismatch")
        if (report["training_sha256"] != _training_identity(self.data, admitted["training"])
                or report["fit_sha256"] != _fit_identity(report["training_sha256"], self.config, report["preprocessing"],
                                                        report["model"], report["uncertainty"])):
            raise ValueError("regression training/fit identity mismatch")
        n = int(admitted["training"].sum())
        model = report["model"]
        if (type(model["observations"]) is not int or model["observations"] != n
                or type(model["rank"]) is not int or not 1 <= model["rank"] <= len(model["terms"])
                or model["residual_degrees_of_freedom"] != n-model["rank"]
                or _json(model["estimates"]) != _json(self._tables["coefficients"]["estimate"].to_list())):
            raise ValueError("regression model dimensions/estimates do not reconcile")
        float_columns = ("estimate", "standard_error", "statistic", "p_value", "ci_lower", "ci_upper")
        schemas = {
            "coefficients": {"term": pl.String, **{name: pl.Float64 for name in float_columns}},
            "observations": {"row_id": pl.String, "timestamp": pl.Datetime("ns"), "symbol": pl.String,
                             "partition": pl.String, "reason": pl.String, "fit_used": pl.Boolean, "label_known": pl.Boolean,
                             **{name: pl.Float64 for name in ("label_value", "prediction", "residual", "baseline_prediction", "baseline_residual", "leverage", "studentized_residual", "cooks_distance")},
                             **{"bin::"+name: pl.Int32 for name in self.data.schema.features}},
            "features": {"feature": pl.String, "status": pl.String, "training_mean": pl.Float64,
                         "training_std": pl.Float64, "vif": pl.Float64, "vif_status": pl.String},
            "correlations": {"feature_left": pl.String, "feature_right": pl.String, "correlation": pl.Float64},
            "bins": {"feature": pl.String, "partition": pl.String, "bin": pl.Int32, "rows": pl.UInt32, "label_count": pl.UInt32,
                     **{name: pl.Float64 for name in ("mean_feature", "mean_label", "mean_prediction", "mean_residual")}},
        }
        if any(self._tables[name].schema != schema for name, schema in schemas.items()):
            raise ValueError("regression output table dtype/schema mismatch")

    def validate(self) -> None:
        self._validate()
        if _result_digest(self.data, self.config, self.report_json, self._tables) != self._results_sha256:
            raise ValueError("regression result identity changed")

    @property
    def report(self) -> dict[str, Any]:
        return json.loads(self.report_json)

    @property
    def results_sha256(self) -> str:
        return self._results_sha256

    @property
    def configuration_sha256(self) -> str:
        return _sha(_json(asdict(self.config)))

    @property
    def execution_sha256(self) -> str:
        return _sha(_json({"results": self.results_sha256, "environment": json.loads(self.environment_json)}))

    def table(self, name: str) -> pl.DataFrame:
        return self._tables[name].clone()

    def save(self, destination: str | Path) -> Path:
        from gambit.regression_diagnostics_io import save_regression_diagnostic
        return save_regression_diagnostic(self, destination)

    @classmethod
    def load(cls, source: str | Path) -> RegressionDiagnosticResult:
        from gambit.regression_diagnostics_io import load_regression_diagnostic
        return load_regression_diagnostic(source)


class RegressionDiagnosticRunner:
    """Fit training-only preprocessing/OLS; evaluate later rows descriptively."""

    def __init__(self, data: RegressionDiagnosticData, config: RegressionDiagnosticConfig) -> None:
        _check_input(data)
        if not isinstance(config, RegressionDiagnosticConfig):
            raise TypeError("config must be RegressionDiagnosticConfig")
        self.data, self.config = data, config

    def run(self) -> RegressionDiagnosticResult:
        from gambit._regression_fit import fit_diagnostic
        _check_input(self.data)
        names = ("regression_diagnostics.py", "_regression_fit.py")
        implementation = {n: _sha(Path(__file__).with_name(n).read_bytes()) for n in names}
        report, tables = fit_diagnostic(self.data, self.config)
        if any(_sha(Path(__file__).with_name(n).read_bytes()) != digest for n, digest in implementation.items()):
            raise ValueError("regression implementation changed during fit")
        environment = {"package": version("gambit-markets"), "python": platform.python_version(), "platform": platform.platform(),
                       "numpy": np.__version__, "polars": pl.__version__, "statsmodels": version("statsmodels"),
                       "scipy": version("scipy"), "source_sha256": implementation}
        repository = Path(__file__).resolve().parents[2]
        environment["base_git_revision"] = _git_commit(repository)
        lock = repository/"uv.lock"
        environment["lockfile_sha256"] = _sha(lock.read_bytes()) if lock.is_file() else None
        return RegressionDiagnosticResult(self.data, self.config, _json(report).decode(), _json(environment).decode(), tables)
