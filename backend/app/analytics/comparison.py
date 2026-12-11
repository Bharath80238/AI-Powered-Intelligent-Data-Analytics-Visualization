from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from scipy import stats


def run_comparative_analysis(
    df: pd.DataFrame,
    group_column: str,
    metric_columns: List[str],
    groups: Optional[List[str]] = None,
    agg_func: str = "mean",
) -> Dict[str, Any]:
    """Compare categories, regions, periods, or groups across selected numeric metrics."""
    if group_column not in df.columns:
        return {"available": False, "reason": f"Group column '{group_column}' not found."}

    valid_metrics = [c for c in metric_columns if c in df.columns and pd.api.types.is_numeric_dtype(df[c])]
    if not valid_metrics:
        return {"available": False, "reason": "Select at least one valid numeric metric column."}

    work = df[[group_column] + valid_metrics].copy()
    work[group_column] = work[group_column].astype(str)
    if groups:
        target_set = {str(g) for g in groups}
        work = work[work[group_column].isin(target_set)]

    if work.empty:
        return {"available": False, "reason": "No matching records found for selected groups."}

    grouped = work.groupby(group_column)[valid_metrics].agg(agg_func)
    counts = work.groupby(group_column).size()

    rows = []
    for grp_name, r in grouped.iterrows():
        item: Dict[str, Any] = {"group": str(grp_name), "count": int(counts.loc[grp_name])}
        for m in valid_metrics:
            val = r[m]
            item[m] = None if pd.isna(val) else round(float(val), 4)
        rows.append(item)

    # Sort by first metric descending
    rows.sort(key=lambda x: (x[valid_metrics[0]] if x[valid_metrics[0]] is not None else -1e18), reverse=True)
    rows = rows[:30]

    # Pairwise or multi-group significance test on primary metric
    primary = valid_metrics[0]
    group_arrays = [g[primary].dropna().values for _, g in work.groupby(group_column) if len(g[primary].dropna()) >= 2]
    stat_test = None
    if len(group_arrays) == 2:
        try:
            t_stat, p_val = stats.ttest_ind(group_arrays[0], group_arrays[1], equal_var=False)
            stat_test = {
                "test": "Welch's t-test",
                "metric": primary,
                "statistic": round(float(t_stat), 4),
                "p_value": round(float(p_val), 6),
                "significant_at_0_05": bool(p_val < 0.05),
            }
        except Exception:
            pass
    elif len(group_arrays) > 2:
        try:
            f_stat, p_val = stats.f_oneway(*group_arrays)
            stat_test = {
                "test": "One-way ANOVA",
                "metric": primary,
                "statistic": round(float(f_stat), 4),
                "p_value": round(float(p_val), 6),
                "significant_at_0_05": bool(p_val < 0.05),
            }
        except Exception:
            pass

    return {
        "available": True,
        "group_column": group_column,
        "metric_columns": valid_metrics,
        "aggregation": agg_func,
        "comparison_table": rows,
        "statistical_test": stat_test,
    }


def compare_and_preview_merge(
    left_df: pd.DataFrame,
    right_df: pd.DataFrame,
    left_name: str,
    right_name: str,
    operation: str,
    left_on: Optional[str] = None,
    right_on: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Compare schemas of two datasets, recommend join keys, warn on dtype mismatches
    or many-to-many blowups, and preview the merge/concat result without mutating originals.
    """
    left_cols = set(left_df.columns)
    right_cols = set(right_df.columns)
    shared = sorted(left_cols & right_cols)

    join_recommendations = []
    for col in shared:
        l_dtype = str(left_df[col].dtype)
        r_dtype = str(right_df[col].dtype)
        l_uniq = left_df[col].nunique(dropna=True) / max(len(left_df), 1)
        r_uniq = right_df[col].nunique(dropna=True) / max(len(right_df), 1)
        overlap = len(set(left_df[col].dropna().astype(str)) & set(right_df[col].dropna().astype(str)))
        join_recommendations.append(
            {
                "column": col,
                "left_dtype": l_dtype,
                "right_dtype": r_dtype,
                "dtype_compatible": l_dtype == r_dtype or (
                    pd.api.types.is_numeric_dtype(left_df[col]) and pd.api.types.is_numeric_dtype(right_df[col])
                ),
                "matching_key_values": overlap,
                "left_uniqueness": round(l_uniq, 3),
                "right_uniqueness": round(r_uniq, 3),
            }
        )
    join_recommendations.sort(key=lambda x: x["matching_key_values"], reverse=True)

    warnings_list: List[str] = []
    if operation == "concat":
        result_df = pd.concat([left_df, right_df], ignore_index=True)
        if left_cols != right_cols:
            warnings_list.append(
                f"Schemas differ ({len(left_cols - right_cols)} left-only, {len(right_cols - left_cols)} right-only); unmatched cells filled with NULL."
            )
    else:
        l_key = left_on or (join_recommendations[0]["column"] if join_recommendations else None)
        r_key = right_on or l_key
        if not l_key or not r_key or l_key not in left_df.columns or r_key not in right_df.columns:
            return {
                "valid": False,
                "error": "No matching join columns specified or discovered.",
                "shared_columns": shared,
                "join_recommendations": join_recommendations,
            }

        l_s = left_df[l_key]
        r_s = right_df[r_key]
        if l_s.dtype != r_s.dtype and not (
            pd.api.types.is_numeric_dtype(l_s) and pd.api.types.is_numeric_dtype(r_s)
        ):
            warnings_list.append(
                f"Incompatible key types ({l_key}: {l_s.dtype} vs {r_key}: {r_s.dtype}); coercing keys to string for safe matching."
            )
            l_copy = left_df.copy()
            r_copy = right_df.copy()
            l_copy[l_key] = l_copy[l_key].astype(str)
            r_copy[r_key] = r_copy[r_key].astype(str)
        else:
            l_copy, r_copy = left_df, right_df

        # Many-to-many explosion check
        l_dups = int(l_copy[l_key].duplicated().sum())
        r_dups = int(r_copy[r_key].duplicated().sum())
        if l_dups > 0 and r_dups > 0:
            warnings_list.append(
                f"Potential many-to-many join: '{l_key}' has {l_dups} duplicate keys in {left_name} and '{r_key}' has {r_dups} in {right_name}."
            )

        how_map = {"inner": "inner", "left": "left", "right": "right", "outer": "outer"}
        result_df = pd.merge(
            l_copy,
            r_copy,
            left_on=l_key,
            right_on=r_key,
            how=how_map.get(operation, "inner"),
            suffixes=(f"_{left_name[:10]}", f"_{right_name[:10]}"),
        )

    dups_after = int(result_df.duplicated().sum())
    if dups_after > 0:
        warnings_list.append(f"Merged output contains {dups_after} duplicate rows.")

    preview_records = result_df.head(25).replace({np.nan: None}).to_dict(orient="records")

    return {
        "valid": True,
        "operation": operation,
        "left_shape": list(left_df.shape),
        "right_shape": list(right_df.shape),
        "result_shape": list(result_df.shape),
        "duplicate_rows_after_merge": dups_after,
        "shared_columns": shared,
        "join_recommendations": join_recommendations,
        "warnings": warnings_list,
        "preview_columns": [str(c) for c in result_df.columns],
        "preview_rows": preview_records,
        "result_df": result_df,
    }
