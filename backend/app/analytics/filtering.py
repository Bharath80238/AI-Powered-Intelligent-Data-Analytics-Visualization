from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from app.schemas import FilterCondition, FilterGroup


def apply_filters(df: pd.DataFrame, filter_group: Optional[FilterGroup | Dict[str, Any]]) -> Tuple[pd.DataFrame, List[str]]:
    """Apply structured AND/OR conditions, text search, and sorting safely."""
    if filter_group is None:
        return df, []

    if isinstance(filter_group, dict):
        filter_group = FilterGroup(**filter_group)

    working = df.copy()
    applied_descriptions: List[str] = []

    if filter_group.conditions:
        masks: List[pd.Series] = []
        for cond in filter_group.conditions:
            if cond.column not in working.columns:
                continue
            series = working[cond.column]
            mask = _evaluate_condition(series, cond)
            if mask is not None:
                masks.append(mask)
                applied_descriptions.append(_describe_condition(cond))

        if masks:
            combined = masks[0]
            for m in masks[1:]:
                if filter_group.logic == "OR":
                    combined = combined | m
                else:
                    combined = combined & m
            working = working.loc[combined]

    if filter_group.search and filter_group.search.strip():
        q = filter_group.search.strip().lower()
        str_df = working.astype(str).apply(lambda col: col.str.lower().str.contains(q, regex=False, na=False))
        search_mask = str_df.any(axis=1)
        working = working.loc[search_mask]
        applied_descriptions.append(f"global search '{filter_group.search.strip()}'")

    if filter_group.sort_by and filter_group.sort_by in working.columns:
        ascending = filter_group.sort_dir == "asc"
        working = working.sort_values(by=filter_group.sort_by, ascending=ascending, na_position="last")

    return working, applied_descriptions


def _evaluate_condition(series: pd.Series, cond: FilterCondition) -> Optional[pd.Series]:
    op = cond.operator
    val = cond.value
    val_end = cond.value_end

    if op == "is_null":
        return series.isna()
    if op == "not_null":
        return series.notna()

    # Handle datetime or numeric comparisons cleanly
    if op in {"gt", "gte", "lt", "lte", "between"}:
        num_series = pd.to_numeric(series, errors="coerce")
        if num_series.notna().sum() >= max(1, int(series.notna().sum() * 0.5)):
            try:
                v1 = float(val) if val is not None else np.nan
                if op == "gt":
                    return num_series > v1
                if op == "gte":
                    return num_series >= v1
                if op == "lt":
                    return num_series < v1
                if op == "lte":
                    return num_series <= v1
                if op == "between":
                    v2 = float(val_end) if val_end is not None else np.nan
                    return (num_series >= v1) & (num_series <= v2)
            except (TypeError, ValueError):
                return pd.Series(False, index=series.index)
        else:
            dt_series = pd.to_datetime(series, errors="coerce")
            try:
                d1 = pd.to_datetime(val)
                if op == "gt":
                    return dt_series > d1
                if op == "gte":
                    return dt_series >= d1
                if op == "lt":
                    return dt_series < d1
                if op == "lte":
                    return dt_series <= d1
                if op == "between":
                    d2 = pd.to_datetime(val_end)
                    return (dt_series >= d1) & (dt_series <= d2)
            except Exception:
                return pd.Series(False, index=series.index)

    str_series = series.astype(str)
    if op == "eq":
        if pd.api.types.is_numeric_dtype(series):
            try:
                return pd.to_numeric(series, errors="coerce") == float(val)
            except (TypeError, ValueError):
                pass
        return str_series == str(val)
    if op == "neq":
        if pd.api.types.is_numeric_dtype(series):
            try:
                return pd.to_numeric(series, errors="coerce") != float(val)
            except (TypeError, ValueError):
                pass
        return str_series != str(val)
    if op == "contains":
        return str_series.str.lower().str.contains(str(val).lower(), regex=False, na=False)
    if op == "not_contains":
        return ~str_series.str.lower().str.contains(str(val).lower(), regex=False, na=False)
    if op == "in":
        items = val if isinstance(val, list) else [x.strip() for x in str(val).split(",")]
        items_str = {str(x) for x in items}
        return str_series.isin(items_str)
    return None


def _describe_condition(cond: FilterCondition) -> str:
    if cond.operator == "between":
        return f"{cond.column} between {cond.value} and {cond.value_end}"
    if cond.operator in {"is_null", "not_null"}:
        return f"{cond.column} {cond.operator.replace('_', ' ')}"
    return f"{cond.column} {cond.operator} {cond.value}"
