import re
import warnings
from typing import Any, Dict, List

import numpy as np
import pandas as pd


BOOLEAN_TOKENS = {"true", "false", "yes", "no", "y", "n", "1", "0", "t", "f"}
NULL_LIKE_STRINGS = {"", "na", "n/a", "null", "none", "nan", "nil", "missing", "-", "--", "?"}
CURRENCY_OR_PCT_RE = re.compile(r"^[\$\€\£\¥]?\s*-?\d[\d,]*(\.\d+)?\s*%?$")


def _safe_float(val: Any) -> Any:
    if val is None or (isinstance(val, float) and (np.isnan(val) or np.isinf(val))):
        return None
    if isinstance(val, (np.floating, np.integer)):
        v = val.item()
        if isinstance(v, float) and (np.isnan(v) or np.isinf(v)):
            return None
        return round(v, 6) if isinstance(v, float) else v
    if isinstance(val, float):
        return round(val, 6)
    return val


def detect_semantic_type(series: pd.Series, col_name: str, total_rows: int) -> Dict[str, Any]:
    """Infer semantic column type using data values and distributions without blind name assumptions."""
    non_null = series.dropna()
    n_non_null = len(non_null)
    n_unique = int(non_null.nunique(dropna=True))

    if n_non_null == 0:
        return {
            "semantic_type": "empty",
            "is_identifier": False,
            "is_constant": True,
            "parseable_numeric_ratio": 0.0,
            "parseable_datetime_ratio": 0.0,
            "inconsistent_format": False,
        }

    is_constant = n_unique <= 1

    # Native boolean
    if pd.api.types.is_bool_dtype(series):
        return {
            "semantic_type": "boolean",
            "is_identifier": False,
            "is_constant": is_constant,
            "parseable_numeric_ratio": 1.0,
            "parseable_datetime_ratio": 0.0,
            "inconsistent_format": False,
        }

    # Native datetime
    if pd.api.types.is_datetime64_any_dtype(series):
        return {
            "semantic_type": "datetime",
            "is_identifier": False,
            "is_constant": is_constant,
            "parseable_numeric_ratio": 0.0,
            "parseable_datetime_ratio": 1.0,
            "inconsistent_format": False,
        }

    # Native numeric
    if pd.api.types.is_numeric_dtype(series):
        uniq_vals = set(non_null.unique().tolist())
        if uniq_vals.issubset({0, 1, 0.0, 1.0}) and n_unique <= 2:
            sem = "boolean"
            is_id = False
        else:
            is_int = pd.api.types.is_integer_dtype(series) or (
                (non_null % 1 == 0).all() if n_non_null > 0 else False
            )
            uniqueness_ratio = n_unique / max(total_rows, 1)
            # Detect integer monotonic/sequential IDs or high-uniqueness discrete IDs
            is_sequential = False
            if is_int and n_non_null >= 5 and uniqueness_ratio >= 0.98:
                diffs = non_null.sort_values().diff().dropna()
                if len(diffs) > 0 and (diffs == 1).mean() > 0.85:
                    is_sequential = True
            is_id = bool(
                (is_sequential or (is_int and uniqueness_ratio == 1.0 and n_non_null >= 20))
                and not is_constant
            )
            sem = "identifier" if is_id else "numeric"

        return {
            "semantic_type": sem,
            "is_identifier": is_id,
            "is_constant": is_constant,
            "parseable_numeric_ratio": 1.0,
            "parseable_datetime_ratio": 0.0,
            "inconsistent_format": False,
        }

    # Object / string inspection
    sample = non_null.astype(str).str.strip()
    if len(sample) > 5000:
        sample = sample.sample(5000, random_state=42)

    lower_vals = set(sample.str.lower().unique())
    if lower_vals.issubset(BOOLEAN_TOKENS) and n_unique <= 2:
        return {
            "semantic_type": "boolean",
            "is_identifier": False,
            "is_constant": is_constant,
            "parseable_numeric_ratio": 0.0,
            "parseable_datetime_ratio": 0.0,
            "inconsistent_format": False,
        }

    # Check if string column actually holds numeric values (e.g., currency/commas/mixed)
    cleaned_num_str = sample.str.replace(r"[\$\€\£\¥,\s%]", "", regex=True)
    numeric_parsed = pd.to_numeric(cleaned_num_str, errors="coerce")
    num_ratio = float(numeric_parsed.notna().mean())

    # Check datetime parse ratio
    dt_ratio = 0.0
    if num_ratio < 0.8:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            dt_parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
        dt_ratio = float(dt_parsed.notna().mean())

    inconsistent_format = False
    if 0.6 <= num_ratio < 0.99:
        inconsistent_format = True
    if 0.6 <= dt_ratio < 0.99:
        inconsistent_format = True

    if num_ratio >= 0.85:
        sem = "numeric"
        is_id = False
    elif dt_ratio >= 0.8:
        sem = "datetime"
        is_id = False
    else:
        uniqueness_ratio = n_unique / max(total_rows, 1)
        avg_len = float(sample.str.len().mean())
        max_len = int(sample.str.len().max())
        has_spaces = float(sample.str.contains(r"\s").mean()) > 0.35

        # Identifier: very high uniqueness, short/medium compact tokens without long prose
        if uniqueness_ratio >= 0.98 and n_non_null >= 15 and avg_len <= 48 and not has_spaces:
            sem = "identifier"
            is_id = True
        elif (avg_len > 60 or max_len > 120 or (has_spaces and uniqueness_ratio > 0.5)) and n_unique > 20:
            sem = "text"
            is_id = False
        else:
            sem = "categorical"
            is_id = False

    return {
        "semantic_type": sem,
        "is_identifier": is_id,
        "is_constant": is_constant,
        "parseable_numeric_ratio": round(num_ratio, 4),
        "parseable_datetime_ratio": round(dt_ratio, 4),
        "inconsistent_format": inconsistent_format,
    }


