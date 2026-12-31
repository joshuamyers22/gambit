"""Independent numerical and temporal contracts for QP-03."""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import polars as pl
import pytest

from gambit.regression_diagnostics import (
    RegressionDiagnosticConfig,
    RegressionDiagnosticData,
    RegressionDiagnosticRunner,
    RegressionDiagnosticSchema,
)

pytestmark = pytest.mark.acceptance
pytest.importorskip("statsmodels")


def frame(n=32, *, panel=False, noise=True, horizon=1):
    index = np.repeat(np.arange(n), 2) if panel else np.arange(n)
    asset = np.tile([0, 1], n) if panel else np.zeros(n, dtype=int)
    times = np.datetime64("2026-01-01", "ns") + index*np.timedelta64(1, "D")
    x1 = index/10 - 1 + asset*.2
    x2 = np.sin(index*.9+asset*.3)
    residual = .1*np.cos(index*2.1+asset) if noise else 0
    return pl.DataFrame({"timestamp": times, "symbol": ["B" if a else "A" for a in asset],
                         "row_id": [f"row-{i:03d}-{a}" for i, a in zip(index, asset)],
                         "x1": x1, "x2": x2, "feature_known": times,
                         "label": 1+2*x1-3*x2+residual,
                         "label_end": times+horizon*np.timedelta64(1, "D"),
                         "label_available_at": times+horizon*np.timedelta64(1, "D")})


def data(value=None, *, features=("x1", "x2")):
    return RegressionDiagnosticData(frame() if value is None else value,
                                    RegressionDiagnosticSchema(features, ("feature_known",)*len(features),
                                                               ("dimensionless",)*len(features), "dimensionless"),
                                    source_id="qp03-independent-synthetic-v1", label_id="declared-forward-response-v1")


def config(**changes):
    values = dict(fit_cutoff="2026-01-21", analysis_as_of="2026-03-01", analysis_plan_sha256="a"*64)
    values.update(changes)
    return RegressionDiagnosticConfig(**values)


def run(value=None, **changes):
    return RegressionDiagnosticRunner(data(value), config(**changes)).run()


def matrix(result):
    rows = result.table("observations").filter(pl.col("fit_used"))["row_id"]
    train = result.data.diagnostic_frame().filter(pl.col("row_id").is_in(rows.implode()))
    return np.column_stack([np.ones(train.height), train.select("x1", "x2").to_numpy()]), train["label"].to_numpy(), train


def test_known_coefficient_reference_and_explicit_no_intercept_ambiguity():
    result = run(frame(noise=False))
    assert result.table("coefficients")["term"].to_list() == ["intercept", "x1", "x2"]
    np.testing.assert_allclose(result.table("coefficients")["estimate"], [1, 2, -3], atol=1e-10, rtol=1e-10)
    assert result.report["uncertainty"]["status"] == "suppressed"
    assert result.table("observations")["cooks_distance"].null_count() == frame().height


def test_hc3_coefficients_covariance_and_original_units_match_independent_sandwich():
    result = run()
    x, y, _ = matrix(result)
    beta = np.linalg.lstsq(x, y, rcond=None)[0]
    inverse = np.linalg.solve(x.T@x, np.eye(x.shape[1]))
    h = np.sum((x@inverse)*x, axis=1)
    residual = y-x@beta
    meat = (x*(residual/(1-h))[:, None]).T @ (x*(residual/(1-h))[:, None])
    expected = inverse@meat@inverse
    np.testing.assert_allclose(result.report["model"]["covariance"], expected, rtol=1e-10, atol=1e-12)
    table = result.table("coefficients")
    np.testing.assert_allclose(table["estimate"], beta, rtol=1e-10, atol=1e-12)
    np.testing.assert_allclose(table["standard_error"], np.sqrt(np.diag(expected)), rtol=1e-10)
    for statistic, p in zip(table["statistic"], table["p_value"]):
        assert p == pytest.approx(math.erfc(abs(statistic)/math.sqrt(2)), abs=1e-14)
    raw = run(standardize=False)
    np.testing.assert_allclose(raw.table("coefficients")["estimate"], beta, atol=1e-12)


