import json
from typing import Any, Dict, List, Optional

import pandas as pd

from app.ai.llm_provider import get_llm_provider, safe_parse_json
from app.analytics.anomaly_detection import detect_anomalies
from app.analytics.correlation import compute_correlations
from app.analytics.data_quality import assess_data_quality
from app.analytics.eda import run_automated_eda
from app.analytics.forecasting import run_time_series_analysis
from app.analytics.profiling import profile_dataset


async def generate_insights_for_dataset(
    df: pd.DataFrame,
    dataset_name: str,
    profile: Optional[Dict[str, Any]] = None,
    quality: Optional[Dict[str, Any]] = None,
    eda: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Generate evidence-backed analytical insights strictly from computed statistics.
    Enriches narrative explanations via LLM when configured, without ever altering or inventing numbers.
    """
    prof = profile or profile_dataset(df)
    qual = quality or assess_data_quality(df)
    eda_res = eda or run_automated_eda(df)
    corr_res = compute_correlations(df)
    anom_res = detect_anomalies(df, method="iqr", max_records=10)

    insights: List[Dict[str, Any]] = []

    # 1. Key Findings: Dataset scale & structure
    insights.append(
        {
            "category": "key_finding",
            "title": "Dataset Scale & Completeness Overview",
            "finding": f"'{dataset_name}' contains {prof['row_count']:,} records across {prof['column_count']} columns with an overall Data Quality Score of {qual['quality_score']}/100 ({qual['grade']}).",
            "supporting_metric": f"Quality Score: {qual['quality_score']}/100 | Missing: {prof['missing_pct']}% | Duplicates: {prof['duplicate_rows']}",
            "column_name": None,
            "evidence": {
                "rows": prof["row_count"],
                "columns": prof["column_count"],
                "quality_score": qual["quality_score"],
                "missing_pct": prof["missing_pct"],
            },
            "explanation": f"Detected {prof['type_distribution'].get('numeric', 0)} numeric, {prof['type_distribution'].get('categorical', 0)} categorical, and {prof['type_distribution'].get('datetime', 0)} datetime columns.",
            "implication": "High completeness supports reliable aggregation, whereas missing values or duplicates should be addressed prior to predictive modeling.",
            "confidence": "observed_fact",
            "limitation": "Automated profiling relies on sample values for mixed-type text inference.",
            "source": "deterministic",
        }
    )

    # 2. Dominant numeric metric distribution
    num_list = eda_res.get("numerical_analysis") or []
    if num_list:
        primary_num = num_list[0]
        skew_val = primary_num.get("skewness")
        skew_desc = (
            f"skewness={skew_val:.2f}, indicating an asymmetric tail"
            if skew_val is not None and abs(skew_val) >= 0.75
            else "balanced distribution"
        )
        insights.append(
            {
                "category": "key_finding",
                "title": f"Distribution Profile of {primary_num['column']}",
                "finding": f"'{primary_num['column']}' averages {primary_num['mean']:,} (median {primary_num['median']:,}), spanning from {primary_num['min']:,} to {primary_num['max']:,}.",
                "supporting_metric": f"Mean={primary_num['mean']} | Median={primary_num['median']} | Std={primary_num['std']}",
                "column_name": primary_num["column"],
                "evidence": {
                    "mean": primary_num["mean"],
                    "median": primary_num["median"],
                    "iqr": primary_num["iqr"],
                    "skewness": skew_val,
                },
                "explanation": f"The spread (IQR={primary_num['iqr']}) and {skew_desc} show whether extreme values pull the average away from the typical median record.",
                "implication": "When mean and median diverge substantially, median and IQR provide a more robust measure of typical performance.",
                "confidence": "observed_fact",
                "limitation": f"{primary_num['missing_count']} missing records were excluded from this calculation.",
                "source": "deterministic",
            }
        )

    # 3. Positive & Negative Insights from Group Relationships and Category Leaders
    rels = eda_res.get("group_relationships") or []
    if rels:
        top_rel = rels[0]
        gs = top_rel.get("group_summary") or []
        if len(gs) >= 2:
            best = gs[0]
            worst = gs[-1]
            cat_c = top_rel["categorical_column"]
            num_c = top_rel["numeric_column"]
            p_val = top_rel.get("anova_p_value")
            sig_txt = f" (ANOVA p={p_val:.4f})" if p_val is not None else ""

            insights.append(
                {
                    "category": "positive",
                    "title": f"Top Performing {cat_c}: {best['group']}",
                    "finding": f"Segment '{best['group']}' in '{cat_c}' leads '{num_c}' with an average of {best['mean']:,} across {best['count']} records.",
                    "supporting_metric": f"Mean {num_c}={best['mean']} | Total={best['sum']}",
                    "column_name": cat_c,
                    "evidence": best,
                    "explanation": f"Compared against all groups in '{cat_c}', '{best['group']}' achieves the highest mean '{num_c}'{sig_txt}.",
                    "implication": "Analyzing operational drivers behind this top segment can guide replication strategies across other segments.",
                    "confidence": "statistical_interpretation" if p_val is not None else "observed_fact",
                    "limitation": "Group averages do not control for confounding variables or unequal sample sizes.",
                    "source": "deterministic",
                }
            )

            insights.append(
                {
                    "category": "negative",
                    "title": f"Underperforming {cat_c}: {worst['group']}",
                    "finding": f"Segment '{worst['group']}' in '{cat_c}' records the lowest average '{num_c}' at {worst['mean']:,} ({worst['count']} records).",
                    "supporting_metric": f"Mean {num_c}={worst['mean']} vs Leader={best['mean']}",
                    "column_name": cat_c,
                    "evidence": {"lowest": worst, "highest": best, "anova_p_value": p_val},
                    "explanation": f"'{worst['group']}' trails the leading group by {round(best['mean'] - worst['mean'], 2):,} units on average.",
                    "implication": "Targeted root-cause investigation or resource reallocation in this segment may yield measurable gains.",
                    "confidence": "statistical_interpretation" if p_val is not None else "observed_fact",
                    "limitation": "Small group counts can increase variance; verify volume before taking corrective action.",
                    "source": "deterministic",
                }
            )

    # 4. Negative Insight from Data Quality issues
    high_issues = [i for i in qual.get("issues", []) if i["severity"] in {"high", "medium"}]
    if high_issues:
        top_issue = high_issues[0]
        insights.append(
            {
                "category": "negative",
                "title": f"Data Quality Risk: {top_issue['issue_name']}",
                "finding": f"{top_issue['affected_records']:,} records ({top_issue['affected_pct']}%) in '{top_issue['affected_column']}' exhibit {top_issue['issue_name'].lower()}.",
                "supporting_metric": f"Severity: {top_issue['severity'].upper()} | Affected: {top_issue['affected_pct']}%",
                "column_name": top_issue["affected_column"],
                "evidence": top_issue,
                "explanation": top_issue["explanation"],
                "implication": "Unresolved quality defects can distort averages, break joins, and degrade predictive accuracy.",
                "confidence": "observed_fact",
                "limitation": "Automated checks flag statistical/structural symptoms; domain context confirms true validity.",
                "source": "deterministic",
            }
        )

    # 5. Hidden Pattern: Strong Correlations
    if corr_res.get("available"):
        strong = (corr_res.get("strong_positive") or []) + (corr_res.get("strong_negative") or [])
        if strong:
            pair = strong[0]
            insights.append(
                {
                    "category": "hidden_pattern",
                    "title": f"Strong Relationship: {pair['column_a']} & {pair['column_b']}",
                    "finding": f"'{pair['column_a']}' and '{pair['column_b']}' exhibit a strong correlation (Pearson r={pair['pearson_r']:.3f}, Spearman ρ={pair['spearman_rho']}).",
                    "supporting_metric": f"r={pair['pearson_r']:.3f} | p-value={pair['p_value']} | n={pair['sample_size']}",
                    "column_name": f"{pair['column_a']}, {pair['column_b']}",
                    "evidence": pair,
                    "explanation": pair["interpretation"],
                    "implication": "Highly correlated features carry overlapping predictive information; consider multicollinearity when building linear models.",
                    "confidence": "statistical_interpretation",
                    "limitation": "Correlation reflects linear/monotonic association only and does not prove causation.",
                    "source": "deterministic",
                }
            )

    # 6. Time-Series Trend Insight (if datetime present)
    dt_cols = eda_res.get("datetime_columns") or []
    if dt_cols and num_list:
        ts = run_time_series_analysis(df, dt_cols[0], num_list[0]["column"], periods=3)
        if ts.get("available"):
            direction = ts["trend_direction"]
            avg_g = ts.get("average_period_growth_pct")
            cat_type = "positive" if direction == "upward" else ("negative" if direction == "downward" else "key_finding")
            insights.append(
                {
                    "category": cat_type,
                    "title": f"{direction.title()} Temporal Trend in {num_list[0]['column']}",
                    "finding": f"Over {ts['observations']} {ts['frequency']} periods ({ts['span_days']} days), '{num_list[0]['column']}' shows an {direction} trajectory (slope={ts['trend_slope_per_period']}/period).",
                    "supporting_metric": f"Avg period growth: {avg_g}% | Observations: {ts['observations']}",
                    "column_name": dt_cols[0],
                    "evidence": {
                        "trend_direction": direction,
                        "slope": ts["trend_slope_per_period"],
                        "avg_growth_pct": avg_g,
                        "observations": ts["observations"],
                    },
                    "explanation": f"Resampled '{num_list[0]['column']}' along '{dt_cols[0]}' at frequency '{ts['frequency']}' shows a {direction} linear trend.",
                    "implication": "Sustained directional momentum should be factored into capacity planning and short-horizon forecasting.",
                    "confidence": "statistical_interpretation",
                    "limitation": ts.get("uncertainty_note"),
                    "source": "deterministic",
                }
            )

    # 7. Anomaly Insight
    if anom_res.get("available") and anom_res.get("total_anomalies_detected", 0) > 0:
        top_anom = anom_res["anomalies"][0]
        insights.append(
            {
                "category": "anomaly",
                "title": f"Statistical Outliers Detected ({anom_res['total_anomalies_detected']} Records)",
                "finding": f"IQR analysis flagged {anom_res['total_anomalies_detected']} unusual records ({anom_res['anomaly_rate_pct']}% of evaluated rows). Top outlier (row {top_anom['row_index']}): {top_anom['explanation']}.",
                "supporting_metric": f"Anomalies: {anom_res['total_anomalies_detected']} ({anom_res['anomaly_rate_pct']}%) | Max z-score={top_anom['anomaly_score']}",
                "column_name": ", ".join(anom_res["columns_analyzed"][:3]),
                "evidence": {"total": anom_res["total_anomalies_detected"], "top_anomaly": top_anom},
                "explanation": anom_res["disclaimer"],
                "implication": "Inspect flagged records to determine whether they represent genuine high-impact events or data entry errors.",
                "confidence": "statistical_interpretation",
                "limitation": "Outliers are flagged statistically; domain validation is required before removal.",
                "source": "deterministic",
            }
        )

    # 8. Business Insight & Actionable Recommendations
    if num_list and (eda_res.get("categorical_analysis") or []):
        top_cat = eda_res["categorical_analysis"][0]
        mf = top_cat.get("most_frequent")
        if mf:
            insights.append(
                {
                    "category": "business",
                    "title": f"Concentration in {top_cat['column']}",
                    "finding": f"Category '{mf['category']}' accounts for {mf['percentage']}% of records ({mf['count']:,} rows) in '{top_cat['column']}'.",
                    "supporting_metric": f"Share: {mf['percentage']}% | Unique categories: {top_cat['unique_categories']}",
                    "column_name": top_cat["column"],
                    "evidence": mf,
                    "explanation": "Understanding concentration reveals where operational volume and potential dependency risks reside.",
                    "implication": "High concentration in a single segment creates both efficiency leverage and vulnerability to segment-specific shifts.",
                    "confidence": "observed_fact",
                    "limitation": "Record frequency may differ from revenue or value concentration.",
                    "source": "deterministic",
                }
            )

    # Actionable recommendations derived from observed findings
    if qual["quality_score"] < 90 and qual.get("issues"):
        first_iss = qual["issues"][0]
        insights.append(
            {
                "category": "recommendation",
                "title": f"Remediate {first_iss['issue_name']} in '{first_iss['affected_column']}'",
                "finding": first_iss["recommended_correction"],
                "supporting_metric": f"Will address {first_iss['affected_records']} affected rows ({first_iss['affected_pct']}%)",
                "column_name": first_iss["affected_column"],
                "evidence": first_iss,
                "explanation": f"Resolving this {first_iss['severity']}-severity issue improves the current {qual['quality_score']}/100 Data Quality Score.",
                "implication": "Cleaner inputs yield more trustworthy KPIs, charts, and downstream machine learning models.",
                "confidence": "recommendation",
                "limitation": "Preview cleaning changes in Data Quality before committing to the cleaned dataset.",
                "source": "deterministic",
            }
        )

    if prof.get("potential_targets"):
        pt = prof["potential_targets"][0]
        insights.append(
            {
                "category": "recommendation",
                "title": f"Explore Predictive Modeling for '{pt['column']}'",
                "finding": f"Run a {pt['task']} model targeting '{pt['column']}' in Advanced Analytics to quantify key feature drivers.",
                "supporting_metric": f"Candidate task: {pt['task'].title()} | Rows: {prof['row_count']}",
                "column_name": pt["column"],
                "evidence": pt,
                "explanation": pt["reason"],
                "implication": "Evaluating feature importances on held-out test splits helps prioritize measurable levers.",
                "confidence": "recommendation",
                "limitation": "Model usefulness depends on held-out R² or F1 performance, not mere completion.",
                "source": "deterministic",
            }
        )

    # Optional Gemini executive synthesis grounded strictly in computed facts
    llm = get_llm_provider()
    executive_summary = None
    ai_used = False
    if llm.is_configured:
        facts_payload = [
            {"category": ins["category"], "title": ins["title"], "finding": ins["finding"], "metric": ins["supporting_metric"]}
            for ins in insights
        ]
        sys_prompt = (
            "You are a Principal Data Analyst writing an executive summary for a user's dataset. "
            "CRITICAL RULE: Only cite numbers and facts explicitly present in the provided JSON findings. "
            "Never invent statistics, never claim causation from correlation, and clearly separate observed facts from recommendations. "
            "Return JSON with keys: executive_summary (string, 3-4 concise sentences) and key_takeaways (list of up to 3 strings)."
        )
        user_prompt = f"Dataset: {dataset_name}\nVerified Findings:\n{json.dumps(facts_payload, indent=2)}"
        raw = await llm.generate_text(sys_prompt, user_prompt, json_mode=True)
        parsed = safe_parse_json(raw)
        if parsed and parsed.get("executive_summary"):
            executive_summary = parsed["executive_summary"]
            ai_used = True

    if not executive_summary:
        executive_summary = (
            f"Analysis of '{dataset_name}' ({prof['row_count']:,} rows, {prof['column_count']} columns) achieved a Data Quality Score of "
            f"{qual['quality_score']}/100 ({qual['grade']}). "
            + (insights[1]["finding"] + " " if len(insights) > 1 else "")
            + f"A total of {len(insights)} evidence-backed findings and recommendations were derived directly from the computed dataset metrics."
        )

    return {
        "executive_summary": executive_summary,
        "ai_provider_used": llm.provider_name if ai_used else "deterministic-engine",
        "insights": insights,
    }
