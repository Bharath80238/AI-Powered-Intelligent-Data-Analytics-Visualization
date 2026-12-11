import io
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def _make_chart_images(df: pd.DataFrame, eda: Dict[str, Any], corr: Dict[str, Any]) -> List[tuple[str, io.BytesIO]]:
    """Render clean, publication-grade matplotlib PNGs for embedding in PDF reports."""
    images: List[tuple[str, io.BytesIO]] = []
    plt.style.use("seaborn-v0_8-whitegrid")

    # 1. Primary numeric distribution
    num_cols = eda.get("numeric_columns") or []
    if num_cols:
        col = num_cols[0]
        s = pd.to_numeric(df[col], errors="coerce").dropna()
        if len(s) > 0:
            fig, ax = plt.subplots(figsize=(6.4, 3.0), dpi=150)
            ax.hist(s, bins=min(30, max(8, int(np.sqrt(len(s))))), color="#4f46e5", alpha=0.85, edgecolor="white")
            ax.axvline(s.mean(), color="#ef4444", linestyle="--", linewidth=1.3, label=f"Mean: {s.mean():,.2f}")
            ax.axvline(s.median(), color="#10b981", linestyle="-", linewidth=1.3, label=f"Median: {s.median():,.2f}")
            ax.set_title(f"Distribution of {col}", fontsize=11, fontweight="bold")
            ax.set_xlabel(col)
            ax.set_ylabel("Frequency")
            ax.legend(fontsize=8)
            fig.tight_layout()
            buf = io.BytesIO()
            fig.savefig(buf, format="png")
            plt.close(fig)
            buf.seek(0)
            images.append((f"Figure 1: Frequency distribution of '{col}' with mean and median markers.", buf))

    # 2. Top categorical breakdown
    cat_list = eda.get("categorical_analysis") or []
    if cat_list:
        top_cat = cat_list[0]
        dist = top_cat.get("top_distribution", [])[:10]
        if dist:
            labels = [d["category"][:22] for d in dist][::-1]
            vals = [d["count"] for d in dist][::-1]
            fig, ax = plt.subplots(figsize=(6.4, 3.2), dpi=150)
            ax.barh(labels, vals, color="#06b6d4", alpha=0.9)
            ax.set_title(f"Top Categories in {top_cat['column']}", fontsize=11, fontweight="bold")
            ax.set_xlabel("Record Count")
            fig.tight_layout()
            buf = io.BytesIO()
            fig.savefig(buf, format="png")
            plt.close(fig)
            buf.seek(0)
            images.append((f"Figure 2: Category breakdown for '{top_cat['column']}' (top {len(dist)}).", buf))

    # 3. Correlation heatmap
    if corr.get("available") and len(corr.get("columns", [])) >= 2:
        cols = corr["columns"][:10]
        mat = np.array([[0.0 if v is None else v for v in row[:10]] for row in corr["pearson"][:10]])
        fig, ax = plt.subplots(figsize=(6.2, 4.0), dpi=150)
        im = ax.imshow(mat, cmap="RdBu_r", vmin=-1, vmax=1)
        ax.set_xticks(range(len(cols)))
        ax.set_yticks(range(len(cols)))
        ax.set_xticklabels([c[:14] for c in cols], rotation=40, ha="right", fontsize=8)
        ax.set_yticklabels([c[:14] for c in cols], fontsize=8)
        for i in range(len(cols)):
            for j in range(len(cols)):
                ax.text(j, i, f"{mat[i, j]:.2f}", ha="center", va="center", fontsize=7, color="black")
        fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)
        ax.set_title("Pearson Correlation Matrix", fontsize=11, fontweight="bold")
        fig.tight_layout()
        buf = io.BytesIO()
        fig.savefig(buf, format="png")
        plt.close(fig)
        buf.seek(0)
        images.append(("Figure 3: Pairwise Pearson correlation matrix across numeric features.", buf))

    return images


def _styled_table(data: List[List[str]], col_widths: Optional[List[float]] = None) -> Table:
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, 0), 8.5),
                ("FONTSIZE", (0, 1), (-1, -1), 8),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return t