def test_hac_matches_independent_bartlett_sandwich_and_horizon_coverage():
    result = run(frame(horizon=2), covariance="HAC", hac_lags=3)
    x, y, _ = matrix(result)
    beta = np.linalg.lstsq(x, y, rcond=None)[0]
    scores = x*(y-x@beta)[:, None]
    meat = scores.T@scores
    for lag in range(1, 4):
        cross = scores[lag:].T@scores[:-lag]
        meat += (1-lag/4)*(cross+cross.T)
    bread = np.linalg.solve(x.T@x, np.eye(x.shape[1]))
    expected = bread@meat@bread*len(y)/(len(y)-x.shape[1])
    np.testing.assert_allclose(result.report["model"]["covariance"], expected, rtol=1e-9, atol=1e-12)
    assert result.report["uncertainty"]["minimum_horizon_lags"] == 1
    with pytest.raises(ValueError, match="cover"):
        run(frame(horizon=3), covariance="HAC", hac_lags=1)
    with pytest.raises(ValueError, match="single regularly"):
        run(frame(panel=True), covariance="HAC", hac_lags=3)
    missing = frame().with_columns(pl.when(pl.col("row_id") == "row-005-0").then(None).otherwise(pl.col("x1")).alias("x1"))
    with pytest.raises(ValueError, match="regularly"):
        run(missing, covariance="HAC", hac_lags=3)


def test_one_way_cluster_covariance_and_t_reference_match_independent_group_scores():
    result = run(frame(panel=True, horizon=2), covariance="cluster", cluster_by="symbol")
    x, y, train = matrix(result)
    beta = np.linalg.lstsq(x, y, rcond=None)[0]
    scores = x*(y-x@beta)[:, None]
    meat = np.zeros((3, 3))
    for symbol in ("A", "B"):
        score = scores[np.array(train["symbol"] == symbol)].sum(axis=0)
        meat += np.outer(score, score)
    bread = np.linalg.solve(x.T@x, np.eye(3))
    expected = bread@meat@bread*2*(len(y)-1)/(len(y)-3)
    np.testing.assert_allclose(result.report["model"]["covariance"], expected, rtol=1e-9, atol=1e-12)
    assert result.report["uncertainty"]["degrees_of_freedom"] == 1
    for t, p in zip(result.table("coefficients")["statistic"], result.table("coefficients")["p_value"]):
        assert p == pytest.approx(1-2/math.pi*math.atan(abs(t)), abs=1e-13)
    with pytest.raises(ValueError, match="two training"):
        run(covariance="cluster", cluster_by="symbol")


@pytest.mark.parametrize("method,extra", [("HC3", {}), ("cluster", {"cluster_by": "timestamp"})])
def test_overlap_suppresses_inference_for_methods_without_serial_coverage(method, extra):
    result = run(frame(horizon=2), covariance=method, **extra)
    assert result.report["uncertainty"]["status"] == "suppressed"
    assert result.report["uncertainty"]["overlapping_label_rows"] > 0
    assert result.table("coefficients")["p_value"].null_count() == 3


def test_leverage_cook_and_studentized_residuals_match_hat_matrix_and_leave_one_out():
    value = frame().with_columns(pl.when(pl.col("row_id") == "row-010-0").then(pl.col("label")+10).otherwise(pl.col("label")).alias("label"))
    result = run(value)
    x, y, _ = matrix(result)
    beta = np.linalg.lstsq(x, y, rcond=None)[0]
    fitted = x@beta
    residual = y-fitted
    q, _ = np.linalg.qr(x)
    h = np.sum(q*q, axis=1)
    sigma2 = residual@residual/(len(y)-3)
    observations = result.table("observations").filter(pl.col("fit_used"))
    np.testing.assert_allclose(observations["leverage"], h, atol=1e-12)
    np.testing.assert_allclose(observations["studentized_residual"], residual/np.sqrt(sigma2*(1-h)), atol=1e-10)
    cook = []
    for i in range(len(y)):
        keep = np.arange(len(y)) != i
        other = np.linalg.lstsq(x[keep], y[keep], rcond=None)[0]
        cook.append(float(np.sum((x@(beta-other))**2)/(3*sigma2)))
    np.testing.assert_allclose(observations["cooks_distance"], cook, rtol=1e-9, atol=1e-12)
    assert observations.sort("cooks_distance", descending=True)["row_id"][0] == "row-010-0"


def test_constant_singular_and_constant_response_are_explicit_without_invented_inference():
    constant = run(frame().with_columns(pl.lit(.1).alias("x2")))
    assert constant.table("coefficients")["term"].to_list() == ["intercept", "x1"]
    assert constant.table("features")["status"].to_list() == ["active", "constant_dropped"]
    singular = run(frame().with_columns((2*pl.col("x1")).alias("x2")))
    assert not singular.report["model"]["identifiable"]
    assert singular.report["model"]["condition_number"] is None
    assert singular.table("coefficients")["standard_error"].null_count() == 3
    assert singular.table("features")["vif_status"].to_list() == ["perfect_collinearity"]*2
    intercept = run(frame().with_columns(pl.lit(1.).alias("x1"), pl.lit(1.).alias("x2"), pl.lit(.1).alias("label")))
    assert intercept.table("coefficients")["term"].to_list() == ["intercept"]
    assert intercept.report["model"]["r_squared"] is None
    assert intercept.report["uncertainty"]["status"] == "suppressed"


