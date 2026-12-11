import json
import re
from typing import Any, Dict, List, Optional

import pandas as pd

from app.ai.insight_generator import generate_insights_for_dataset
from app.ai.llm_provider import get_llm_provider, safe_parse_json
from app.ai.operation_registry import APPROVED_OPERATIONS, execute_validated_operation


def _match_column_in_question(question: str, columns: List[str], prefer_numeric: Optional[bool] = None, df: Optional[pd.DataFrame] = None) -> Optional[str]:
    q_low = question.lower()
    # Sort columns by length descending so more specific names match first
    candidates = sorted(columns, key=lambda c: len(str(c)), reverse=True)
    for col in candidates:
        c_str = str(col)
        c_low = c_str.lower()
        c_spaced = c_low.replace("_", " ")
        if c_low in q_low or c_spaced in q_low:
            if prefer_numeric is not None and df is not None:
                is_num = pd.api.types.is_numeric_dtype(df[c_str])
                if is_num != prefer_numeric:
                    continue
            return c_str
    return None


def _heuristic_plan(question: str, df: pd.DataFrame) -> Dict[str, Any]:
    """Deterministic intent & entity parser when LLM is unavailable or for exact analytical queries."""
    q = question.lower()
    cols = [str(c) for c in df.columns]
    num_cols = [c for c in cols if pd.api.types.is_numeric_dtype(df[c])]
    cat_cols = [c for c in cols if not pd.api.types.is_numeric_dtype(df[c])]

    matched_num = _match_column_in_question(q, cols, prefer_numeric=True, df=df) or (num_cols[0] if num_cols else None)
    matched_cat = _match_column_in_question(q, cols, prefer_numeric=False, df=df) or (cat_cols[0] if cat_cols else None)

    if any(w in q for w in ["limitation", "caveat", "weakness", "missing", "problem"]):
        return {"operation": "dataset_limitations", "params": {}}

    if any(w in q for w in ["explain this dataset", "describe this dataset", "overview", "what is this data", "columns"]):
        return {"operation": "dataset_overview", "params": {}}

    if any(w in q for w in ["correlation", "heatmap", "relationship", "related"]):
        return {"operation": "correlation_analysis", "params": {}}

    if any(w in q for w in ["outlier", "anomal", "unusual", "weird", "spike"]):
        return {"operation": "anomaly_scan", "params": {"method": "iqr", "column": matched_num}}

    if any(w in q for w in ["predict", "forecast", "next ", "future"]):
        m = re.search(r"next\s+(\d+)", q)
        periods = int(m.group(1)) if m else 3
        return {"operation": "forecast_series", "params": {"metric": matched_num, "periods": min(periods, 24)}}

    if any(w in q for w in ["growth", "monthly", "trend", "over time", "compare two", "year"]):
        return {"operation": "trend_growth", "params": {"metric": matched_num}}

    if any(w in q for w in ["chart", "plot", "graph", "visualiz"]):
        ctype = "bar"
        if "line" in q or "trend" in q:
            ctype = "line"
        elif "scatter" in q:
            ctype = "scatter"
        elif "pie" in q or "donut" in q:
            ctype = "donut"
        elif "hist" in q or "distribution" in q:
            ctype = "histogram"
        elif "box" in q:
            ctype = "box"
        return {
            "operation": "generate_chart",
            "params": {
                "chart_type": ctype,
                "x_column": matched_cat or (num_cols[0] if num_cols else cols[0]),
                "y_column": matched_num,
                "aggregation": "sum",
            },
        }

    if any(w in q for w in ["top ", "highest", "best", "lowest", "worst", "bottom "]):
        m = re.search(r"(?:top|bottom)\s+(\d+)", q)
        limit = int(m.group(1)) if m else 10
        ascending = any(w in q for w in ["lowest", "worst", "bottom", "smallest", "least"])
        agg = "mean" if any(w in q for w in ["average", "avg", "mean"]) else "sum"
        if matched_cat and matched_num:
            return {
                "operation": "group_aggregation",
                "params": {"group_by": matched_cat, "metric": matched_num, "agg": agg, "ascending": ascending, "limit": limit},
            }
        return {"operation": "top_records", "params": {"sort_by": matched_num or cols[0], "ascending": ascending, "limit": limit}}

    if any(w in q for w in ["average", "mean", "median", "sum", "total", "min", "max", "std"]):
        if matched_cat and matched_num and any(w in q for w in ["by ", "per ", "each ", "across "]):
            agg = "mean" if any(w in q for w in ["average", "mean", "avg"]) else "sum"
            return {"operation": "group_aggregation", "params": {"group_by": matched_cat, "metric": matched_num, "agg": agg, "limit": 10}}
        return {"operation": "column_stats", "params": {"column": matched_num or matched_cat}}

    return {"operation": "column_stats", "params": {"column": matched_num or matched_cat}}


