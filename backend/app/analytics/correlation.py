from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from scipy import stats


def compute_correlations(df: pd.DataFrame, max_cols: int = 25) -> Dict[str, Any]:
    """
    Compute Pearson, Spearman, and Kendall correlation matrices for numeric columns.
    Includes explicit causation disclaimer and strength categorization.
    """
    numeric_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c]) and df[c].dropna().nunique() > 1]
    if len(numeric_cols) < 2:
        return {
            "available": False,
            "reason": "At least two non-constant numeric columns are required for correlation analysis.",
            "columns": numeric_cols,
            "causation_note": "Correlation measures statistical association, never causation.",
        }

    cols = numeric_cols[:max_cols]
    sub = df[cols].apply(pd.to_numeric, errors="coerce")

    pearson_mat = sub.corr(method="pearson")
    spearman_mat = sub.corr(method="spearman")
    kendall_mat = sub.corr(method="kendall") if len(sub) <= 10000 and len(cols) <= 15 else None

    def _mat_to_dict(mat: pd.DataFrame) -> List[List[Optional[float]]]:
        rows = []
        for r in mat.index:
            rows.append([None if pd.isna(mat.loc[r, c]) else round(float(mat.loc[r, c]), 4) for c in mat.columns])
        return rows

    strong_positive: List[Dict[str, Any]] = []
    strong_negative: List[Dict[str, Any]] = []
    weak_pairs: List[Dict[str, Any]] = []

    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            c1, c2 = cols[i], cols[j]
            r_val = pearson_mat.loc[c1, c2]
            s_val = spearman_mat.loc[c1, c2]
            if pd.isna(r_val):
                continue
            r_f = round(float(r_val), 4)
            s_f = round(float(s_val), 4) if not pd.isna(s_val) else None

            pair_df = sub[[c1, c2]].dropna()
            p_val = None
            if len(pair_df) >= 3:
                try:
                    _, pv = stats.pearsonr(pair_df[c1], pair_df[c2])
                    p_val = round(float(pv), 6) if not np.isnan(pv) else None
                except Exception:
                    pass

            entry = {
                "column_a": str(c1),
                "column_b": str(c2),
                "pearson_r": r_f,
                "spearman_rho": s_f,
                "p_value": p_val,
                "sample_size": int(len(pair_df)),
            }

            if r_f >= 0.5:
                entry["interpretation"] = (
                    f"Strong positive linear association (r={r_f:.3f}): higher '{c1}' tends to co-occur with higher '{c2}'. "
                    "Note: association does not establish causation."
                )
                strong_positive.append(entry)
            elif r_f <= -0.5:
                entry["interpretation"] = (
                    f"Strong negative linear association (r={r_f:.3f}): higher '{c1}' tends to co-occur with lower '{c2}'. "
                    "Note: association does not establish causation."
                )
                strong_negative.append(entry)
            elif abs(r_f) < 0.2:
                entry["interpretation"] = f"Weak or negligible linear correlation (r={r_f:.3f}) between '{c1}' and '{c2}'."
                weak_pairs.append(entry)

    strong_positive.sort(key=lambda x: abs(x["pearson_r"]), reverse=True)
    strong_negative.sort(key=lambda x: abs(x["pearson_r"]), reverse=True)

    return {
        "available": True,
        "columns": [str(c) for c in cols],
        "pearson": _mat_to_dict(pearson_mat),
        "spearman": _mat_to_dict(spearman_mat),
        "kendall": _mat_to_dict(kendall_mat) if kendall_mat is not None else None,
        "strong_positive": strong_positive,
        "strong_negative": strong_negative,
        "weak_relationships": weak_pairs[:15],
        "causation_note": (
            "Correlation quantifies statistical co-movement between variables and must never be interpreted as proof of causation."
        ),
    }