def test_future_rows_labels_and_cutoff_extension_do_not_refit_preprocessing_or_model():
    original = frame()
    first = run(original)
    future = pl.col("timestamp") >= np.datetime64("2026-01-21", "ns")
    changed = original.with_columns(pl.when(future).then(pl.col("label")*100).otherwise(pl.col("label")).alias("label"),
                                    pl.when(future).then(pl.col("x1")+1000).otherwise(pl.col("x1")).alias("x1"))
    second = run(changed)
    prefix = run(original.filter(pl.col("timestamp") <= np.datetime64("2026-01-21", "ns")))
    later_analysis = run(original, analysis_as_of="2026-04-01")
    for item in (second, prefix, later_analysis):
        assert item.report["training_sha256"] == first.report["training_sha256"]
        assert item.report["fit_sha256"] == first.report["fit_sha256"]
        assert item.report["preprocessing"] == first.report["preprocessing"]
        assert item.table("coefficients").equals(first.table("coefficients"))
    assert first.data.input_sha256 != second.data.input_sha256
    assert first.report["summary"]["purged"] == 1
    assert second.table("observations").filter(pl.col("partition") == "evaluation")["bin::x1"].min() == 4


def test_missing_nonfinite_policy_preserves_rows_and_future_unavailable_labels():
    modified = frame().with_columns(pl.when(pl.col("row_id") == "row-003-0").then(None).otherwise(pl.col("x1")).alias("x1"),
                                    pl.when(pl.col("row_id") == "row-004-0").then(float("inf")).otherwise(pl.col("label")).alias("label"))
    result = run(modified)
    assert result.report["summary"]["excluded"] == 2
    assert result.table("observations").height == modified.height
    with pytest.raises(ValueError, match="nonfinite/missing training"):
        run(modified, missing="error")
    future = frame().with_columns(pl.when(pl.col("timestamp") >= np.datetime64("2026-01-21", "ns")).then(None).otherwise(pl.col("label")).alias("label"))
    assert run(future, missing="error").report["model"]["observations"] == 20


def test_feature_only_access_and_owned_snapshots_never_return_forward_labels():
    value = data()
    features = value.features_as_of("2026-01-10")
    assert features.height == 10
    assert not set(("label", "label_end", "label_available_at")).intersection(features.columns)
    snapshot = value.diagnostic_frame().with_columns(pl.lit(0.).alias("label"))
    assert not snapshot.equals(value.diagnostic_frame())
    value.source_id = "mutated"
    with pytest.raises(ValueError, match="identity"):
        value.features_as_of("2026-01-10")


@pytest.mark.parametrize("change", [
    lambda f: f.with_columns((pl.col("feature_known")+pl.duration(days=1)).alias("feature_known")),
    lambda f: f.with_columns(pl.col("timestamp").alias("label_end")),
    lambda f: f.with_columns(pl.col("timestamp").alias("label_available_at")),
    lambda f: f.with_columns(pl.lit("duplicate").alias("row_id")),
    lambda f: f.with_columns(pl.lit(True).alias("x1")),
    lambda f: f.with_columns(pl.lit("bad").alias("x1")),
])
def test_invalid_identity_availability_horizon_and_numeric_boundaries_fail(change):
    with pytest.raises((ValueError, TypeError)):
        data(change(frame()))


def test_canonical_order_determinism_configuration_and_small_sample_rejection():
    first, second = run(), run(frame().reverse())
    assert first.results_sha256 == second.results_sha256
    assert first.report == second.report
    assert first.data.input_sha256 == second.data.input_sha256
    with pytest.raises(ValueError, match="three"):
        run(frame(2))
    for kwargs in ({"hac_lags": 1}, {"covariance": "HAC"}, {"covariance": "cluster"}, {"bins": True},
                   {"alpha": float("nan")}, {"analysis_plan_sha256": "bad"}, {"analysis_as_of": "2025-01-01"}):
        with pytest.raises(ValueError):
            config(**kwargs)
    with pytest.raises(ValueError, match="intercept"):
        replace(data().schema, features=("intercept", "x2"))
