import warnings
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from scipy import stats

from app.analytics.profiling import detect_semantic_type


def _sf(val: Any) -> Optional[float]:
    if val is None:
        return None
    try:
        f = float(val)
        if np.isnan(f) or np.isinf(f):
            return None
        return round(f, 4)
    except Exception:
        return None


def _describe_distribution(skew: Optional[float], kurt: Optional[float]) -> str:
    if skew is None:
        return "Insufficient variance to characterize distribution."
    parts = []
    if abs(skew) < 0.5:
        parts.append("approximately symmetric")
    elif skew >= 0.5:
        parts.append("positively (right) skewed")
    else:
        parts.append("negatively (left) skewed")
    if kurt is not None:
        if kurt > 1.0:
            parts.append("heavy-tailed (leptokurtic)")
        elif kurt < -1.0:
            parts.append("light-tailed (platykurtic)")
        else:
            parts.append("mesokurtic tail weight")
    return ", ".join(parts).capitalize() + "."


def run_automated_eda(df: pd.DataFrame) -> Dict[str, Any]:
    """Run comprehensive automated Exploratory Data Analysis on actual DataFrame values."""
    n_rows = int(len(df))
    numerical_analysis: List[Dict[str, Any]] = []
    categorical_analysis: List[Dict[str, Any]] = []
    datetime_analysis: List[Dict[str, Any]] = []
    skipped_metrics: List[Dict[str, str]] = []

    numeric_cols: List[str] = []
    categorical_cols: List[str] = []
    datetime_cols: List[str] = []

    for col in df.columns:
        sem = detect_semantic_type(df[col], str(col), n_rows)
        stype = sem["semantic_type"]
        if stype == "numeric":
            numeric_cols.append(str(col))
        elif stype in {"categorical", "boolean"}:
            categorical_cols.append(str(col))
        elif stype == "datetime":
            datetime_cols.append(str(col))

    # 1. Numerical analysis
    for col in numeric_cols:
        raw_s = df[col]
        if pd.api.types.is_numeric_dtype(raw_s):
            s = raw_s.dropna().astype(float)
        else:
            s = pd.to_numeric(
                raw_s.astype(str).str.replace(r"[\$\€\£\¥,\s%]", "", regex=True), errors="coerce"
            ).dropna()

        if len(s) == 0:
            skipped_metrics.append({"column": col, "reason": "No valid non-null numeric observations."})
            continue

        q1 = float(s.quantile(0.25))
        median = float(s.quantile(0.50))
        q3 = float(s.quantile(0.75))
        iqr = q3 - q1
        mn = float(s.min())
        mx = float(s.max())
        modes = s.mode()
        mode_val = _sf(modes.iloc[0]) if len(modes) > 0 else None

        skew_val = _sf(s.skew()) if len(s) >= 3 and s.std() > 0 else None
        kurt_val = _sf(s.kurtosis()) if len(s) >= 4 and s.std() > 0 else None
        if len(s) < 4 or s.std() == 0:
            skipped_metrics.append(
                {"column": col, "reason": "Skewness/kurtosis require at least 4 observations with non-zero variance."}
            )

        numerical_analysis.append(
            {
                "column": col,
                "count": int(len(s)),
                "missing_count": int(n_rows - len(s)),
                "mean": _sf(s.mean()),
                "median": _sf(median),
                "mode": mode_val,
                "min": _sf(mn),
                "max": _sf(mx),
                "range": _sf(mx - mn),
                "variance": _sf(s.var(ddof=1)) if len(s) > 1 else 0.0,
                "std": _sf(s.std(ddof=1)) if len(s) > 1 else 0.0,
                "q1": _sf(q1),
                "q3": _sf(q3),
                "iqr": _sf(iqr),
                "skewness": skew_val,
                "kurtosis": kurt_val,
                "percentiles": {
                    "p5": _sf(s.quantile(0.05)),
                    "p10": _sf(s.quantile(0.10)),
                    "p25": _sf(q1),
                    "p50": _sf(median),
                    "p75": _sf(q3),
                    "p90": _sf(s.quantile(0.90)),
                    "p95": _sf(s.quantile(0.95)),
                    "p99": _sf(s.quantile(0.99)),
                },
                "distribution_summary": _describe_distribution(skew_val, kurt_val),
            }
        )

    # 2. Categorical analysis
    for col in categorical_cols:
        s = df[col].dropna().astype(str)
        if len(s) == 0:
            continue
        vc = s.value_counts()
        unique_cnt = int(len(vc))
        high_card = unique_cnt > 30
        top_items = [
            {
                "category": str(k),
                "count": int(v),
                "percentage": round((int(v) / len(s)) * 100, 2),
            }
            for k, v in vc.head(15).items()
        ]
        bottom_items = [
            {
                "category": str(k),
                "count": int(v),
                "percentage": round((int(v) / len(s)) * 100, 2),
            }
            for k, v in vc.tail(5).items()
        ]
        categorical_analysis.append(
            {
                "column": col,
                "count": int(len(s)),
                "unique_categories": unique_cnt,
                "most_frequent": top_items[0] if top_items else None,
                "least_frequent": bottom_items[-1] if bottom_items else None,
                "top_distribution": top_items,
                "least_distribution": bottom_items,
                "high_cardinality_warning": high_card,
                "warning_message": (
                    f"High cardinality ({unique_cnt} unique values); charts aggregate to top categories."
                    if high_card
                    else None
                ),
            }
        )

    # 3. Datetime analysis
    for col in datetime_cols:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            dt = pd.to_datetime(df[col], errors="coerce").dropna()
        if len(dt) < 2:
            skipped_metrics.append({"column": col, "reason": "Insufficient valid datetime entries for temporal analysis."})
            continue

        dt_sorted = dt.sort_values()
        span_days = int((dt_sorted.max() - dt_sorted.min()).days)
        monthly = dt_sorted.dt.to_period("M").value_counts().sort_index()
        dow = dt_sorted.dt.day_name().value_counts()
        has_time = bool((dt_sorted.dt.hour != 0).any())

        entry: Dict[str, Any] = {
            "column": col,
            "valid_count": int(len(dt)),
            "min_date": dt_sorted.min().isoformat(),
            "max_date": dt_sorted.max().isoformat(),
            "span_days": span_days,
            "monthly_record_counts": [
                {"period": str(p), "count": int(c)} for p, c in monthly.tail(36).items()
            ],
            "day_of_week_distribution": [
                {"day": str(d), "count": int(c)} for d, c in dow.items()
            ],
        }

        if span_days >= 14:
            weekly = dt_sorted.dt.to_period("W").value_counts().sort_index()
            entry["weekly_record_counts"] = [
                {"period": str(p), "count": int(c)} for p, c in weekly.tail(26).items()
            ]
        if span_days >= 180:
            quarterly = dt_sorted.dt.to_period("Q").value_counts().sort_index()
            yearly = dt_sorted.dt.to_period("Y").value_counts().sort_index()
            entry["quarterly_record_counts"] = [
                {"period": str(p), "count": int(c)} for p, c in quarterly.items()
            ]
            entry["yearly_record_counts"] = [
                {"period": str(p), "count": int(c)} for p, c in yearly.items()
            ]
        if has_time:
            hourly = dt_sorted.dt.hour.value_counts().sort_index()
            entry["hourly_distribution"] = [
                {"hour": int(h), "count": int(c)} for h, c in hourly.items()
            ]

        # If there is a primary numeric metric, also compute monthly metric trends
        if numeric_cols:
            primary_num = numeric_cols[0]
            temp = pd.DataFrame({"dt": pd.to_datetime(df[col], errors="coerce"), "val": pd.to_numeric(df[primary_num], errors="coerce")}).dropna()
            if len(temp) >= 3:
                temp["period"] = temp["dt"].dt.to_period("M")
                agg = temp.groupby("period")["val"].agg(["sum", "mean", "count"]).reset_index().sort_values("period")
                entry["primary_metric_trend"] = {
                    "metric": primary_num,
                    "points": [
                        {
                            "period": str(r["period"]),
                            "sum": _sf(r["sum"]),
                            "mean": _sf(r["mean"]),
                            "count": int(r["count"]),
                        }
                        for _, r in agg.tail(36).iterrows()
                    ],
                }

        datetime_analysis.append(entry)

    # 4. Relationship analysis (Group-by & Categorical-Numerical ANOVA)
    relationships: List[Dict[str, Any]] = []
    for cat_col in categorical_cols[:4]:
        uniq = df[cat_col].dropna().nunique()
        if not (2 <= uniq <= 20):
            continue
        for num_col in numeric_cols[:4]:
            sub = df[[cat_col, num_col]].copy()
            sub[num_col] = pd.to_numeric(sub[num_col], errors="coerce")
            sub = sub.dropna()
            if len(sub) < 6:
                continue
            grp = (
                sub.groupby(sub[cat_col].astype(str))[num_col]
                .agg(["count", "mean", "median", "sum", "std"])
                .sort_values("mean", ascending=False)
                .head(12)
            )
            groups_arrays = [g[num_col].values for _, g in sub.groupby(sub[cat_col].astype(str)) if len(g) >= 2]
            p_val = None
            f_stat = None
            if len(groups_arrays) >= 2:
                try:
                    f_res, p_res = stats.f_oneway(*groups_arrays)
                    f_stat = _sf(f_res)
                    p_val = _sf(p_res)
                except Exception:
                    pass
            relationships.append(
                {
                    "categorical_column": cat_col,
                    "numeric_column": num_col,
                    "anova_f_stat": f_stat,
                    "anova_p_value": p_val,
                    "statistically_significant": bool(p_val is not None and p_val < 0.05),
                    "group_summary": [
                        {
                            "group": str(idx),
                            "count": int(row["count"]),
                            "mean": _sf(row["mean"]),
                            "median": _sf(row["median"]),
                            "sum": _sf(row["sum"]),
                            "std": _sf(row["std"]),
                        }
                        for idx, row in grp.iterrows()
                    ],
                }
            )

    # 5. Cross-tabulation between top two categorical columns
    cross_tabs: List[Dict[str, Any]] = []
    eligible_cats = [c for c in categorical_cols if 2 <= df[c].dropna().nunique() <= 10]
    if len(eligible_cats) >= 2:
        c1, c2 = eligible_cats[0], eligible_cats[1]
        ct = pd.crosstab(df[c1].fillna("Missing").astype(str), df[c2].fillna("Missing").astype(str))
        chi2_p = None
        try:
            _, p_v, _, _ = stats.chi2_contingency(ct)
            chi2_p = _sf(p_v)
        except Exception:
            pass
        cross_tabs.append(
            {
                "row_column": c1,
                "col_column": c2,
                "chi2_p_value": chi2_p,
                "columns": [str(c) for c in ct.columns],
                "rows": [
                    {"row_label": str(idx), "values": {str(c): int(ct.loc[idx, c]) for c in ct.columns}}
                    for idx in ct.index
                ],
            }
        )

    return {
        "summary": {
            "rows_analyzed": n_rows,
            "numeric_columns_count": len(numeric_cols),
            "categorical_columns_count": len(categorical_cols),
            "datetime_columns_count": len(datetime_cols),
        },
        "numeric_columns": numeric_cols,
        "categorical_columns": categorical_cols,
        "datetime_columns": datetime_cols,
        "numerical_analysis": numerical_analysis,
        "categorical_analysis": categorical_analysis,
        "datetime_analysis": datetime_analysis,
        "group_relationships": relationships,
        "cross_tabulations": cross_tabs,
        "skipped_metrics": skipped_metrics,
    }
