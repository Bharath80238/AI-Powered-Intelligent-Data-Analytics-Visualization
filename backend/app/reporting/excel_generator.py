from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
from openpyxl.styles import Font, PatternFill


def generate_excel_report(
    output_path: Path,
    report_title: str,
    df: pd.DataFrame,
    profile: Dict[str, Any],
    quality: Dict[str, Any],
    eda: Dict[str, Any],
    insights_bundle: Dict[str, Any],
    cleaning_history: List[Dict[str, Any]],
) -> Path:
    """Create a multi-sheet structured Excel analytical workbook."""
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        # Sheet 1: Overview & Executive Summary
        overview_df = pd.DataFrame(
            [
                {"Metric": "Report Title", "Value": report_title},
                {"Metric": "Rows", "Value": profile["row_count"]},
                {"Metric": "Columns", "Value": profile["column_count"]},
                {"Metric": "Missing Cells %", "Value": profile["missing_pct"]},
                {"Metric": "Duplicate Rows", "Value": profile["duplicate_rows"]},
                {"Metric": "Data Quality Score", "Value": f"{quality['quality_score']} ({quality['grade']})"},
                {"Metric": "Executive Summary", "Value": insights_bundle.get("executive_summary", "")},
            ]
        )
        overview_df.to_excel(writer, sheet_name="Overview", index=False)

        # Sheet 2: Column Profile
        col_df = pd.DataFrame(
            [
                {
                    "Column": c["name"],
                    "Semantic Type": c["semantic_type"],
                    "Raw Dtype": c["raw_dtype"],
                    "Missing Count": c["missing_count"],
                    "Missing %": c["missing_pct"],
                    "Unique Count": c["unique_count"],
                    "Identifier": c["is_identifier"],
                    "Constant": c["is_constant"],
                }
                for c in profile["columns"]
            ]
        )
        col_df.to_excel(writer, sheet_name="Column_Profile", index=False)

        # Sheet 3: Numeric Statistics
        num_stats = eda.get("numerical_analysis") or []
        if num_stats:
            pd.DataFrame(
                [
                    {k: v for k, v in item.items() if k != "percentiles"}
                    for item in num_stats
                ]
            ).to_excel(writer, sheet_name="Numeric_Stats", index=False)

        # Sheet 4: Quality Issues
        issues = quality.get("issues") or []
        pd.DataFrame(issues if issues else [{"status": "No quality issues detected"}]).to_excel(
            writer, sheet_name="Quality_Issues", index=False
        )

        # Sheet 5: Insights & Recommendations
        ins = insights_bundle.get("insights") or []
        pd.DataFrame(
            [
                {
                    "Category": i["category"],
                    "Title": i["title"],
                    "Finding": i["finding"],
                    "Supporting Metric": i["supporting_metric"],
                    "Explanation": i["explanation"],
                    "Implication": i["implication"],
                    "Confidence": i["confidence"],
                }
                for i in ins
            ]
        ).to_excel(writer, sheet_name="Insights", index=False)

        # Sheet 6: Cleaning Log
        if cleaning_history:
            pd.DataFrame(cleaning_history).to_excel(writer, sheet_name="Cleaning_Log", index=False)

        # Sheet 7: Data Preview (up to 5000 rows)
        df.head(5000).to_excel(writer, sheet_name="Data_Sample", index=False)

        # Style header rows across all sheets
        header_fill = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)
        for ws in writer.book.worksheets:
            for cell in ws[1]:
                cell.fill = header_fill
                cell.font = header_font
            for col in ws.columns:
                max_len = max((len(str(c.value or "")) for c in col), default=10)
                ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 48)

    return output_path
