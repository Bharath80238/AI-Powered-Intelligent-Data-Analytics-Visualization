import warnings
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd


NULL_LIKE_SET = {"", "na", "n/a", "null", "none", "nan", "nil", "missing", "-", "--", "?", "#n/a"}


def apply_cleaning_operation(
    df: pd.DataFrame, operation_type: str, parameters: Dict[str, Any]
) -> Tuple[pd.DataFrame, str]:
    """
    Apply a single deterministic cleaning operation to a copy of the DataFrame.
    Returns (cleaned_df, human_readable_summary).
    Never mutates the input DataFrame in place.
    """
    out = df.copy()
    rows_before, cols_before = out.shape

    if operation_type == "remove_duplicates":
        subset = parameters.get("subset") or None
        keep = parameters.get("keep", "first")
        if subset:
            subset = [c for c in subset if c in out.columns]
            if not subset:
                subset = None
        out = out.drop_duplicates(subset=subset, keep=keep).reset_index(drop=True)
        removed = rows_before - len(out)
        summary = f"Removed {removed} duplicate row(s)" + (f" based on {subset}" if subset else "")

    elif operation_type == "fill_missing":
        column = parameters.get("column")
        strategy = parameters.get("strategy", "median")
        fill_value = parameters.get("value")
        cols = [column] if column and column in out.columns else list(out.columns)
        filled_total = 0

        for col in cols:
            miss_before = int(out[col].isna().sum())
            if miss_before == 0:
                continue
            if strategy == "value" and fill_value is not None:
                out[col] = out[col].fillna(fill_value)
            elif strategy == "mean" and pd.api.types.is_numeric_dtype(out[col]):
                out[col] = out[col].fillna(out[col].mean())
            elif strategy == "median" and pd.api.types.is_numeric_dtype(out[col]):
                out[col] = out[col].fillna(out[col].median())
            elif strategy == "mode":
                modes = out[col].mode(dropna=True)
                if len(modes) > 0:
                    out[col] = out[col].fillna(modes.iloc[0])
            elif strategy == "ffill":
                out[col] = out[col].ffill()
            elif strategy == "bfill":
                out[col] = out[col].bfill()
            elif strategy == "zero" and pd.api.types.is_numeric_dtype(out[col]):
                out[col] = out[col].fillna(0)
            elif strategy == "unknown":
                out[col] = out[col].fillna("Unknown")
            filled_total += miss_before - int(out[col].isna().sum())

        summary = f"Filled {filled_total} missing value(s) using strategy '{strategy}'" + (
            f" on column '{column}'" if column else " across applicable columns"
        )

    elif operation_type == "remove_missing_rows":
        columns = parameters.get("columns")
        how = parameters.get("how", "any")
        subset = [c for c in columns if c in out.columns] if columns else None
        out = out.dropna(subset=subset, how=how).reset_index(drop=True)
        removed = rows_before - len(out)
        summary = f"Removed {removed} row(s) with missing values"

    elif operation_type == "standardize_text":
        column = parameters.get("column")
        case = parameters.get("case", "strip")  # strip | lower | upper | title
        convert_null_tokens = parameters.get("convert_null_tokens", True)
        cols = [column] if column and column in out.columns else [
            c for c in out.columns if out[c].dtype == object or pd.api.types.is_string_dtype(out[c])
        ]
        for col in cols:
            mask = out[col].notna()
            s = out.loc[mask, col].astype(str).str.strip()
            s = s.str.replace(r"\s+", " ", regex=True)
            if convert_null_tokens:
                null_mask = s.str.lower().isin(NULL_LIKE_SET)
                s = s.where(~null_mask, np.nan)
            if case == "lower":
                s = s.str.lower()
            elif case == "upper":
                s = s.str.upper()
            elif case == "title":
                s = s.str.title()
            out.loc[mask, col] = s
        summary = f"Standardized text ({case}) on {len(cols)} column(s)"

    elif operation_type == "convert_dtype":
        column = parameters.get("column")
        target_type = parameters.get("target_type", "numeric")
        if not column or column not in out.columns:
            raise ValueError("A valid column name is required for type conversion.")
        if target_type == "numeric":
            cleaned = out[column].astype(str).str.replace(r"[\$\€\£\¥,\s%]", "", regex=True)
            out[column] = pd.to_numeric(cleaned, errors="coerce")
        elif target_type == "integer":
            cleaned = out[column].astype(str).str.replace(r"[\$\€\£\¥,\s%]", "", regex=True)
            out[column] = pd.to_numeric(cleaned, errors="coerce").round().astype("Int64")
        elif target_type == "datetime":
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                out[column] = pd.to_datetime(out[column], errors="coerce", format="mixed")
        elif target_type == "string":
            out[column] = out[column].astype(str)
        elif target_type == "boolean":
            true_vals = {"true", "1", "yes", "y", "t"}
            false_vals = {"false", "0", "no", "n", "f"}
            def _map_bool(v):
                if pd.isna(v):
                    return np.nan
                sv = str(v).strip().lower()
                if sv in true_vals:
                    return True
                if sv in false_vals:
                    return False
                return np.nan
            out[column] = out[column].map(_map_bool)
        else:
            raise ValueError(f"Unsupported target type: {target_type}")
        summary = f"Converted column '{column}' to {target_type}"

    elif operation_type == "normalize_numeric":
        column = parameters.get("column")
        method = parameters.get("method", "minmax")  # minmax | zscore
        if not column or column not in out.columns:
            raise ValueError("A valid numeric column is required for normalization.")
        num = pd.to_numeric(out[column], errors="coerce")
        if method == "zscore":
            std = num.std()
            out[column] = (num - num.mean()) / std if std and std != 0 else 0.0
        else:
            mn, mx = num.min(), num.max()
            out[column] = (num - mn) / (mx - mn) if mx != mn else 0.0
        summary = f"Normalized numeric column '{column}' using {method}"

    elif operation_type == "handle_outliers":
        column = parameters.get("column")
        action = parameters.get("action", "clip")  # clip | remove
        factor = float(parameters.get("iqr_factor", 1.5))
        if not column or column not in out.columns:
            raise ValueError("A valid numeric column is required for outlier handling.")
        num = pd.to_numeric(out[column], errors="coerce")
        q1, q3 = num.quantile(0.25), num.quantile(0.75)
        iqr = q3 - q1
        lower, upper = q1 - factor * iqr, q3 + factor * iqr
        if action == "remove":
            mask = num.isna() | ((num >= lower) & (num <= upper))
            out = out.loc[mask].reset_index(drop=True)
            summary = f"Removed {rows_before - len(out)} outlier row(s) in '{column}' outside [{lower:.2f}, {upper:.2f}]"
        else:
            clipped_count = int(((num < lower) | (num > upper)).sum())
            out[column] = num.clip(lower=lower, upper=upper)
            summary = f"Winsorized/clipped {clipped_count} outlier value(s) in '{column}' to [{lower:.2f}, {upper:.2f}]"

    elif operation_type == "rename_column":
        old_name = parameters.get("old_name")
        new_name = str(parameters.get("new_name", "")).strip()
        if not old_name or old_name not in out.columns or not new_name:
            raise ValueError("Valid 'old_name' and non-empty 'new_name' are required.")
        out = out.rename(columns={old_name: new_name})
        summary = f"Renamed column '{old_name}' to '{new_name}'"

    elif operation_type == "drop_columns":
        columns = parameters.get("columns") or []
        to_drop = [c for c in columns if c in out.columns]
        if not to_drop:
            raise ValueError("No valid columns specified to drop.")
        if len(to_drop) >= len(out.columns):
            raise ValueError("Cannot drop all columns from dataset.")
        out = out.drop(columns=to_drop)
        summary = f"Dropped {len(to_drop)} column(s): {', '.join(to_drop)}"

    else:
        raise ValueError(f"Unsupported cleaning operation: {operation_type}")

    return out, summary


def replay_cleaning_pipeline(raw_df: pd.DataFrame, operations: List[Dict[str, Any]]) -> pd.DataFrame:
    """Re-build the cleaned DataFrame deterministically from the immutable raw DataFrame."""
    current = raw_df.copy()
    for op in operations:
        if op.get("is_reverted"):
            continue
        current, _ = apply_cleaning_operation(current, op["operation_type"], op.get("parameters", {}))
    return current
