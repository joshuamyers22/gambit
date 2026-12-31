"""Owned QP-03 known-coefficient and influential-observation qualification."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import polars as pl

from gambit import (
    RegressionDiagnosticConfig,
    RegressionDiagnosticData,
    RegressionDiagnosticRunner,
    RegressionDiagnosticSchema,
)


def example_frame(*, contaminated: bool) -> pl.DataFrame:
    index = np.arange(60)
    times = np.datetime64("2026-01-01", "ns") + index*np.timedelta64(1, "D")
    x1, x2 = np.linspace(-2, 2, 60), np.sin(index*.7)
    x1[17] = 12.
    label = 1+2*x1-.5*x2
    if contaminated:
        label = label + .1*np.cos(index*2.1)
        label[17] += 20
    return pl.DataFrame({"timestamp": times, "symbol": ["synthetic"]*60,
                         "row_id": [f"synthetic-{i:02d}" for i in index], "x1": x1, "x2": x2,
                         "feature_known": times, "label": label, "label_end": times+np.timedelta64(1, "D"),
                         "label_available_at": times+np.timedelta64(1, "D")})


def plot_result(result, destination: Path) -> None:
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots

    figure = make_subplots(rows=1, cols=2, subplot_titles=("Known versus contaminated coefficients", "Classical Cook distance"))
    table = result.table("coefficients")
    figure.add_trace(go.Bar(x=table["term"].to_list(), y=[1, 2, -.5], name="known clean"), row=1, col=1)
    figure.add_trace(go.Bar(x=table["term"].to_list(), y=table["estimate"].to_list(), name="contaminated fit"), row=1, col=1)
    points = result.table("observations").filter(pl.col("fit_used"))
    figure.add_trace(go.Scatter(x=points["row_id"].to_list(), y=points["cooks_distance"].to_list(),
                               mode="lines+markers", name="Cook distance"), row=1, col=2)
    figure.add_hline(y=4/points.height, line_dash="dash", annotation_text="4/n descriptive screen", row=1, col=2)
    maximum = points.sort("cooks_distance", descending=True).row(0, named=True)
    figure.add_annotation(x=maximum["row_id"], y=maximum["cooks_distance"], text="declared response shock", showarrow=True, row=1, col=2)
    figure.update_layout(title="QP-03 synthetic qualification — no traded-strategy claim", template="plotly_white", height=480)
    figure.write_html(destination, include_plotlyjs=True, div_id="qp03-influence", auto_open=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="new evidence directory")
    parser.add_argument("--plan", type=Path, default=Path(__file__).parents[2]/"documentation/research/qp03_regression_2026-12-31/analysis-plan.md")
    parser.add_argument("--plot", action="store_true", help="write a self-contained Plotly HTML figure; requires visualization extra")
    args = parser.parse_args()
    plan = args.plan.read_bytes()
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output/"analysis-plan.md").write_bytes(plan)
    schema = RegressionDiagnosticSchema(("x1", "x2"), ("feature_known",)*2, ("dimensionless",)*2, "dimensionless")
    config = RegressionDiagnosticConfig("2026-02-10", "2026-04-01", hashlib.sha256(plan).hexdigest())
    results = {}
    for kind, contaminated in (("clean", False), ("influential", True)):
        data = RegressionDiagnosticData(example_frame(contaminated=contaminated), schema,
                                        source_id=f"qp03-synthetic-{kind}-v1", label_id="one-day-dimensionless-response-v1")
        result = RegressionDiagnosticRunner(data, config).run()
        result.save(args.output/(kind+".qp03"))
        for name in ("coefficients", "observations", "features", "bins"):
            result.table(name).write_csv(args.output/(kind+"-"+name+".csv"))
        results[kind] = result
    maximum = results["influential"].table("observations").filter(pl.col("fit_used")).sort("cooks_distance", descending=True).row(0, named=True)
    if args.plot:
        plot_result(results["influential"], args.output/"influence.html")
    summary = {"summary": results["influential"].report["summary"], "influential_row": maximum["row_id"],
               "maximum_cooks_distance": maximum["cooks_distance"],
               "coefficients": results["influential"].table("coefficients").to_dicts(),
               "identities": {kind: {"input": r.data.input_sha256, "fit": r.report["fit_sha256"], "results": r.results_sha256}
                              for kind, r in results.items()}}
    (args.output/"summary.json").write_text(json.dumps(summary, indent=2)+"\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
