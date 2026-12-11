import html
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


def generate_html_report(
    output_path: Path,
    report_title: str,
    dataset_meta: Dict[str, Any],
    profile: Dict[str, Any],
    quality: Dict[str, Any],
    eda: Dict[str, Any],
    correlation: Dict[str, Any],
    anomalies: Dict[str, Any],
    insights_bundle: Dict[str, Any],
) -> Path:
    """Generate a standalone, self-contained HTML analytical report."""
    esc = html.escape
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    num_rows_html = "".join(
        f"<tr><td>{esc(n['column'])}</td><td>{n['count']}</td><td>{n['mean']}</td>"
        f"<td>{n['median']}</td><td>{n['std']}</td><td>{n['min']}</td><td>{n['max']}</td></tr>"
        for n in (eda.get("numerical_analysis") or [])
    )

    quality_rows_html = "".join(
        f"<tr><td><span class='badge {esc(i['severity'])}'>{esc(i['severity'].upper())}</span></td>"
        f"<td>{esc(i['issue_name'])}</td><td>{esc(i['affected_column'])}</td>"
        f"<td>{i['affected_records']} ({i['affected_pct']}%)</td><td>{esc(i['recommended_correction'])}</td></tr>"
        for i in (quality.get("issues") or [])
    )

    insights_html = "".join(
        f"<div class='card'><h3>[{esc(ins['category'].upper())}] {esc(ins['title'])}</h3>"
        f"<p><strong>{esc(ins['finding'])}</strong></p>"
        f"<p class='meta'>{esc(str(ins.get('supporting_metric', '')))}</p>"
        f"<p>{esc(ins['explanation'])}</p></div>"
        for ins in (insights_bundle.get("insights") or [])
    )

    html_doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{esc(report_title)}</title>
<style>
body {{ font-family: Inter, system-ui, sans-serif; background: #0f172a; color: #e2e8f0; margin: 0; padding: 32px; line-height: 1.6; }}
.container {{ max-width: 1080px; margin: 0 auto; }}
h1 {{ color: #f8fafc; margin-bottom: 4px; }}
h2 {{ color: #818cf8; border-bottom: 1px solid #1e293b; padding-bottom: 8px; margin-top: 32px; }}
.kpi-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 16px; margin: 20px 0; }}
.kpi {{ background: #1e293b; padding: 16px; border-radius: 10px; border: 1px solid #334155; }}
.kpi .label {{ font-size: 12px; color: #94a3b8; text-transform: uppercase; }}
.kpi .val {{ font-size: 24px; font-weight: 700; color: #f8fafc; margin-top: 4px; }}
.card {{ background: #1e293b; padding: 16px; border-radius: 10px; border: 1px solid #334155; margin-bottom: 12px; }}
.meta {{ font-size: 13px; color: #38bdf8; }}
table {{ width: 100%; border-collapse: collapse; margin-top: 12px; background: #1e293b; border-radius: 8px; overflow: hidden; }}
th, td {{ text-align: left; padding: 10px 12px; border-bottom: 1px solid #334155; font-size: 13px; }}
th {{ background: #020617; color: #94a3b8; }}
.badge {{ padding: 2px 8px; border-radius: 999px; font-size: 11px; font-weight: 600; }}
.high {{ background: #7f1d1d; color: #fecaca; }}
.medium {{ background: #78350f; color: #fde68a; }}
.low {{ background: #1e3a8a; color: #bfdbfe; }}
</style>
</head>
<body>
<div class="container">
  <p class="meta">DATAMIND AI ANALYTICAL REPORT • Generated {esc(now_str)}</p>
  <h1>{esc(report_title)}</h1>
  <p>Dataset: <strong>{esc(str(dataset_meta.get('name', '')))}</strong> ({esc(str(dataset_meta.get('original_filename', '')))})</p>

  <div class="kpi-grid">
    <div class="kpi"><div class="label">Rows</div><div class="val">{profile['row_count']:,}</div></div>
    <div class="kpi"><div class="label">Columns</div><div class="val">{profile['column_count']}</div></div>
    <div class="kpi"><div class="label">Data Quality</div><div class="val">{quality['quality_score']}/100</div></div>
    <div class="kpi"><div class="label">Missing Cells</div><div class="val">{profile['missing_pct']}%</div></div>
  </div>

  <h2>Executive Summary</h2>
  <div class="card"><p>{esc(insights_bundle.get('executive_summary', ''))}</p></div>

  <h2>Descriptive Statistics</h2>
  <table>
    <thead><tr><th>Column</th><th>Count</th><th>Mean</th><th>Median</th><th>Std Dev</th><th>Min</th><th>Max</th></tr></thead>
    <tbody>{num_rows_html or "<tr><td colspan='7'>No numeric columns found.</td></tr>"}</tbody>
  </table>

  <h2>Data Quality Assessment</h2>
  <table>
    <thead><tr><th>Severity</th><th>Issue</th><th>Column</th><th>Affected</th><th>Recommendation</th></tr></thead>
    <tbody>{quality_rows_html or "<tr><td colspan='5'>No data quality issues detected.</td></tr>"}</tbody>
  </table>

  <h2>AI Insights & Recommendations</h2>
  {insights_html}

  <h2>Anomaly Summary</h2>
  <div class="card"><p>{esc(anomalies.get('disclaimer', anomalies.get('reason', 'Not applicable')))} — Detected: {anomalies.get('total_anomalies_detected', 0)}</p></div>

  <h2>Analytical Limitations</h2>
  <div class="card"><p>{esc(correlation.get('causation_note', 'Correlation does not imply causation.'))}</p></div>
</div>
</body>
</html>
"""
    output_path.write_text(html_doc, encoding="utf-8")
    return output_path