def _format_deterministic_answer(question: str, result: Dict[str, Any], filter_notes: List[str]) -> str:
    op = result.get("operation")
    prefix = ""
    if filter_notes:
        prefix = f"*Active Filters Applied: {'; '.join(filter_notes)}*\n\n"

    if op == "dataset_overview":
        cols_preview = ", ".join(f"`{c['name']}` ({c['type']})" for c in result["columns"][:12])
        return (
            f"{prefix}**Dataset Overview:**\n"
            f"- **Dimensions:** {result['row_count']:,} rows × {result['column_count']} columns\n"
            f"- **Data Quality Score:** {result['quality_score']}/100 ({result['quality_grade']})\n"
            f"- **Missing Cells:** {result['missing_pct']}% | **Duplicate Rows:** {result['duplicate_rows']:,}\n"
            f"- **Columns:** {cols_preview}"
            + (" ..." if len(result["columns"]) > 12 else "")
        )

    if op == "column_stats":
        if "column" in result:
            if result.get("dtype") == "numeric":
                return (
                    f"{prefix}**Statistics for `{result['column']}`** (n={result['count']:,}, missing={result['missing']}):\n"
                    f"- **Mean:** {result['mean']:,} | **Median:** {result['median']:,}\n"
                    f"- **Min / Max:** {result['min']:,} / {result['max']:,} | **Std Dev:** {result['std']}\n"
                    f"- **Total Sum:** {result['sum']:,}"
                )
            top_str = ", ".join(f"{t['value']} ({t['count']:,})" for t in result.get("top_values", [])[:5])
            return (
                f"{prefix}**Category Summary for `{result['column']}`** ({result['unique_values']} unique values, n={result['count']:,}):\n"
                f"- **Top Values:** {top_str}"
            )
        num_lines = [
            f"- `{n['column']}`: mean={n['mean']}, median={n['median']}, min={n['min']}, max={n['max']}"
            for n in result.get("numerical_summary", [])
        ]
        return f"{prefix}**Computed Column Summaries:**\n" + ("\n".join(num_lines) or "No numeric columns found.")

    if op == "group_aggregation":
        rows = result.get("results", [])
        if not rows:
            return f"{prefix}No grouped results were produced for `{result.get('group_by')}`."
        metric = result.get("metric", "count")
        agg = result.get("aggregation", "sum")
        lines = [
            f"{i+1}. **{r['group']}**: {r.get('value', r.get('count')):,}"
            for i, r in enumerate(rows[:10])
        ]
        return (
            f"{prefix}**{metric} ({agg}) by `{result['group_by']}`:**\n"
            + "\n".join(lines)
            + "\n\nAn interactive chart has been generated below from these exact figures."
        )

    if op == "top_records":
        recs = result.get("records", [])
        return (
            f"{prefix}Retrieved the top {len(recs)} records ordered by `{result['sort_by']}` "
            f"({'ascending' if result['ascending'] else 'descending'}). View the structured table in the evidence drawer below."
        )

    if op == "correlation_analysis":
        corr = result.get("correlation", {})
        if not corr.get("available"):
            return f"{prefix}{corr.get('reason', 'Correlation could not be computed.')}"
        pos = corr.get("strong_positive", [])
        neg = corr.get("strong_negative", [])
        lines = []
        for p in pos[:4]:
            lines.append(f"- **Positive:** `{p['column_a']}` & `{p['column_b']}` (r={p['pearson_r']:.3f}, p={p['p_value']})")
        for n in neg[:4]:
            lines.append(f"- **Negative:** `{n['column_a']}` & `{n['column_b']}` (r={n['pearson_r']:.3f}, p={n['p_value']})")
        if not lines:
            lines.append("- No strong linear correlations (|r| ≥ 0.5) were detected among numeric columns.")
        return f"{prefix}**Correlation Analysis:**\n" + "\n".join(lines) + f"\n\n*Note: {corr.get('causation_note')}*"

    if op == "anomaly_scan":
        ar = result.get("anomaly_result", {})
        if not ar.get("available"):
            return f"{prefix}{ar.get('reason')}"
        items = ar.get("anomalies", [])
        lines = [f"- **Row {a['row_index']}** (score={a['anomaly_score']}): {a['explanation']}" for a in items[:5]]
        return (
            f"{prefix}**Outlier Scan ({ar['method'].upper()}):** Detected {ar['total_anomalies_detected']:,} unusual records "
            f"({ar['anomaly_rate_pct']}% of {ar['rows_evaluated']:,} rows evaluated).\n"
            + ("\n".join(lines) if lines else "No extreme outliers exceeded the threshold.")
            + f"\n\n*{ar['disclaimer']}*"
        )

    if op in {"trend_growth", "forecast_series"}:
        ts = result.get("time_series") or result.get("forecast_result") or {}
        if not ts.get("available"):
            return f"{prefix}{ts.get('reason', 'Temporal analysis unavailable.')}"
        lines = [
            f"- **Time Column:** `{ts['date_column']}` | **Metric:** `{ts['target_column']}`",
            f"- **Trajectory:** {ts['trend_direction'].title()} (slope={ts['trend_slope_per_period']}/period, avg growth={ts.get('average_period_growth_pct')}%)",
        ]
        if ts.get("forecast_eligible") and ts.get("forecast"):
            fc_str = ", ".join(f"{f['date']}: {f['forecast']:,.2f} [{f['lower_95']:,.2f} to {f['upper_95']:,.2f}]" for f in ts["forecast"])
            lines.append(f"- **Forecast ({ts['model_used']}):** {fc_str}")
        if ts.get("uncertainty_note"):
            lines.append(f"- **Limitations:** {ts['uncertainty_note']}")
        return f"{prefix}**Time-Series & Forecast Analysis:**\n" + "\n".join(lines)

    if op == "generate_chart":
        ch = result.get("chart", {})
        return f"{prefix}**Generated Visualization:** {ch.get('title')}\n\n{ch.get('explanation', '')}"

    if op == "dataset_limitations":
        lims = result.get("limitations", [])
        if not lims:
            return f"{prefix}No major structural limitations were detected (Quality Score: {result.get('quality_score')}/100). Standard statistical caution around confounding variables still applies."
        return f"{prefix}**Dataset Limitations & Caveats (Quality Score {result.get('quality_score')}/100):**\n" + "\n".join(
            f"- {l}" for l in lims
        )

    return f"{prefix}Analysis completed."