def profile_dataset(df: pd.DataFrame) -> Dict[str, Any]:
    """Generate comprehensive structural & semantic profile of a DataFrame."""
    total_rows = int(len(df))
    total_cols = int(len(df.columns))
    memory_bytes = int(df.memory_usage(deep=True).sum())
    duplicate_rows = int(df.duplicated().sum())
    total_cells = total_rows * max(total_cols, 1)
    total_missing = int(df.isna().sum().sum())
    missing_pct = round((total_missing / max(total_cells, 1)) * 100, 2)

    columns_profile: List[Dict[str, Any]] = []
    type_counts: Dict[str, int] = {
        "numeric": 0,
        "categorical": 0,
        "datetime": 0,
        "boolean": 0,
        "text": 0,
        "identifier": 0,
        "empty": 0,
    }
    identifier_columns: List[str] = []
    constant_columns: List[str] = []
    potential_targets: List[Dict[str, Any]] = []
    inconsistent_columns: List[str] = []

    for col in df.columns:
        series = df[col]
        missing_count = int(series.isna().sum())
        col_missing_pct = round((missing_count / max(total_rows, 1)) * 100, 2)
        non_null = series.dropna()
        unique_count = int(non_null.nunique(dropna=True))
        unique_pct = round((unique_count / max(len(non_null), 1)) * 100, 2) if len(non_null) > 0 else 0.0

        sem_info = detect_semantic_type(series, str(col), total_rows)
        sem_type = sem_info["semantic_type"]
        type_counts[sem_type] = type_counts.get(sem_type, 0) + 1

        if sem_info["is_identifier"]:
            identifier_columns.append(str(col))
        if sem_info["is_constant"]:
            constant_columns.append(str(col))
        if sem_info["inconsistent_format"]:
            inconsistent_columns.append(str(col))

        # Potential target heuristic: non-ID, non-constant, non-empty, low missing
        if (
            not sem_info["is_identifier"]
            and not sem_info["is_constant"]
            and sem_type in {"numeric", "categorical", "boolean"}
            and col_missing_pct < 30.0
        ):
            if sem_type == "numeric" and unique_count > 10:
                potential_targets.append(
                    {"column": str(col), "task": "regression", "reason": "Continuous numeric variable with variance"}
                )
            elif sem_type in {"categorical", "boolean"} and 2 <= unique_count <= 20:
                potential_targets.append(
                    {"column": str(col), "task": "classification", "reason": f"Discrete classes ({unique_count} categories)"}
                )

        col_summary: Dict[str, Any] = {
            "name": str(col),
            "raw_dtype": str(series.dtype),
            "semantic_type": sem_type,
            "is_identifier": sem_info["is_identifier"],
            "is_constant": sem_info["is_constant"],
            "inconsistent_format": sem_info["inconsistent_format"],
            "missing_count": missing_count,
            "missing_pct": col_missing_pct,
            "unique_count": unique_count,
            "unique_pct": unique_pct,
            "sample_values": [str(v)[:80] for v in non_null.head(5).tolist()],
        }

        if sem_type == "numeric":
            num_s = (
                series
                if pd.api.types.is_numeric_dtype(series)
                else pd.to_numeric(series.astype(str).str.replace(r"[\$\€\£\¥,\s%]", "", regex=True), errors="coerce")
            ).dropna()
            if len(num_s) > 0:
                col_summary["numeric_summary"] = {
                    "min": _safe_float(num_s.min()),
                    "max": _safe_float(num_s.max()),
                    "mean": _safe_float(num_s.mean()),
                    "median": _safe_float(num_s.median()),
                    "std": _safe_float(num_s.std()),
                }

        elif sem_type in {"categorical", "boolean"} and len(non_null) > 0:
            vc = non_null.astype(str).value_counts().head(5)
            col_summary["top_categories"] = [
                {
                    "value": str(k),
                    "count": int(v),
                    "pct": round((int(v) / len(non_null)) * 100, 2),
                }
                for k, v in vc.items()
            ]

        elif sem_type == "datetime" and len(non_null) > 0:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                dt_s = pd.to_datetime(non_null, errors="coerce").dropna()
            if len(dt_s) > 0:
                col_summary["date_range"] = {
                    "min": dt_s.min().isoformat(),
                    "max": dt_s.max().isoformat(),
                    "span_days": int((dt_s.max() - dt_s.min()).days),
                }

        columns_profile.append(col_summary)

    return {
        "row_count": total_rows,
        "column_count": total_cols,
        "memory_usage_bytes": memory_bytes,
        "memory_usage_mb": round(memory_bytes / (1024 * 1024), 3),
        "duplicate_rows": duplicate_rows,
        "duplicate_pct": round((duplicate_rows / max(total_rows, 1)) * 100, 2),
        "total_missing_cells": total_missing,
        "missing_pct": missing_pct,
        "type_distribution": type_counts,
        "identifier_columns": identifier_columns,
        "constant_columns": constant_columns,
        "inconsistent_columns": inconsistent_columns,
        "potential_targets": potential_targets[:8],
        "columns": columns_profile,
    }
