import numpy as np
import pandas as pd
import pytest

from app.analytics.anomaly_detection import detect_anomalies
from app.analytics.cleaning import apply_cleaning_operation
from app.analytics.correlation import compute_correlations
from app.analytics.data_quality import assess_data_quality
from app.analytics.eda import run_automated_eda
from app.analytics.forecasting import run_time_series_analysis
from app.analytics.machine_learning import run_predictive_model
from app.analytics.profiling import profile_dataset
from app.visualization.plotly_builder import build_plotly_chart


def test_eda_and_correlation_match_independent_values():
    df = pd.DataFrame({
        "x": [10.0, 20.0, 30.0, 40.0, 50.0],
        "y": [20.0, 40.0, 60.0, 80.0, 100.0],
        "grp": ["A", "A", "B", "B", "B"],
    })
    eda = run_automated_eda(df)
    x_stats = next(n for n in eda["numerical_analysis"] if n["column"] == "x")
    assert x_stats["mean"] == 30.0
    assert x_stats["median"] == 30.0
    assert x_stats["min"] == 10.0
    assert x_stats["max"] == 50.0
    assert x_stats["std"] == pytest.approx(np.std([10, 20, 30, 40, 50], ddof=1), rel=1e-3)

    corr = compute_correlations(df)
    assert corr["available"] is True
    assert corr["strong_positive"][0]["pearson_r"] == pytest.approx(1.0, abs=1e-4)


def test_quality_detection_and_non_destructive_cleaning():
    raw = pd.DataFrame({
        "id": [1, 2, 2, 3, 4],
        "cat": [" North ", "north", "north", "South", "N/A"],
        "val": [10.0, 20.0, 20.0, np.nan, 500.0],
    })
    raw_copy = raw.copy(deep=True)
    qual = assess_data_quality(raw)
    assert qual["quality_score"] < 100.0
    issue_types = {i["issue_type"] for i in qual["issues"]}
    assert "duplicate_records" in issue_types
    assert "missing_values" in issue_types
    assert "whitespace" in issue_types

    cleaned1, _ = apply_cleaning_operation(raw, "remove_duplicates", {"keep": "first"})
    assert len(cleaned1) == 4
    # Verify raw was never mutated
    pd.testing.assert_frame_equal(raw, raw_copy)

    cleaned2, _ = apply_cleaning_operation(cleaned1, "standardize_text", {"column": "cat", "case": "title"})
    assert cleaned2.loc[0, "cat"] == "North"
    assert pd.isna(cleaned2.loc[3, "cat"])  # "N/A" converted to true NaN


def test_anomaly_detection_and_forecasting_eligibility():
    # Outlier detection
    vals = [10, 11, 12, 10, 11, 13, 12, 11, 10, 12, 11, 250]
    df = pd.DataFrame({"metric": vals, "other": [1, 2, 1, 2, 1, 2, 1, 2, 1, 2, 1, 50]})
    res = detect_anomalies(df, method="iqr")
    assert res["available"] is True
    assert res["total_anomalies_detected"] >= 1
    assert res["anomalies"][0]["record"]["metric"] == 250

    # Short series -> forecast ineligible
    short_df = pd.DataFrame({
        "date": pd.date_range("2025-01-01", periods=4, freq="ME"),
        "sales": [100, 110, 120, 130],
    })
    ts_short = run_time_series_analysis(short_df, "date", "sales", periods=3)
    assert ts_short["available"] is False

    # Sufficient series -> forecast eligible
    long_df = pd.DataFrame({
        "date": pd.date_range("2024-01-01", periods=18, freq="ME"),
        "sales": [100 + i * 10 + (i % 3) * 5 for i in range(18)],
    })
    ts_long = run_time_series_analysis(long_df, "date", "sales", periods=3)
    assert ts_long["available"] is True
    assert ts_long["forecast_eligible"] is True
    assert len(ts_long["forecast"]) == 3


def test_predictive_modeling_and_leakage_prevention():
    rng = np.random.default_rng(7)
    n = 80
    x1 = rng.uniform(0, 10, n)
    x2 = rng.uniform(0, 5, n)
    y = 3.0 * x1 - 1.5 * x2 + rng.normal(0, 0.5, n)
    df = pd.DataFrame({"x1": x1, "x2": x2, "y": y, "seg": rng.choice(["A", "B"], n)})

    # Deliberately include target 'y' in feature_columns to verify leakage guard strips it
    reg = run_predictive_model(df, "regression", "linear_regression", ["x1", "x2", "y"], target_column="y")
    assert reg["available"] is True
    assert "y" not in reg["features_used"]
    assert reg["metrics"]["r2"] > 0.9

    clust = run_predictive_model(df, "clustering", "kmeans", ["x1", "x2"], n_clusters=3)
    assert clust["available"] is True
    assert len(clust["cluster_distribution"]) == 3


def test_chart_builder_avoids_misleading_pie():
    df = pd.DataFrame({"cat": [f"Item_{i}" for i in range(15)], "val": list(range(15))})
    ch = build_plotly_chart(df, chart_type="pie", x_column="cat", y_column="val")
    # Automatically switches >8 category pie to horizontal_bar
    assert ch["chart_type"] == "horizontal_bar"
    assert len(ch["plotly_figure"]["data"]) >= 1
