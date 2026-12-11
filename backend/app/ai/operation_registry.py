import warnings
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from app.analytics.anomaly_detection import detect_anomalies
from app.analytics.correlation import compute_correlations
from app.analytics.data_quality import assess_data_quality
from app.analytics.eda import run_automated_eda
from app.analytics.forecasting import run_time_series_analysis
from app.analytics.profiling import profile_dataset
from app.visualization.plotly_builder import build_plotly_chart


APPROVED_OPERATIONS = {
    "dataset_overview",
    "column_stats",
    "group_aggregation",
    "top_records",
    "correlation_analysis",
    "anomaly_scan",
    "trend_growth",
    "forecast_series",
    "generate_chart",
    "dataset_limitations",
}


def execute_validated_operation(
    df: pd.DataFrame,
    operation: str,
    params: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Controlled analytical operation registry.
    Validates operation name, column existence, and resource bounds before executing.
    Never executes arbitrary Python or shell code.
    """
    if operation not in APPROVED_OPERATIONS:
        raise ValueError(f"Operation '{operation}' is not in the approved analytical registry.")

    cols = list(df.columns)

    def _check_col(c: Optional[str]) -> Optional[str]:
        if c and c in cols:
            return c
        if c:
            # Case-insensitive match
            lower_map = {str(col).lower(): str(col) for col in cols}
            return lower_map.get(str(c).lower())
        return None

    if operation == "dataset_overview":
        prof = profile_dataset(df)
        qual = assess_data_quality(df)
        return {
            "operation": operation,
            "row_count": prof["row_count"],
            "column_count": prof["column_count"],
            "missing_pct": prof["missing_pct"],
            "duplicate_rows": prof["duplicate_rows"],
            "quality_score": qual["quality_score"],
            "quality_grade": qual["grade"],
            "type_distribution": prof["type_distribution"],
            "columns": [
                {"name": c["name"], "type": c["semantic_type"], "missing_pct": c["missing_pct"], "unique": c["unique_count"]}
                for c in prof["columns"]
            ],
        }

    elif operation == "column_stats":
        col = _check_col(params.get("column"))
        if not col:
            # Summarize all numeric columns if no single column specified
            eda = run_automated_eda(df)
            return {
                "operation": operation,
                "numerical_summary": eda["numerical_analysis"][:6],
                "categorical_summary": [
                    {"column": c["column"], "unique": c["unique_categories"], "most_frequent": c["most_frequent"]}
                    for c in eda["categorical_analysis"][:6]
                ],
            }
        s = df[col]
        if pd.api.types.is_numeric_dtype(s):
            num = s.dropna()
            return {
                "operation": operation,
                "column": col,
                "dtype": "numeric",
                "count": int(len(num)),
                "missing": int(s.isna().sum()),
                "mean": round(float(num.mean()), 4) if len(num) else None,
                "median": round(float(num.median()), 4) if len(num) else None,
                "std": round(float(num.std()), 4) if len(num) > 1 else None,
                "min": round(float(num.min()), 4) if len(num) else None,
                "max": round(float(num.max()), 4) if len(num) else None,
                "sum": round(float(num.sum()), 4) if len(num) else None,
            }
        vc = s.dropna().astype(str).value_counts().head(10)
        return {
            "operation": operation,
            "column": col,
            "dtype": "categorical",
            "count": int(s.notna().sum()),
            "missing": int(s.isna().sum()),
            "unique_values": int(s.nunique(dropna=True)),
            "top_values": [{"value": str(k), "count": int(v)} for k, v in vc.items()],
        }

    elif operation == "group_aggregation":
        grp_col = _check_col(params.get("group_by"))
        val_col = _check_col(params.get("metric"))
        agg = params.get("agg", "sum")
        if agg not in {"sum", "mean", "median", "count", "min", "max"}:
            agg = "sum"
        ascending = bool(params.get("ascending", False))
        limit = min(int(params.get("limit", 10)), 25)

        if not grp_col:
            cat_cols = [c for c in cols if not pd.api.types.is_numeric_dtype(df[c]) and 2 <= df[c].nunique() <= 50]
            grp_col = cat_cols[0] if cat_cols else cols[0]

        if val_col and pd.api.types.is_numeric_dtype(df[val_col]):
            res = getattr(df.groupby(df[grp_col].fillna("Missing").astype(str))[val_col], agg)()
            res = res.sort_values(ascending=ascending).head(limit)
            rows = [{"group": str(k), "value": round(float(v), 4)} for k, v in res.items()]
            chart = build_plotly_chart(
                df,
                chart_type="horizontal_bar" if len(rows) > 6 else "bar",
                x_column=grp_col,
                y_column=val_col,
                aggregation=agg,
                top_n=limit,
                title=f"{val_col} ({agg}) by {grp_col}",
            )
            return {
                "operation": operation,
                "group_by": grp_col,
                "metric": val_col,
                "aggregation": agg,
                "results": rows,
                "chart": chart,
            }
        else:
            vc = df[grp_col].fillna("Missing").astype(str).value_counts(ascending=ascending).head(limit)
            rows = [{"group": str(k), "count": int(v)} for k, v in vc.items()]
            chart = build_plotly_chart(
                df,
                chart_type="bar",
                x_column=grp_col,
                aggregation="count",
                top_n=limit,
                title=f"Record Count by {grp_col}",
            )
            return {"operation": operation, "group_by": grp_col, "aggregation": "count", "results": rows, "chart": chart}

    elif operation == "top_records":
        sort_col = _check_col(params.get("sort_by"))
        ascending = bool(params.get("ascending", False))
        limit = min(int(params.get("limit", 10)), 25)
        if not sort_col:
            num_cols = [c for c in cols if pd.api.types.is_numeric_dtype(df[c])]
            sort_col = num_cols[0] if num_cols else cols[0]
        sorted_df = df.sort_values(by=sort_col, ascending=ascending, na_position="last").head(limit)
        records = sorted_df.replace({np.nan: None}).to_dict(orient="records")
        return {"operation": operation, "sort_by": sort_col, "ascending": ascending, "records": records}

    elif operation == "correlation_analysis":
        corr = compute_correlations(df)
        chart = None
        if corr.get("available"):
            try:
                chart = build_plotly_chart(df, chart_type="correlation_matrix")
            except Exception:
                chart = None
        return {"operation": operation, "correlation": corr, "chart": chart}

    elif operation == "anomaly_scan":
        method = params.get("method", "iqr")
        target = _check_col(params.get("column"))
        res = detect_anomalies(df, columns=[target] if target else None, method=method, max_records=15)
        return {"operation": operation, "anomaly_result": res}

    elif operation == "trend_growth":
        dt_col = _check_col(params.get("date_column"))
        val_col = _check_col(params.get("metric"))
        if not dt_col:
            for c in cols:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    if pd.api.types.is_datetime64_any_dtype(df[c]) or (
                        df[c].dtype == object and pd.to_datetime(df[c].dropna().head(20), errors="coerce").notna().mean() > 0.8
                    ):
                        dt_col = c
                        break
        if not val_col:
            num_cols = [c for c in cols if pd.api.types.is_numeric_dtype(df[c])]
            val_col = num_cols[0] if num_cols else None
        if not dt_col or not val_col:
            return {
                "operation": operation,
                "available": False,
                "reason": "Dataset lacks a valid datetime column paired with a numeric metric for trend/growth analysis.",
            }
        ts = run_time_series_analysis(df, dt_col, val_col, periods=3)
        chart = build_plotly_chart(df, chart_type="line", x_column=dt_col, y_column=val_col, aggregation="sum")
        return {"operation": operation, "time_series": ts, "chart": chart}

    elif operation == "forecast_series":
        dt_col = _check_col(params.get("date_column"))
        val_col = _check_col(params.get("metric"))
        periods = min(int(params.get("periods", 3)), 24)
        if not dt_col:
            for c in cols:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    if pd.api.types.is_datetime64_any_dtype(df[c]) or (
                        df[c].dtype == object and pd.to_datetime(df[c].dropna().head(20), errors="coerce").notna().mean() > 0.8
                    ):
                        dt_col = c
                        break
        if not val_col:
            num_cols = [c for c in cols if pd.api.types.is_numeric_dtype(df[c])]
            val_col = num_cols[0] if num_cols else None
        if not dt_col or not val_col:
            return {
                "operation": operation,
                "available": False,
                "reason": "Forecasting requires both a valid date/time column and a numeric target column.",
            }
        ts = run_time_series_analysis(df, dt_col, val_col, periods=periods)
        return {"operation": operation, "forecast_result": ts}

    elif operation == "generate_chart":
        ctype = params.get("chart_type", "bar")
        x_c = _check_col(params.get("x_column"))
        y_c = _check_col(params.get("y_column"))
        color_c = _check_col(params.get("color_column"))
        if not x_c and ctype != "correlation_matrix":
            x_c = cols[0]
        chart = build_plotly_chart(
            df,
            chart_type=ctype,
            x_column=x_c,
            y_column=y_c,
            color_column=color_c,
            aggregation=params.get("aggregation", "sum"),
            title=params.get("title"),
        )
        return {"operation": operation, "chart": chart}

    elif operation == "dataset_limitations":
        prof = profile_dataset(df)
        qual = assess_data_quality(df)
        limitations = []
        if prof["row_count"] < 50:
            limitations.append(f"Small sample size ({prof['row_count']} rows) limits statistical power and predictive modeling.")
        if prof["missing_pct"] > 5:
            limitations.append(f"Dataset has {prof['missing_pct']}% missing values overall, which may bias aggregations.")
        if prof["duplicate_rows"] > 0:
            limitations.append(f"{prof['duplicate_rows']} exact duplicate rows are present.")
        if prof["type_distribution"].get("datetime", 0) == 0:
            limitations.append("No datetime column detected; temporal trend and forecasting analyses are not possible.")
        if prof["type_distribution"].get("numeric", 0) < 2:
            limitations.append("Fewer than 2 numeric columns; correlation matrices and multivariate regression are limited.")
        if qual["severity_counts"]["high"] > 0:
            limitations.append(f"{qual['severity_counts']['high']} high-severity data quality issue(s) detected.")
        return {"operation": operation, "limitations": limitations, "quality_score": qual["quality_score"]}

    raise ValueError("Unhandled operation")