def generate_pdf_report(
    output_path: Path,
    report_title: str,
    dataset_meta: Dict[str, Any],
    df: pd.DataFrame,
    profile: Dict[str, Any],
    quality: Dict[str, Any],
    eda: Dict[str, Any],
    correlation: Dict[str, Any],
    anomalies: Dict[str, Any],
    insights_bundle: Dict[str, Any],
    cleaning_history: List[Dict[str, Any]],
    sections: List[str],
    time_series: Optional[Dict[str, Any]] = None,
) -> Path:
    """Build a multi-section, publication-quality PDF analytical report."""
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle("DMTitle", parent=styles["Title"], fontSize=24, textColor=colors.HexColor("#0f172a"), spaceAfter=12)
    h1_style = ParagraphStyle("DMH1", parent=styles["Heading1"], fontSize=14, textColor=colors.HexColor("#312e81"), spaceBefore=14, spaceAfter=6)
    h2_style = ParagraphStyle("DMH2", parent=styles["Heading2"], fontSize=11, textColor=colors.HexColor("#1e293b"), spaceBefore=8, spaceAfter=4)
    body_style = ParagraphStyle("DMBody", parent=styles["BodyText"], fontSize=9.5, leading=13.5, textColor=colors.HexColor("#334155"), spaceAfter=6)
    caption_style = ParagraphStyle("DMCap", parent=styles["Italic"], fontSize=8.5, textColor=colors.HexColor("#475569"), alignment=1, spaceAfter=10)

    def _on_page(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(colors.HexColor("#64748b"))
        canvas.drawString(0.7 * inch, 0.45 * inch, f"DataMind AI Analytical Report — {dataset_meta.get('name', 'Dataset')}")
        canvas.drawRightString(letter[0] - 0.7 * inch, 0.45 * inch, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        leftMargin=0.7 * inch,
        rightMargin=0.7 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
        title=report_title,
    )

    story: List[Any] = []
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    sec_set = set(sections)

    # 1. Cover Page
    story.append(Spacer(1, 1.3 * inch))
    story.append(Paragraph("DATAMIND AI ANALYTICAL REPORT", ParagraphStyle("Eyebrow", parent=styles["Normal"], fontSize=10, textColor=colors.HexColor("#4f46e5"), spaceAfter=8)))
    story.append(Paragraph(report_title, title_style))
    story.append(Spacer(1, 0.25 * inch))

    meta_rows = [
        ["Dataset Name", str(dataset_meta.get("name", ""))],
        ["Original File", str(dataset_meta.get("original_filename", ""))],
        ["Format & Version", f"{dataset_meta.get('file_format', '').upper()} ({'Cleaned' if dataset_meta.get('is_cleaned_active') else 'Raw'})"],
        ["Dimensions", f"{profile['row_count']:,} rows × {profile['column_count']} columns"],
        ["Data Quality Score", f"{quality['quality_score']}/100 ({quality['grade']})"],
        ["Generated At", now_str],
    ]
    story.append(_styled_table([["Report Metadata", "Value"]] + meta_rows, col_widths=[2.2 * inch, 4.6 * inch]))
    story.append(Spacer(1, 0.4 * inch))
    story.append(Paragraph("Executive Summary", h1_style))
    story.append(Paragraph(insights_bundle.get("executive_summary", ""), body_style))
    story.append(PageBreak())

    # 2. Overview & Schema
    if "overview" in sec_set:
        story.append(Paragraph("1. Dataset Overview & Structural Profile", h1_style))
        story.append(
            Paragraph(
                f"The analyzed dataset contains {profile['row_count']:,} rows and {profile['column_count']} columns "
                f"({profile['memory_usage_mb']} MB in memory). Overall missingness is {profile['missing_pct']}% with "
                f"{profile['duplicate_rows']:,} duplicate rows.",
                body_style,
            )
        )
        col_rows = [["Column", "Semantic Type", "Missing %", "Unique", "Sample"]]
        for c in profile["columns"][:25]:
            sample = str(c["sample_values"][0])[:24] if c["sample_values"] else "-"
            col_rows.append([c["name"][:24], c["semantic_type"], f"{c['missing_pct']}%", str(c["unique_count"]), sample])
        story.append(_styled_table(col_rows, col_widths=[1.7 * inch, 1.1 * inch, 0.9 * inch, 0.8 * inch, 2.3 * inch]))
        story.append(Spacer(1, 0.15 * inch))

    # 3. Data Quality Assessment
    if "quality" in sec_set:
        story.append(Paragraph("2. Data Quality Assessment", h1_style))
        story.append(Paragraph(f"Quality Score: {quality['quality_score']}/100 ({quality['grade']}). {quality['formula_documentation']}.", body_style))
        issues = quality.get("issues", [])
        if issues:
            q_rows = [["Severity", "Issue", "Column", "Affected", "Recommendation"]]
            for iss in issues[:18]:
                q_rows.append([
                    iss["severity"].upper(),
                    iss["issue_name"][:24],
                    iss["affected_column"][:18],
                    f"{iss['affected_records']} ({iss['affected_pct']}%)",
                    iss["recommended_correction"][:48],
                ])
            story.append(_styled_table(q_rows, col_widths=[0.75 * inch, 1.35 * inch, 1.15 * inch, 1.05 * inch, 2.5 * inch]))
        else:
            story.append(Paragraph("No data quality issues detected.", body_style))

    # 4. Cleaning Operations
    if "cleaning" in sec_set:
        story.append(Paragraph("3. Data Cleaning History", h1_style))
        active_ops = [op for op in cleaning_history if not op.get("is_reverted")]
        if active_ops:
            c_rows = [["Step", "Operation", "Rows Before → After", "Summary"]]
            for op in active_ops:
                c_rows.append([str(op["step_order"]), op["operation_type"], f"{op['rows_before']} → {op['rows_after']}", op["summary"][:60]])
            story.append(_styled_table(c_rows, col_widths=[0.5 * inch, 1.4 * inch, 1.4 * inch, 3.5 * inch]))
        else:
            story.append(Paragraph("No cleaning transformations have been applied; analysis reflects the unmodified uploaded dataset.", body_style))

    # 5. Descriptive Statistics & EDA
    if "descriptive_stats" in sec_set or "eda" in sec_set:
        story.append(Paragraph("4. Descriptive Statistics & Exploratory Data Analysis", h1_style))
        nums = eda.get("numerical_analysis") or []
        if nums:
            n_rows = [["Column", "Count", "Mean", "Median", "Std", "Min", "Max", "Skew"]]
            for n in nums[:15]:
                n_rows.append([
                    n["column"][:20],
                    str(n["count"]),
                    str(n["mean"]),
                    str(n["median"]),
                    str(n["std"]),
                    str(n["min"]),
                    str(n["max"]),
                    str(n["skewness"]),
                ])
            story.append(_styled_table(n_rows, col_widths=[1.4 * inch, 0.65 * inch, 0.8 * inch, 0.8 * inch, 0.75 * inch, 0.8 * inch, 0.8 * inch, 0.8 * inch]))

    # 6. Visualizations
    if "charts" in sec_set:
        chart_imgs = _make_chart_images(df, eda, correlation)
        if chart_imgs:
            story.append(Paragraph("5. Key Analytical Visualizations", h1_style))
            for cap, buf in chart_imgs:
                story.append(Image(buf, width=6.1 * inch, height=3.1 * inch))
                story.append(Paragraph(cap, caption_style))

    # 7. Correlations
    if "correlations" in sec_set:
        story.append(Paragraph("6. Correlation & Relationship Analysis", h1_style))
        if correlation.get("available"):
            story.append(Paragraph(correlation["causation_note"], body_style))
            pairs = (correlation.get("strong_positive") or []) + (correlation.get("strong_negative") or [])
            if pairs:
                for p in pairs[:8]:
                    story.append(Paragraph(f"• {p['column_a']} vs {p['column_b']}: Pearson r={p['pearson_r']:.3f} (p={p['p_value']})", body_style))
            else:
                story.append(Paragraph("No strong linear correlations (|r| >= 0.5) observed across numeric features.", body_style))
        else:
            story.append(Paragraph(correlation.get("reason", "Not applicable."), body_style))

    # 8. Trends
    if "trends" in sec_set and time_series and time_series.get("available"):
        story.append(Paragraph("7. Temporal Trend Analysis", h1_style))
        story.append(
            Paragraph(
                f"Metric '{time_series['target_column']}' across '{time_series['date_column']}' ({time_series['observations']} periods) "
                f"exhibits a {time_series['trend_direction']} trend (avg period growth: {time_series.get('average_period_growth_pct')}%).",
                body_style,
            )
        )

    # 9. Anomalies
    if "anomalies" in sec_set:
        story.append(Paragraph("8. Anomaly & Outlier Detection", h1_style))
        if anomalies.get("available"):
            story.append(
                Paragraph(
                    f"{anomalies['method'].upper()} detected {anomalies['total_anomalies_detected']} unusual records "
                    f"({anomalies['anomaly_rate_pct']}% of {anomalies['rows_evaluated']} evaluated rows). {anomalies['disclaimer']}",
                    body_style,
                )
            )
            for a in anomalies.get("anomalies", [])[:6]:
                story.append(Paragraph(f"• Row {a['row_index']} (score={a['anomaly_score']}): {a['explanation']}", body_style))
        else:
            story.append(Paragraph(anomalies.get("reason", "Not applicable."), body_style))

    # 10. Insights & Recommendations
    if "insights" in sec_set or "recommendations" in sec_set:
        story.append(Paragraph("9. Findings, Business Insights & Recommendations", h1_style))
        for ins in insights_bundle.get("insights", []):
            story.append(Paragraph(f"<b>[{ins['category'].upper()}] {ins['title']}</b>", h2_style))
            story.append(Paragraph(f"{ins['finding']} <i>({ins['supporting_metric']})</i>", body_style))
            story.append(Paragraph(f"Explanation: {ins['explanation']} Implication: {ins['implication']}", body_style))

    # 11. Limitations & Conclusion
    if "limitations" in sec_set:
        story.append(Paragraph("10. Analytical Limitations & Conclusion", h1_style))
        story.append(
            Paragraph(
                "All statistics, correlations, anomaly flags, and insights in this report were computed directly from the uploaded dataset. "
                "Statistical associations do not imply causation, and sample size, missingness, and unmeasured confounding factors should be considered before operational decisions.",
                body_style,
            )
        )

    doc.build(story, onFirstPage=_on_page, onLaterPages=_on_page)
    return output_path
