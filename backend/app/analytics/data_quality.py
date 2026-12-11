import warnings
from typing import Any, Dict, List

import numpy as np
import pandas as pd


NULL_LIKE_TOKENS = {"na", "n/a", "null", "none", "nan", "nil", "missing", "-", "--", "?", "unknown", "#n/a"}


def assess_data_quality(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Perform comprehensive 12-dimension data quality inspection and compute
    a transparent, documented Data Quality Score (0-100).
    """
    n_rows = int(len(df))
    n_cols = int(len(df.columns))
    total_cells = max(n_rows * max(n_cols, 1), 1)
    issues: List[Dict[str, Any]] = []

    def add_issue(
        issue_name: str,
        affected_column: str,
        affected_records: int,
        severity: str,
        recommendation: str,
        explanation: str,
        issue_type: str,
    ):
        pct = round((affected_records / max(n_rows, 1)) * 100, 2)
        issues.append(
            {
                "issue_type": issue_type,
                "issue_name": issue_name,
                "affected_column": affected_column,
                "affected_records": int(affected_records),
                "affected_pct": pct,
                "severity": severity,
                "recommended_correction": recommendation,
                "explanation": explanation,
            }
        )

    # 1. Missing values per column
    total_missing_cells = 0
    for col in df.columns:
        miss = int(df[col].isna().sum())
        total_missing_cells += miss
        if miss > 0:
            pct = (miss / max(n_rows, 1)) * 100
            sev = "high" if pct >= 30 else ("medium" if pct >= 5 else "low")
            add_issue(
                issue_name="Missing Values",
                affected_column=str(col),
                affected_records=miss,
                severity=sev,
                recommendation="Impute with median/mode or remove incomplete rows if critical.",
                explanation=f"Column '{col}' has {miss} missing (NaN/Null) values ({pct:.2f}% of records).",
                issue_type="missing_values",
            )

    # 2. Duplicate records
    dup_rows = int(df.duplicated().sum())
    if dup_rows > 0:
        pct = (dup_rows / max(n_rows, 1)) * 100
        sev = "high" if pct >= 10 else ("medium" if pct >= 2 else "low")
        add_issue(
            issue_name="Duplicate Records",
            affected_column="(Entire Row)",
            affected_records=dup_rows,
            severity=sev,
            recommendation="Remove exact duplicate rows while preserving the first occurrence.",
            explanation=f"{dup_rows} rows ({pct:.2f}%) are exact duplicates of earlier records.",
            issue_type="duplicate_records",
        )

    # 3. Duplicate columns (identical content across columns)
    col_hashes: Dict[int, str] = {}
    dup_col_count = 0
    for col in df.columns:
        try:
            h = int(pd.util.hash_pandas_object(df[col], index=False).sum())
            if h in col_hashes and df[col].equals(df[col_hashes[h]]):
                dup_col_count += 1
                add_issue(
                    issue_name="Duplicate Column",
                    affected_column=str(col),
                    affected_records=n_rows,
                    severity="medium",
                    recommendation=f"Drop redundant column '{col}' (identical to '{col_hashes[h]}').",
                    explanation=f"Column '{col}' contains identical values in every row to '{col_hashes[h]}'.",
                    issue_type="duplicate_columns",
                )
            else:
                col_hashes[h] = str(col)
        except Exception:
            pass

    # 4-12. Column-level checks
    inconsistent_type_cols = 0
    outlier_cells_total = 0
    unexpected_null_cells = 0
    whitespace_cells = 0
    inconsistent_case_cols = 0
    constant_cols = 0

    for col in df.columns:
        series = df[col]
        non_null = series.dropna()
        if len(non_null) == 0:
            constant_cols += 1
            add_issue(
                issue_name="Completely Empty Column",
                affected_column=str(col),
                affected_records=n_rows,
                severity="high",
                recommendation=f"Remove empty column '{col}'.",
                explanation=f"Column '{col}' contains zero non-null values.",
                issue_type="constant_column",
            )
            continue

        # 11. Constant column
        if non_null.nunique(dropna=True) == 1:
            constant_cols += 1
            add_issue(
                issue_name="Constant Column",
                affected_column=str(col),
                affected_records=n_rows,
                severity="low",
                recommendation=f"Consider removing constant column '{col}' as it carries zero variance.",
                explanation=f"Column '{col}' has the exact same value ('{str(non_null.iloc[0])[:40]}') across all non-null rows.",
                issue_type="constant_column",
            )

        if pd.api.types.is_numeric_dtype(series):
            # 6. Statistical outliers via IQR
            q1 = non_null.quantile(0.25)
            q3 = non_null.quantile(0.75)
            iqr = q3 - q1
            if iqr > 0:
                lower = q1 - 1.5 * iqr
                upper = q3 + 1.5 * iqr
                out_count = int(((non_null < lower) | (non_null > upper)).sum())
                if out_count > 0:
                    outlier_cells_total += out_count
                    pct = (out_count / max(n_rows, 1)) * 100
                    sev = "medium" if pct >= 5 else "low"
                    add_issue(
                        issue_name="Statistical Outliers (IQR)",
                        affected_column=str(col),
                        affected_records=out_count,
                        severity=sev,
                        recommendation="Inspect extreme values; winsorize/clip or retain if domain-valid.",
                        explanation=f"{out_count} values in '{col}' fall outside [{lower:.2f}, {upper:.2f}] (1.5*IQR).",
                        issue_type="outliers",
                    )

            # 7. Potentially incorrect negative values in non-negative domain columns (only flag if tiny fraction < 5% are negative while >95% positive)
            neg_count = int((non_null < 0).sum())
            pos_count = int((non_null > 0).sum())
            if neg_count > 0 and pos_count > 0 and (neg_count / len(non_null)) < 0.03 and len(non_null) >= 20:
                add_issue(
                    issue_name="Rare Negative Numerical Values",
                    affected_column=str(col),
                    affected_records=neg_count,
                    severity="low",
                    recommendation="Verify whether rare negative values represent refunds/adjustments or entry errors.",
                    explanation=f"Over 97% of '{col}' values are positive, but {neg_count} records are negative.",
                    issue_type="incorrect_numerical",
                )

        elif series.dtype == object or pd.api.types.is_string_dtype(series):
            str_vals = non_null.astype(str)

            # 8. Leading / trailing whitespace
            ws_count = int((str_vals != str_vals.str.strip()).sum())
            if ws_count > 0:
                whitespace_cells += ws_count
                add_issue(
                    issue_name="Leading or Trailing Whitespace",
                    affected_column=str(col),
                    affected_records=ws_count,
                    severity="low",
                    recommendation="Trim leading/trailing spaces using text standardization.",
                    explanation=f"{ws_count} text entries in '{col}' contain leading or trailing spaces.",
                    issue_type="whitespace",
                )

            # 10. Unexpected null representations
            lower_stripped = str_vals.str.strip().str.lower()
            null_tok_count = int(lower_stripped.isin(NULL_LIKE_TOKENS).sum())
            if null_tok_count > 0:
                unexpected_null_cells += null_tok_count
                add_issue(
                    issue_name="Unexpected Null Strings",
                    affected_column=str(col),
                    affected_records=null_tok_count,
                    severity="medium",
                    recommendation="Convert placeholder tokens ('N/A', 'null', '-', '?') into true NULL values.",
                    explanation=f"{null_tok_count} entries in '{col}' use placeholder text instead of proper null values.",
                    issue_type="unexpected_nulls",
                )

            # 4. Inconsistent data types (mostly numeric strings with non-numeric noise)
            cleaned_num = str_vals.str.strip().str.replace(r"[\$\€\£\¥,\s%]", "", regex=True)
            num_parsed = pd.to_numeric(cleaned_num, errors="coerce")
            num_ratio = float(num_parsed.notna().mean())
            if 0.6 <= num_ratio < 0.99:
                bad_count = int(num_parsed.isna().sum())
                inconsistent_type_cols += 1
                add_issue(
                    issue_name="Inconsistent Data Types (Mixed Numeric/Text)",
                    affected_column=str(col),
                    affected_records=bad_count,
                    severity="high",
                    recommendation="Clean non-numeric symbols/entries and convert column to numeric type.",
                    explanation=f"'{col}' is {num_ratio*100:.1f}% numeric, but {bad_count} entries cannot be parsed as numbers.",
                    issue_type="inconsistent_types",
                )
            elif num_ratio < 0.6:
                # 5. Invalid date formats check
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    dt_parsed = pd.to_datetime(str_vals, errors="coerce", format="mixed")
                dt_ratio = float(dt_parsed.notna().mean())
                if 0.6 <= dt_ratio < 0.99:
                    bad_dt = int(dt_parsed.isna().sum())
                    inconsistent_type_cols += 1
                    add_issue(
                        issue_name="Invalid or Inconsistent Date Formats",
                        affected_column=str(col),
                        affected_records=bad_dt,
                        severity="medium",
                        recommendation="Standardize date format and coerce invalid dates to NULL.",
                        explanation=f"'{col}' appears to contain dates ({dt_ratio*100:.1f}% valid), with {bad_dt} unparseable values.",
                        issue_type="invalid_dates",
                    )
                else:
                    # 9. Inconsistent categorical labels (case/spacing variants)
                    uniq_raw = str_vals.nunique()
                    uniq_norm = str_vals.str.strip().str.lower().nunique()
                    if 1 < uniq_norm < uniq_raw and uniq_raw <= 100:
                        inconsistent_case_cols += 1
                        affected_variants = uniq_raw - uniq_norm
                        add_issue(
                            issue_name="Inconsistent Categorical Casing/Formatting",
                            affected_column=str(col),
                            affected_records=affected_variants,
                            severity="medium",
                            recommendation="Standardize text casing (e.g., Title Case or lowercase) and trim spaces.",
                            explanation=f"'{col}' has {uniq_raw} distinct labels that collapse to {uniq_norm} after normalizing case/spaces.",
                            issue_type="inconsistent_categories",
                        )

            # 12. Potential data entry errors (suspiciously long/short outliers in short categorical/code strings)
            if 2 <= str_vals.nunique() <= 50 and len(str_vals) >= 20:
                vc = str_vals.value_counts()
                singletons = int((vc == 1).sum())
                if singletons >= 1 and (singletons / len(str_vals)) < 0.05 and len(vc) > 4:
                    add_issue(
                        issue_name="Potential Typos / Rare Entry Values",
                        affected_column=str(col),
                        affected_records=singletons,
                        severity="low",
                        recommendation="Review rare single-occurrence categories for potential typos.",
                        explanation=f"Categorical column '{col}' has {singletons} single-occurrence label(s) alongside established categories.",
                        issue_type="potential_entry_errors",
                    )

    # Transparent weighted Data Quality Score calculation (0-100)
    completeness_pct = max(0.0, 100.0 - (total_missing_cells / total_cells) * 100.0)
    uniqueness_pct = max(0.0, 100.0 - (dup_rows / max(n_rows, 1)) * 100.0)
    validity_penalty = min(
        40.0,
        (inconsistent_type_cols * 8.0)
        + ((unexpected_null_cells / total_cells) * 100.0)
        + ((whitespace_cells / total_cells) * 50.0)
        + (dup_col_count * 4.0)
        + (constant_cols * 2.0),
    )
    consistency_pct = max(0.0, 100.0 - min(50.0, inconsistent_case_cols * 8.0 + inconsistent_type_cols * 10.0))

    # Weighted formula: 40% completeness + 25% uniqueness + 20% validity + 15% consistency
    validity_score = max(0.0, 100.0 - validity_penalty)
    overall_score = round(
        0.40 * completeness_pct + 0.25 * uniqueness_pct + 0.20 * validity_score + 0.15 * consistency_pct,
        1,
    )

    severity_counts = {
        "high": sum(1 for i in issues if i["severity"] == "high"),
        "medium": sum(1 for i in issues if i["severity"] == "medium"),
        "low": sum(1 for i in issues if i["severity"] == "low"),
    }

    return {
        "quality_score": overall_score,
        "grade": (
            "Excellent"
            if overall_score >= 90
            else ("Good" if overall_score >= 75 else ("Fair" if overall_score >= 55 else "Needs Attention"))
        ),
        "score_breakdown": {
            "completeness": {"score": round(completeness_pct, 1), "weight": "40%", "detail": f"{total_missing_cells} missing cells out of {total_cells}"},
            "uniqueness": {"score": round(uniqueness_pct, 1), "weight": "25%", "detail": f"{dup_rows} duplicate rows out of {n_rows}"},
            "validity": {"score": round(validity_score, 1), "weight": "20%", "detail": f"{inconsistent_type_cols} type-inconsistent cols, {unexpected_null_cells} null tokens"},
            "consistency": {"score": round(consistency_pct, 1), "weight": "15%", "detail": f"{inconsistent_case_cols} inconsistent category cols"},
        },
        "formula_documentation": "Quality Score = 0.40 * Completeness + 0.25 * Uniqueness + 0.20 * Validity + 0.15 * Consistency",
        "total_issues": len(issues),
        "severity_counts": severity_counts,
        "issues": issues,
    }