async def answer_natural_language_query(
    df: pd.DataFrame,
    dataset_name: str,
    question: str,
    history: List[Dict[str, str]],
    filter_notes: List[str],
) -> Dict[str, Any]:
    """
    Answer a natural-language question using the controlled operation registry.
    Never runs arbitrary code and never fabricates statistics.
    """
    q_low = question.lower()

    # Special comprehensive intents: executive summary / insights / recommendations
    if any(w in q_low for w in ["executive summary", "important insight", "key insight", "recommendation", "give me five"]):
        ins_bundle = await generate_insights_for_dataset(df, dataset_name)
        recs = [i for i in ins_bundle["insights"] if i["category"] == "recommendation"]
        findings = [i for i in ins_bundle["insights"] if i["category"] != "recommendation"]
        prefix = f"*Active Filters Applied: {'; '.join(filter_notes)}*\n\n" if filter_notes else ""
        lines = [f"{prefix}**Executive Summary for `{dataset_name}`:**\n{ins_bundle['executive_summary']}\n"]
        if findings:
            lines.append("**Key Evidence-Backed Findings:**")
            for f in findings[:5]:
                lines.append(f"- **{f['title']}**: {f['finding']} (*{f['supporting_metric']}*)")
        if recs:
            lines.append("\n**Actionable Recommendations:**")
            for r in recs[:5]:
                lines.append(f"- **{r['title']}**: {r['finding']}")
        return {
            "answer": "\n".join(lines),
            "operation_spec": {"operation": "insight_synthesis", "params": {}},
            "computed_result": {"executive_summary": ins_bundle["executive_summary"], "insights_count": len(ins_bundle["insights"])},
            "chart_spec": None,
        }

    llm = get_llm_provider()
    plan: Optional[Dict[str, Any]] = None

    if llm.is_configured:
        schema_summary = [
            {"name": str(c), "dtype": str(df[c].dtype), "nunique": int(df[c].nunique(dropna=True))}
            for c in df.columns[:40]
        ]
        planner_sys = (
            "You are a query planner for DataMind AI. Map the user's data question to ONE validated operation from:\n"
            f"{sorted(APPROVED_OPERATIONS)}\n"
            "Return ONLY a JSON object: {\"operation\": \"...\", \"params\": {...}}.\n"
            "Parameter schemas:\n"
            "- dataset_overview: {}\n"
            "- column_stats: {\"column\": \"exact_col_name_or_null\"}\n"
            "- group_aggregation: {\"group_by\": \"col\", \"metric\": \"numeric_col_or_null\", \"agg\": \"sum|mean|median|count|min|max\", \"ascending\": false, \"limit\": 10}\n"
            "- top_records: {\"sort_by\": \"col\", \"ascending\": false, \"limit\": 10}\n"
            "- correlation_analysis: {}\n"
            "- anomaly_scan: {\"method\": \"iqr|zscore|isolation_forest\", \"column\": \"optional_col\"}\n"
            "- trend_growth: {\"date_column\": \"optional_col\", \"metric\": \"optional_col\"}\n"
            "- forecast_series: {\"date_column\": \"optional_col\", \"metric\": \"optional_col\", \"periods\": 3}\n"
            "- generate_chart: {\"chart_type\": \"bar|horizontal_bar|line|area|donut|histogram|box|scatter|correlation_matrix\", \"x_column\": \"col\", \"y_column\": \"optional_col\", \"aggregation\": \"sum|mean|count\"}\n"
            "- dataset_limitations: {}\n"
        )
        planner_user = f"Dataset '{dataset_name}' ({len(df)} rows). Columns: {json.dumps(schema_summary)}\nQuestion: {question}"
        raw_plan = await llm.generate_text(planner_sys, planner_user, history=history, json_mode=True)
        parsed = safe_parse_json(raw_plan)
        if parsed and parsed.get("operation") in APPROVED_OPERATIONS:
            plan = {"operation": parsed["operation"], "params": parsed.get("params") or {}}

    if plan is None:
        plan = _heuristic_plan(question, df)

    try:
        computed = execute_validated_operation(df, plan["operation"], plan.get("params", {}))
    except Exception as exc:
        # Fallback safely to overview/stats if planner picked incompatible column
        plan = _heuristic_plan(question, df)
        try:
            computed = execute_validated_operation(df, plan["operation"], plan.get("params", {}))
        except Exception:
            return {
                "answer": f"Could not execute the requested calculation on `{dataset_name}`: {exc}",
                "operation_spec": plan,
                "computed_result": {"error": str(exc)},
                "chart_spec": None,
            }

    chart_spec = computed.pop("chart", None)
    answer_text = None

    if llm.is_configured:
        ans_sys = (
            "You are DataMind AI, an expert data analyst. Answer the user's question clearly using ONLY the computed JSON result below. "
            "Never invent numbers or facts not in the JSON. Distinguish observed facts from forecasts/interpretations. "
            "If active filters were applied, mention them clearly."
        )
        ans_user = (
            f"Question: {question}\n"
            f"Active Filters: {filter_notes if filter_notes else 'None'}\n"
            f"Computed Result:\n{json.dumps(computed, default=str)[:6000]}"
        )
        answer_text = await llm.generate_text(ans_sys, ans_user, history=history, json_mode=False)

    if not answer_text:
        answer_text = _format_deterministic_answer(question, computed, filter_notes)

    return {
        "answer": answer_text,
        "operation_spec": plan,
        "computed_result": computed,
        "chart_spec": chart_spec,
    }
