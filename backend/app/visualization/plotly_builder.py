import json
import warnings
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


PALETTE = ["#6366f1", "#22d3ee", "#10b981", "#f59e0b", "#ec4899", "#8b5cf6", "#14b8a6", "#f97316"]


def _fig_to_dict(fig: go.Figure) -> Dict[str, Any]:
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(15,23,42,0.45)",
        font=dict(family="Inter, sans-serif", size=12, color="#e2e8f0"),
        margin=dict(l=48, r=24, t=56, b=48),
        colorway=PALETTE,
        hovermode="closest",
        autosize=True,
    )
    return json.loads(fig.to_json())


def build_plotly_chart(
    df: pd.DataFrame,
    chart_type: str,
    x_column: Optional[str] = None,
    y_column: Optional[str] = None,
    color_column: Optional[str] = None,
    size_column: Optional[str] = None,
    aggregation: str = "none",
    title: Optional[str] = None,
    x_label: Optional[str] = None,
    y_label: Optional[str] = None,
    top_n: int = 25,
) -> Dict[str, Any]:
    """Generate a Plotly figure specification from actual DataFrame data plus an analytical explanation."""
    if df.empty:
        raise ValueError("Dataset is empty after filtering; no chart can be rendered.")

    work = df.copy()
    if len(work) > 15000 and chart_type in {"scatter", "bubble", "box", "violin"}:
        work = work.sample(15000, random_state=42)

    resolved_type = chart_type
    explanation = ""

    def _agg_df(cat_col: str, val_col: Optional[str], agg: str) -> pd.DataFrame:
        if val_col and val_col in work.columns and agg != "none":
            s_val = pd.to_numeric(work[val_col], errors="coerce")
            tmp = pd.DataFrame({cat_col: work[cat_col].fillna("Missing").astype(str), val_col: s_val}).dropna()
            grouped = getattr(tmp.groupby(cat_col)[val_col], agg)().reset_index()
            grouped = grouped.sort_values(val_col, ascending=False).head(top_n)
            return grouped
        elif val_col and val_col in work.columns and agg == "none":
            # Default aggregation for categorical x vs numeric y if repeated categories exist
            if work[cat_col].nunique() < len(work) * 0.7:
                s_val = pd.to_numeric(work[val_col], errors="coerce")
                tmp = pd.DataFrame({cat_col: work[cat_col].fillna("Missing").astype(str), val_col: s_val}).dropna()
                grouped = tmp.groupby(cat_col)[val_col].sum().reset_index().sort_values(val_col, ascending=False).head(top_n)
                return grouped
            return work[[cat_col, val_col]].dropna().head(top_n)
        else:
            vc = work[cat_col].fillna("Missing").astype(str).value_counts().head(top_n).reset_index()
            vc.columns = [cat_col, "count"]
            return vc

    # Guard against misleading pie/donut charts with too many categories
    if resolved_type in {"pie", "donut"} and x_column and x_column in work.columns:
        uniq_cnt = work[x_column].nunique(dropna=True)
        if uniq_cnt > 8:
            resolved_type = "horizontal_bar"
            explanation = (
                f"Switched from pie/donut to horizontal bar chart because '{x_column}' has {uniq_cnt} categories "
                "(pie charts become hard to read above 7-8 slices). "
            )

    if resolved_type == "correlation_matrix":
        num_cols = [c for c in work.columns if pd.api.types.is_numeric_dtype(work[c]) and work[c].nunique() > 1][:18]
        if len(num_cols) < 2:
            raise ValueError("At least 2 numeric columns are required for a correlation matrix.")
        corr = work[num_cols].corr().round(3)
        fig = px.imshow(
            corr,
            text_auto=".2f",
            color_continuous_scale="RdBu_r",
            zmin=-1,
            zmax=1,
            title=title or "Numeric Correlation Matrix (Pearson r)",
        )
        explanation += f"Displays pairwise Pearson correlations across {len(num_cols)} numeric columns. Values near +1 or -1 indicate strong linear association (not causation)."

    elif resolved_type in {"bar", "horizontal_bar"}:
        if not x_column or x_column not in work.columns:
            raise ValueError("Valid X column is required for bar chart.")
        agg_mode = "count" if not y_column else (aggregation if aggregation != "none" else "sum")
        plot_df = _agg_df(x_column, y_column, agg_mode)
        metric_col = y_column if y_column and y_column in plot_df.columns else "count"
        chart_title = title or f"{metric_col} ({agg_mode}) by {x_column}"
        if resolved_type == "horizontal_bar":
            plot_df = plot_df.sort_values(metric_col, ascending=True)
            fig = px.bar(
                plot_df,
                x=metric_col,
                y=x_column,
                orientation="h",
                title=chart_title,
                labels={x_column: x_label or x_column, metric_col: y_label or metric_col},
                color=metric_col,
                color_continuous_scale="Viridis",
            )
        else:
            fig = px.bar(
                plot_df,
                x=x_column,
                y=metric_col,
                title=chart_title,
                labels={x_column: x_label or x_column, metric_col: y_label or metric_col},
                color=x_column,
            )
            fig.update_layout(showlegend=False)
        top_row = plot_df.sort_values(metric_col, ascending=False).iloc[0]
        explanation += f"Compares '{metric_col}' ({agg_mode}) across top {len(plot_df)} categories of '{x_column}'. Highest value is '{top_row[x_column]}' ({top_row[metric_col]:,.2f})."

    elif resolved_type in {"pie", "donut"}:
        if not x_column or x_column not in work.columns:
            raise ValueError("Valid category column is required for pie/donut chart.")
        agg_mode = "count" if not y_column else (aggregation if aggregation != "none" else "sum")
        plot_df = _agg_df(x_column, y_column, agg_mode)
        metric_col = y_column if y_column and y_column in plot_df.columns else "count"
        hole = 0.45 if resolved_type == "donut" else 0.0
        fig = px.pie(
            plot_df,
            names=x_column,
            values=metric_col,
            hole=hole,
            title=title or f"Share of {metric_col} by {x_column}",
        )
        explanation += f"Shows proportional share of '{metric_col}' across {len(plot_df)} categories of '{x_column}'."

    elif resolved_type in {"line", "area"}:
        if not x_column or x_column not in work.columns:
            raise ValueError("Valid X/date column is required for line/area chart.")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            dt_try = pd.to_datetime(work[x_column], errors="coerce")
        if dt_try.notna().mean() >= 0.7:
            work[x_column] = dt_try
            work = work.dropna(subset=[x_column]).sort_values(x_column)

        if y_column and y_column in work.columns:
            work[y_column] = pd.to_numeric(work[y_column], errors="coerce")
            agg_mode = aggregation if aggregation != "none" else "sum"
            if pd.api.types.is_datetime64_any_dtype(work[x_column]) and len(work) > 120:
                work["_period"] = work[x_column].dt.to_period("M").dt.to_timestamp()
                plot_df = getattr(work.groupby("_period")[y_column], agg_mode)().reset_index().rename(columns={"_period": x_column})
            elif work[x_column].duplicated().any():
                plot_df = getattr(work.groupby(x_column)[y_column], agg_mode)().reset_index().sort_values(x_column)
            else:
                plot_df = work[[x_column, y_column]].dropna().sort_values(x_column)
            y_col = y_column
        else:
            plot_df = work[x_column].value_counts().sort_index().reset_index()
            plot_df.columns = [x_column, "count"]
            y_col = "count"

        chart_title = title or f"{y_col} Trend over {x_column}"
        if resolved_type == "area":
            fig = px.area(
                plot_df,
                x=x_column,
                y=y_col,
                title=chart_title,
                labels={x_column: x_label or x_column, y_col: y_label or y_col},
            )
        else:
            fig = px.line(
                plot_df,
                x=x_column,
                y=y_col,
                markers=len(plot_df) <= 60,
                title=chart_title,
                labels={x_column: x_label or x_column, y_col: y_label or y_col},
            )
        explanation += f"Tracks '{y_col}' progression across {len(plot_df)} ordered points of '{x_column}'."

    elif resolved_type == "histogram":
        col = x_column or y_column
        if not col or col not in work.columns:
            raise ValueError("Valid numeric column is required for histogram.")
        work[col] = pd.to_numeric(work[col], errors="coerce")
        clean_s = work[col].dropna()
        fig = px.histogram(
            work.dropna(subset=[col]),
            x=col,
            color=color_column if color_column in work.columns else None,
            nbins=min(40, max(10, int(np.sqrt(len(clean_s))))),
            marginal="box",
            title=title or f"Distribution of {col}",
            labels={col: x_label or col},
        )
        explanation += f"Frequency distribution of '{col}' (n={len(clean_s)}, mean={clean_s.mean():,.2f}, median={clean_s.median():,.2f})."

    elif resolved_type in {"box", "violin"}:
        val_col = y_column or x_column
        if not val_col or val_col not in work.columns:
            raise ValueError("Valid numeric column is required for box/violin plot.")
        work[val_col] = pd.to_numeric(work[val_col], errors="coerce")
        cat_col = x_column if (x_column and y_column and x_column in work.columns) else None
        if cat_col:
            top_cats = work[cat_col].astype(str).value_counts().head(12).index
            work = work[work[cat_col].astype(str).isin(top_cats)]
        if resolved_type == "violin":
            fig = px.violin(
                work.dropna(subset=[val_col]),
                x=cat_col,
                y=val_col,
                box=True,
                color=cat_col,
                title=title or f"{val_col} Distribution" + (f" by {cat_col}" if cat_col else ""),
            )
        else:
            fig = px.box(
                work.dropna(subset=[val_col]),
                x=cat_col,
                y=val_col,
                color=cat_col,
                title=title or f"{val_col} Box Plot" + (f" by {cat_col}" if cat_col else ""),
            )
        explanation += f"Visualizes median, quartiles, spread, and outliers for '{val_col}'" + (f" across '{cat_col}'." if cat_col else ".")

    elif resolved_type in {"scatter", "bubble"}:
        if not x_column or not y_column or x_column not in work.columns or y_column not in work.columns:
            raise ValueError("Valid X and Y numeric columns are required for scatter/bubble plot.")
        work[x_column] = pd.to_numeric(work[x_column], errors="coerce")
        work[y_column] = pd.to_numeric(work[y_column], errors="coerce")
        if size_column and size_column in work.columns:
            work[size_column] = pd.to_numeric(work[size_column], errors="coerce").clip(lower=0)
        plot_df = work.dropna(subset=[x_column, y_column])
        fig = px.scatter(
            plot_df,
            x=x_column,
            y=y_column,
            color=color_column if color_column in plot_df.columns else None,
            size=size_column if (resolved_type == "bubble" and size_column in plot_df.columns) else None,
            opacity=0.78,
            title=title or f"{y_column} vs {x_column}",
            labels={x_column: x_label or x_column, y_column: y_label or y_column},
        )
        r_val = plot_df[x_column].corr(plot_df[y_column])
        r_str = f"{r_val:.3f}" if not pd.isna(r_val) else "N/A"
        explanation += f"Plots {len(plot_df)} observations comparing '{y_column}' against '{x_column}' (Pearson r={r_str})."

    elif resolved_type == "heatmap":
        if not x_column or not y_column or x_column not in work.columns or y_column not in work.columns:
            raise ValueError("Valid X and Y columns are required for heatmap.")
        top_x = work[x_column].astype(str).value_counts().head(12).index
        top_y = work[y_column].astype(str).value_counts().head(12).index
        sub = work[work[x_column].astype(str).isin(top_x) & work[y_column].astype(str).isin(top_y)]
        if size_column and size_column in sub.columns:
            sub[size_column] = pd.to_numeric(sub[size_column], errors="coerce")
            piv = sub.pivot_table(index=y_column, columns=x_column, values=size_column, aggfunc="mean").fillna(0)
        else:
            piv = pd.crosstab(sub[y_column].astype(str), sub[x_column].astype(str))
        fig = px.imshow(
            piv,
            text_auto=True,
            color_continuous_scale="Blues",
            title=title or f"Heatmap: {y_column} vs {x_column}",
        )
        explanation += f"2D intensity matrix across '{x_column}' and '{y_column}'."

    elif resolved_type == "treemap":
        if not x_column or x_column not in work.columns:
            raise ValueError("Valid category column required for treemap.")
        agg_mode = "count" if not y_column else (aggregation if aggregation != "none" else "sum")
        plot_df = _agg_df(x_column, y_column, agg_mode)
        val_col = y_column if y_column and y_column in plot_df.columns else "count"
        plot_df = plot_df[plot_df[val_col] > 0]
        fig = px.treemap(
            plot_df,
            path=[x_column],
            values=val_col,
            title=title or f"Treemap of {val_col} by {x_column}",
        )
        explanation += f"Hierarchical area breakdown of '{val_col}' by '{x_column}'."

    elif resolved_type == "funnel":
        if not x_column or x_column not in work.columns:
            raise ValueError("Valid stage column required for funnel chart.")
        agg_mode = "count" if not y_column else (aggregation if aggregation != "none" else "sum")
        plot_df = _agg_df(x_column, y_column, agg_mode)
        val_col = y_column if y_column and y_column in plot_df.columns else "count"
        fig = px.funnel(plot_df, x=val_col, y=x_column, title=title or f"Funnel of {val_col} by {x_column}")
        explanation += f"Stage-by-stage drop-off / magnitude comparison across '{x_column}'."

    elif resolved_type == "waterfall":
        if not x_column or not y_column or x_column not in work.columns or y_column not in work.columns:
            raise ValueError("Valid X category and Y numeric columns required for waterfall chart.")
        plot_df = _agg_df(x_column, y_column, aggregation if aggregation != "none" else "sum").head(15)
        fig = go.Figure(
            go.Waterfall(
                x=plot_df[x_column].tolist(),
                y=plot_df[y_column].tolist(),
                connector={"line": {"color": "rgba(148, 163, 184, 0.4)"}},
            )
        )
        fig.update_layout(title=title or f"Waterfall Contribution of {y_column} by {x_column}")
        explanation += f"Cumulative contribution breakdown of '{y_column}' across '{x_column}'."

    elif resolved_type == "geo_map":
        lat_candidates = [c for c in work.columns if c.lower() in {"lat", "latitude"}]
        lon_candidates = [c for c in work.columns if c.lower() in {"lon", "lng", "longitude"}]
        if lat_candidates and lon_candidates:
            lat_c, lon_c = lat_candidates[0], lon_candidates[0]
            fig = px.scatter_geo(
                work.dropna(subset=[lat_c, lon_c]).head(2000),
                lat=lat_c,
                lon=lon_c,
                color=color_column if color_column in work.columns else None,
                title=title or "Geographic Distribution",
            )
            explanation += f"Plots geographic coordinates from '{lat_c}' and '{lon_c}'."
        elif x_column and x_column in work.columns:
            agg_mode = "count" if not y_column else (aggregation if aggregation != "none" else "sum")
            plot_df = _agg_df(x_column, y_column, agg_mode)
            val_col = y_column if y_column and y_column in plot_df.columns else "count"
            fig = px.choropleth(
                plot_df,
                locations=x_column,
                locationmode="country names",
                color=val_col,
                title=title or f"Geographic Map: {val_col} by {x_column}",
            )
            explanation += f"Choropleth map of '{val_col}' by '{x_column}'."
        else:
            raise ValueError("Valid latitude/longitude or country column required for geographic map.")
    else:
        raise ValueError(f"Unsupported chart type: {chart_type}")

    return {
        "chart_type": resolved_type,
        "title": title or fig.layout.title.text or f"{resolved_type.title()} Chart",
        "plotly_figure": _fig_to_dict(fig),
        "explanation": explanation.strip(),
    }
