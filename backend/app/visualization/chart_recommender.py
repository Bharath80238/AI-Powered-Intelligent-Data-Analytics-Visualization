from typing import Any, Dict, List

import pandas as pd

from app.analytics.profiling import detect_semantic_type
from app.visualization.plotly_builder import build_plotly_chart


def recommend_charts(df: pd.DataFrame, max_charts: int = 6) -> List[Dict[str, Any]]:
    """
    Intelligently recommend and build appropriate Plotly visualizations
    based on actual column semantic types, cardinality, and analytical purpose.
    """
    n_rows = len(df)
    numeric_cols: List[str] = []
    categorical_cols: List[str] = []
    datetime_cols: List[str] = []

    for col in df.columns:
        sem = detect_semantic_type(df[col], str(col), n_rows)
        st = sem["semantic_type"]
        if st == "numeric":
            numeric_cols.append(str(col))
        elif st in {"categorical", "boolean"} and df[col].nunique(dropna=True) >= 2:
            categorical_cols.append(str(col))
        elif st == "datetime":
            datetime_cols.append(str(col))

    specs: List[Dict[str, Any]] = []

    # 1. Time series trend if datetime + numeric exist
    if datetime_cols and numeric_cols:
        specs.append(
            {
                "chart_type": "area",
                "x_column": datetime_cols[0],
                "y_column": numeric_cols[0],
                "aggregation": "sum",
                "title": f"{numeric_cols[0]} Over Time ({datetime_cols[0]})",
            }
        )

    # 2. Primary categorical vs numeric breakdown
    if categorical_cols and numeric_cols:
        cat = categorical_cols[0]
        uniq = df[cat].nunique(dropna=True)
        ctype = "donut" if uniq <= 6 else "horizontal_bar"
        specs.append(
            {
                "chart_type": ctype,
                "x_column": cat,
                "y_column": numeric_cols[0],
                "aggregation": "sum",
                "title": f"{numeric_cols[0]} by {cat}",
            }
        )

    # 3. Distribution of primary numeric column
    if numeric_cols:
        specs.append(
            {
                "chart_type": "histogram",
                "x_column": numeric_cols[0],
                "title": f"Distribution of {numeric_cols[0]}",
            }
        )

    # 4. Box plot comparing numeric across category
    if categorical_cols and numeric_cols:
        cat_for_box = categorical_cols[1] if len(categorical_cols) > 1 else categorical_cols[0]
        specs.append(
            {
                "chart_type": "box",
                "x_column": cat_for_box,
                "y_column": numeric_cols[0],
                "title": f"{numeric_cols[0]} Spread by {cat_for_box}",
            }
        )

    # 5. Scatter relationship or correlation heatmap
    if len(numeric_cols) >= 2:
        specs.append(
            {
                "chart_type": "scatter",
                "x_column": numeric_cols[0],
                "y_column": numeric_cols[1],
                "color_column": categorical_cols[0] if categorical_cols and df[categorical_cols[0]].nunique() <= 8 else None,
                "title": f"{numeric_cols[1]} vs {numeric_cols[0]}",
            }
        )
    if len(numeric_cols) >= 3:
        specs.append(
            {
                "chart_type": "correlation_matrix",
                "title": "Correlation Matrix Heatmap",
            }
        )

    # 6. Additional categorical bar if no numeric columns
    if not numeric_cols and categorical_cols:
        for cat in categorical_cols[:3]:
            specs.append(
                {
                    "chart_type": "bar",
                    "x_column": cat,
                    "aggregation": "count",
                    "title": f"Category Counts: {cat}",
                }
            )

    charts: List[Dict[str, Any]] = []
    for sp in specs[:max_charts]:
        try:
            built = build_plotly_chart(df, **sp)
            built["spec"] = sp
            charts.append(built)
        except Exception:
            continue

    return charts
