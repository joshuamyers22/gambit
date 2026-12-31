"""Lazy optional numerical implementation for QP-03; no executable model artifact."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import polars as pl

from gambit.regression_diagnostics import (
    RegressionDiagnosticConfig,
    RegressionDiagnosticData,
    _admission,
    _fit_identity,
    _training_identity,
)


def _number(value: Any) -> float | None:
    return float(value) if value is not None and math.isfinite(value) else None


def _overlap(data: RegressionDiagnosticData, mask: np.ndarray) -> int:
    s = data.schema
    count = 0
    ends: dict[str, int] = {}
    frame = data._frame.filter(pl.Series(mask))
    for symbol, start, end in zip(frame[s.symbol], frame[s.timestamp].to_numpy().astype("i8"), frame[s.label_end].to_numpy().astype("i8")):
        previous = ends.get(symbol, -2**63)
        if start < previous:
            count += 1
        ends[symbol] = max(previous, int(end))
    return count


def _covariance(base: Any, data: RegressionDiagnosticData, config: RegressionDiagnosticConfig,
                mask: np.ndarray, identifiable: bool, leverage: np.ndarray, degenerate: bool) -> tuple[Any, dict[str, Any]]:
    frame, s = data._frame.filter(pl.Series(mask)), data.schema
    overlap = _overlap(data, mask)
    reasons: list[str] = []
    info: dict[str, Any] = {"method": config.covariance, "reference": "normal", "degrees_of_freedom": None,
                            "overlapping_label_rows": overlap, "hac_lags": config.hac_lags, "kernel": None,
                            "cluster_by": config.cluster_by, "groups": None, "small_sample_correction": True,
                            "status": "available", "reasons": reasons}
    if not identifiable:
        reasons.append("rank_deficient_nonunique_coefficients")
    if degenerate:
        reasons.append("residual_variance_at_numerical_precision")
    if config.covariance == "HC3":
        info["assumptions"] = "independent observations; heteroskedasticity allowed"
        if overlap:
            reasons.append("HC3_does_not_cover_overlapping_serial_labels")
        if np.any(leverage >= 1-1e-12):
            reasons.append("unit_leverage_makes_HC3_undefined")
        fit = None if reasons else base.get_robustcov_results(cov_type="HC3", use_t=False)
    elif config.covariance == "HAC":
        times = frame[s.timestamp].to_numpy().astype("i8")
        deltas = [int(b)-int(a) for a, b in zip(times[:-1], times[1:])]
        if frame[s.symbol].n_unique() != 1 or not deltas or min(deltas) <= 0 or len(set(deltas)) != 1:
            raise ValueError("HAC requires a single regularly sampled training series after missing-data decisions")
        if config.hac_lags is None or config.hac_lags >= frame.height:
            raise ValueError("HAC lags must be smaller than the training sample")
        required_lags = max((int(end)-int(start)-1)//deltas[0] for end, start in
                            zip(frame[s.label_end].to_numpy().astype("i8"), times))
        if config.hac_lags < required_lags:
            raise ValueError("HAC lags do not cover the declared overlapping label horizons")
        info.update(kernel="bartlett", minimum_horizon_lags=required_lags,
                    assumptions="single regular series; weak dependence; chosen bandwidth adequate beyond horizon overlap")
        fit = None if reasons else base.get_robustcov_results(cov_type="HAC", maxlags=config.hac_lags,
                                                             kernel="bartlett", use_correction=True, use_t=False)
    else:
        group_column = s.symbol if config.cluster_by == "symbol" else s.timestamp
        _, groups = np.unique(frame[group_column].to_numpy(), return_inverse=True)
        count = len(np.unique(groups))
        if count < 2:
            raise ValueError("cluster covariance requires at least two training groups")
        info.update(groups=count, reference="student_t", degrees_of_freedom=count-1,
                    assumptions="independent clusters; arbitrary dependence within chosen groups; one-way CRV1 correction")
        if overlap and config.cluster_by == "timestamp":
            reasons.append("timestamp_clusters_do_not_cover_overlapping_serial_labels")
        fit = None if reasons else base.get_robustcov_results(cov_type="cluster", groups=groups, use_correction=True,
                                                             df_correction=True, use_t=True)
    if reasons:
        info["status"] = "suppressed"
    return fit, info


def fit_diagnostic(data: RegressionDiagnosticData, config: RegressionDiagnosticConfig) -> tuple[dict[str, Any], dict[str, pl.DataFrame]]:
    try:
        from statsmodels.regression.linear_model import OLS
        from statsmodels.stats.outliers_influence import OLSInfluence, variance_inflation_factor
    except ImportError as error:
        raise ImportError("Regression diagnostics require gambit-markets[research] (statsmodels)") from error
    with np.errstate(over="raise", invalid="raise", divide="raise"):
        return _fit(data, config, OLS, OLSInfluence, variance_inflation_factor)


def _fit(data: RegressionDiagnosticData, config: RegressionDiagnosticConfig, OLS: Any, OLSInfluence: Any,
         variance_inflation_factor: Any) -> tuple[dict[str, Any], dict[str, pl.DataFrame]]:
    admitted = _admission(data, config)
    x, y, mask = admitted["x"], admitted["y"], admitted["training"]
    train_x, train_y = x[mask], y[mask]
    if len(train_y) < 3:
        raise ValueError("at least three complete, published training observations are required")
    means, std = np.mean(train_x, axis=0), np.std(train_x, axis=0, ddof=0)
    active = np.any(train_x != train_x[0], axis=0)
    std = np.where(active, std, 0.)
    if len(train_y) <= int(np.sum(active))+2:
        raise ValueError("training observations must exceed active coefficients by at least two")
    centers = means if config.standardize else np.zeros_like(means)
    scales = np.where(active & config.standardize, std, 1.)
    z = np.column_stack([np.ones(len(train_y)), ((train_x-centers)/scales)[:, active]])
    raw_design = np.column_stack([np.ones(len(train_y)), train_x[:, active]])
    singular = np.linalg.svd(z, compute_uv=False)
    terms = ["intercept", *(name for name, keep in zip(data.schema.features, active) if keep)]
    base = OLS(train_y, z, hasconst=True, missing="raise").fit()
    rank = int(base.model.rank)
    identifiable = rank == z.shape[1]
    fitted, residual = np.asarray(base.fittedvalues), np.asarray(base.resid)
    # One projection calculation, no per-observation refits.
    influence = OLSInfluence(base)
    leverage = np.asarray(influence.hat_matrix_diag)
    leverage = np.clip(leverage, 0., 1.)
    sigma2 = float(residual@residual/(len(train_y)-rank))
    denominator = 1-leverage
    studentized = np.full(len(train_y), np.nan)
    cooks = np.full(len(train_y), np.nan)
    valid_influence = denominator > 1e-12
    degenerate = np.linalg.norm(residual) <= 100*np.finfo(float).eps*(np.linalg.norm(train_y)+np.linalg.norm(fitted))
    if sigma2 > 0 and not degenerate:
        with np.errstate(divide="ignore", invalid="ignore"):
            studentized[valid_influence] = influence.resid_studentized_internal[valid_influence]
            cooks[valid_influence] = influence.cooks_distance[0][valid_influence]
    robust, uncertainty = _covariance(base, data, config, mask, identifiable, leverage, degenerate)
    transform = np.eye(z.shape[1])
    transform[0, 1:] = -centers[active]/scales[active]
    transform[np.arange(1, z.shape[1]), np.arange(1, z.shape[1])] = 1/scales[active]
    coefficients = transform @ np.asarray(base.params)
    if not np.isfinite(coefficients).all():
        raise ValueError("nonfinite regression coefficients")
    covariance = None
    coeff_rows = []
    if robust is not None:
        covariance = transform @ np.asarray(robust.cov_params()) @ transform.T
        if not np.isfinite(covariance).all() or np.any(np.diag(covariance) < 0):
            raise ValueError("nonfinite or negative coefficient variance")
    # statsmodels transforms the whole coefficient vector/covariance and provides
    # its own configured normal/t inference in original feature units.
    contrast = robust.t_test(transform) if robust is not None else None
    intervals = contrast.conf_int(alpha=config.alpha) if contrast is not None else None
    for index, term in enumerate(terms):
        estimate = float(coefficients[index])
        se = _number(np.asarray(contrast.sd).reshape(-1)[index]) if contrast is not None else None
        statistic = _number(np.asarray(contrast.tvalue).reshape(-1)[index]) if contrast is not None else None
        p = _number(np.asarray(contrast.pvalue).reshape(-1)[index]) if contrast is not None else None
        coeff_rows.append({"term": term, "estimate": estimate, "standard_error": se, "statistic": statistic, "p_value": p,
                           "ci_lower": _number(intervals[index, 0]) if intervals is not None else None,
                           "ci_upper": _number(intervals[index, 1]) if intervals is not None else None})
    coefficient_table = pl.DataFrame(coeff_rows, schema={"term": pl.String, **{name: pl.Float64 for name in
                                     ("estimate", "standard_error", "statistic", "p_value", "ci_lower", "ci_upper")}})
    preprocessing, feature_rows, correlation_rows = [], [], []
    for index, name in enumerate(data.schema.features):
        edges = np.unique(np.quantile(train_x[:, index], np.linspace(0, 1, config.bins+1)[1:-1], method="linear")) if active[index] else np.array([])
        edges = edges[(edges > np.min(train_x[:, index])) & (edges < np.max(train_x[:, index]))]
        preprocessing.append({"feature": name, "mean": float(centers[index]), "scale": float(scales[index]),
                              "training_mean": float(means[index]), "training_std": float(std[index]),
                              "status": "active" if active[index] else "constant_dropped", "cutpoints": edges.tolist()})
        vif, vif_status = None, "constant"
        if active[index]:
            column = 1+int(np.sum(active[:index]))
            # Newer statsmodels clips auxiliary R² below one. Preserve explicit
            # nonidentification rather than presenting its finite cap as a VIF.
            dependent = not identifiable and np.linalg.matrix_rank(np.delete(z, column, axis=1)) == rank
            if dependent:
                vif_status = "perfect_collinearity"
            else:
                with np.errstate(divide="ignore", invalid="ignore"):
                    vif_value = float(variance_inflation_factor(z, column))
                if math.isfinite(vif_value):
                    vif, vif_status = max(1., vif_value), "finite"
                else:
                    vif_status = "perfect_collinearity"
        feature_rows.append({"feature": name, "status": preprocessing[-1]["status"], "training_mean": float(means[index]),
                             "training_std": float(std[index]), "vif": vif, "vif_status": vif_status})
        for other, other_name in enumerate(data.schema.features):
            value = float(np.mean((train_x[:, index]-means[index])*(train_x[:, other]-means[other]))/(std[index]*std[other])) if active[index] and active[other] else None
            correlation_rows.append({"feature_left": name, "feature_right": other_name, "correlation": value})
    partition = admitted["partition"]
    partition_array = np.asarray(partition)
    predict_mask = np.array([p in ("training", "evaluation") for p in partition])
    prediction = np.full(len(y), np.nan)
    prediction[predict_mask] = np.column_stack([np.ones(int(predict_mask.sum())), ((x[predict_mask]-centers)/scales)[:, active]]) @ base.params
    residual_all = np.full(len(y), np.nan)
    score_mask = predict_mask & admitted["known"]
    residual_all[score_mask] = y[score_mask]-prediction[score_mask]
    baseline = np.full(len(y), np.nan)
    baseline[predict_mask] = float(train_y.mean())
    baseline_residual = np.full(len(y), np.nan)
    baseline_residual[score_mask] = y[score_mask]-baseline[score_mask]
    hat_all, student_all, cooks_all = (np.full(len(y), np.nan) for _ in range(3))
    hat_all[mask], student_all[mask], cooks_all[mask] = leverage, studentized, cooks
    s, frame = data.schema, data._frame
    rows: dict[str, Any] = {"row_id": frame[s.row_id], "timestamp": frame[s.timestamp], "symbol": frame[s.symbol],
                            "partition": partition, "reason": admitted["reason"], "fit_used": mask, "label_known": admitted["known"],
                            "label_value": [_number(v) if known else None for v, known in zip(y, admitted["known"])],
                            "prediction": [_number(v) for v in prediction], "residual": [_number(v) for v in residual_all],
                            "baseline_prediction": [_number(v) for v in baseline], "baseline_residual": [_number(v) for v in baseline_residual],
                            "leverage": [_number(v) for v in hat_all], "studentized_residual": [_number(v) for v in student_all],
                            "cooks_distance": [_number(v) for v in cooks_all]}
    bin_rows = []
    for index, prep in enumerate(preprocessing):
        bins = np.asarray(np.searchsorted(prep["cutpoints"], x[:, index], side="right"))
        rows["bin::"+prep["feature"]] = pl.Series([int(b) if valid else None for b, valid in zip(bins, predict_mask)], dtype=pl.Int32)
        for part in ("training", "evaluation"):
            for bin_id in range(len(prep["cutpoints"])+1):
                selected = (partition_array == part) & (bins == bin_id)
                scored = selected & score_mask
                bin_rows.append({"feature": prep["feature"], "partition": part, "bin": bin_id, "rows": int(selected.sum()),
                                 "label_count": int(scored.sum()), "mean_feature": float(x[selected, index].mean()) if selected.any() else None,
                                 "mean_label": float(y[scored].mean()) if scored.any() else None,
                                 "mean_prediction": float(prediction[selected].mean()) if selected.any() else None,
                                 "mean_residual": float(residual_all[scored].mean()) if scored.any() else None})
    row_schema = {"row_id": pl.String, "timestamp": pl.Datetime("ns"), "symbol": pl.String, "partition": pl.String,
                  "reason": pl.String, "fit_used": pl.Boolean, "label_known": pl.Boolean,
                  **{n: pl.Float64 for n in ("label_value", "prediction", "residual", "baseline_prediction", "baseline_residual", "leverage", "studentized_residual", "cooks_distance")},
                  **{"bin::"+n: pl.Int32 for n in s.features}}
    tables = {"coefficients": coefficient_table, "observations": pl.DataFrame(rows, schema=row_schema),
              "features": pl.DataFrame(feature_rows, schema={"feature": pl.String, "status": pl.String, "training_mean": pl.Float64,
                                                               "training_std": pl.Float64, "vif": pl.Float64, "vif_status": pl.String}),
              "correlations": pl.DataFrame(correlation_rows, schema={"feature_left": pl.String, "feature_right": pl.String, "correlation": pl.Float64}),
              "bins": pl.DataFrame(bin_rows, schema={"feature": pl.String, "partition": pl.String, "bin": pl.Int32, "rows": pl.UInt32,
                                                       "label_count": pl.UInt32, **{n: pl.Float64 for n in
                                                       ("mean_feature", "mean_label", "mean_prediction", "mean_residual")}})}
    total_variation = float(np.sum((train_y-train_y.mean())**2))
    training_sha = _training_identity(data, mask)
    model = {"terms": terms, "observations": len(train_y), "rank": rank, "identifiable": identifiable,
             "residual_degrees_of_freedom": len(train_y)-rank, "residual_variance": sigma2,
             "condition_number": float(singular[0]/singular[-1]) if identifiable else None,
             "raw_condition_number": _number(np.linalg.cond(raw_design)) if identifiable else None,
             "r_squared": 1-float(residual@residual)/total_variation if np.any(train_y != train_y[0]) and total_variation > 0 else None,
             "covariance": covariance.tolist() if covariance is not None else None,
             "estimates": coefficients.tolist(), "coefficient_units": "original feature units",
             "baseline_mean_label": float(train_y.mean())}
    fit_sha = _fit_identity(training_sha, config, preprocessing, model, uncertainty)
    warnings = ["descriptive_pooled_equal_weight_OLS_not_strategy_or_selection_evidence",
                "influence_uses_classical_OLS_residual_scale_not_robust_test"]
    if np.sum(~active):
        warnings.append("constant_features_dropped")
    if not identifiable:
        warnings.append("rank_deficient_coefficients_nonunique")
    if uncertainty["groups"] is not None and uncertainty["groups"] < 30:
        warnings.append("few_clusters_asymptotic_inference_requires_review")
    if frame[s.symbol].n_unique() > 1:
        warnings.append("pooled_panel_dependence_requires_domain_review")
    summary = {name: partition.count(name) for name in ("training", "evaluation", "purged", "excluded", "unseen")}
    summary["rows"] = len(y)
    report = {"method": "pooled-ols-v1", "input_sha256": data.input_sha256, "training_sha256": training_sha,
              "fit_sha256": fit_sha, "preprocessing": preprocessing, "model": model, "uncertainty": uncertainty,
              "summary": summary, "warnings": warnings}
    return report, tables
