from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor
from sklearn.preprocessing import StandardScaler


def detect_anomalies(
    df: pd.DataFrame,
    columns: Optional[List[str]] = None,
    method: str = "iqr",
    threshold: Optional[float] = None,
    contamination: float = 0.05,
    max_records: int = 100,
) -> Dict[str, Any]:
    """
    Detect statistical outliers and multivariate anomalies using IQR, Z-score,
    Isolation Forest, or Local Outlier Factor.
    """
    numeric_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c]) and df[c].dropna().nunique() > 1]
    if columns:
        selected = [c for c in columns if c in numeric_cols]
    else:
        selected = numeric_cols[:10]

    if not selected:
        return {
            "available": False,
            "reason": "No suitable non-constant numeric columns found for anomaly detection.",
            "anomalies": [],
        }

    sub = df[selected].apply(pd.to_numeric, errors="coerce")
    valid_mask = sub.notna().all(axis=1)
    clean_sub = sub.loc[valid_mask]

    if len(clean_sub) < 10:
        return {
            "available": False,
            "reason": f"At least 10 complete numeric rows are required (found {len(clean_sub)}).",
            "anomalies": [],
        }

    anomalies: List[Dict[str, Any]] = []
    col_means = clean_sub.mean()
    col_stds = clean_sub.std().replace(0, 1.0)

    def _explain_row(idx: Any) -> str:
        row_vals = clean_sub.loc[idx]
        z_devs = ((row_vals - col_means) / col_stds).abs().sort_values(ascending=False)
        top_cols = z_devs.head(2).index.tolist()
        reasons = []
        for c in top_cols:
            val = row_vals[c]
            mean_v = col_means[c]
            z_v = (val - mean_v) / col_stds[c]
            direction = "above" if z_v > 0 else "below"
            reasons.append(f"'{c}'={val:.2f} ({abs(z_v):.1f}σ {direction} mean {mean_v:.2f})")
        return "Unusual due to " + "; ".join(reasons)

    if method == "iqr":
        factor = threshold if threshold is not None else 1.5
        flagged_indices = set()
        col_bounds: Dict[str, tuple[float, float]] = {}
        for c in selected:
            q1 = clean_sub[c].quantile(0.25)
            q3 = clean_sub[c].quantile(0.75)
            iqr = q3 - q1
            if iqr <= 0:
                continue
            lo, hi = q1 - factor * iqr, q3 + factor * iqr
            col_bounds[c] = (float(lo), float(hi))
            bad = clean_sub[(clean_sub[c] < lo) | (clean_sub[c] > hi)].index.tolist()
            flagged_indices.update(bad)

        for idx in list(flagged_indices)[:max_records]:
            row_dict = {str(k): (None if pd.isna(v) else (v.item() if hasattr(v, "item") else v)) for k, v in df.loc[idx].items()}
            z_max = float(((clean_sub.loc[idx] - col_means) / col_stds).abs().max())
            anomalies.append(
                {
                    "row_index": int(idx) if isinstance(idx, (int, np.integer)) else str(idx),
                    "anomaly_score": round(z_max, 3),
                    "explanation": _explain_row(idx),
                    "record": row_dict,
                }
            )
        total_detected = len(flagged_indices)

    elif method == "zscore":
        z_thresh = threshold if threshold is not None else 3.0
        z_mat = ((clean_sub - col_means) / col_stds).abs()
        max_z = z_mat.max(axis=1)
        flagged = max_z[max_z > z_thresh].sort_values(ascending=False)
        total_detected = int(len(flagged))
        for idx, score in flagged.head(max_records).items():
            row_dict = {str(k): (None if pd.isna(v) else (v.item() if hasattr(v, "item") else v)) for k, v in df.loc[idx].items()}
            anomalies.append(
                {
                    "row_index": int(idx) if isinstance(idx, (int, np.integer)) else str(idx),
                    "anomaly_score": round(float(score), 3),
                    "explanation": _explain_row(idx),
                    "record": row_dict,
                }
            )

    elif method in {"isolation_forest", "lof"}:
        scaler = StandardScaler()
        X_scaled = scaler.fit_transform(clean_sub.values)
        if method == "isolation_forest":
            model = IsolationForest(contamination=contamination, random_state=42, n_estimators=100)
            preds = model.fit_predict(X_scaled)
            # Lower decision_function -> more anomalous; invert so higher = more anomalous
            raw_scores = -model.decision_function(X_scaled)
        else:
            n_neighbors = min(20, max(2, len(clean_sub) - 1))
            model = LocalOutlierFactor(n_neighbors=n_neighbors, contamination=contamination)
            preds = model.fit_predict(X_scaled)
            raw_scores = -model.negative_outlier_factor_

        flagged_mask = preds == -1
        flagged_indices = clean_sub.index[flagged_mask]
        flagged_scores = raw_scores[flagged_mask]
        order = np.argsort(-flagged_scores)
        total_detected = int(len(flagged_indices))

        for pos in order[:max_records]:
            idx = flagged_indices[pos]
            score = float(flagged_scores[pos])
            row_dict = {str(k): (None if pd.isna(v) else (v.item() if hasattr(v, "item") else v)) for k, v in df.loc[idx].items()}
            anomalies.append(
                {
                    "row_index": int(idx) if isinstance(idx, (int, np.integer)) else str(idx),
                    "anomaly_score": round(score, 4),
                    "explanation": _explain_row(idx),
                    "record": row_dict,
                }
            )
    else:
        raise ValueError(f"Unsupported anomaly detection method: {method}")

    anomalies.sort(key=lambda x: x["anomaly_score"], reverse=True)

    return {
        "available": True,
        "method": method,
        "columns_analyzed": selected,
        "rows_evaluated": int(len(clean_sub)),
        "total_anomalies_detected": total_detected,
        "anomaly_rate_pct": round((total_detected / len(clean_sub)) * 100, 2),
        "anomalies": anomalies,
        "disclaimer": (
            "Statistical outliers represent unusual observations relative to the dataset distribution. "
            "They should not automatically be classified as data errors or fraudulent records without domain review."
        ),
    }
