from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import (
    GradientBoostingClassifier,
    GradientBoostingRegressor,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
    silhouette_score,
)
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import LabelEncoder, OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier, DecisionTreeRegressor


def _build_preprocessor(X: pd.DataFrame) -> tuple[ColumnTransformer, List[str], List[str]]:
    num_cols = [c for c in X.columns if pd.api.types.is_numeric_dtype(X[c])]
    cat_cols = [c for c in X.columns if c not in num_cols]

    transformers = []
    if num_cols:
        num_pipe = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="median")),
                ("scaler", StandardScaler()),
            ]
        )
        transformers.append(("num", num_pipe, num_cols))
    if cat_cols:
        # Limit high-cardinality categoricals cleanly via max_categories
        cat_pipe = Pipeline(
            [
                ("imputer", SimpleImputer(strategy="most_frequent")),
                ("ohe", OneHotEncoder(handle_unknown="ignore", max_categories=20, sparse_output=False)),
            ]
        )
        transformers.append(("cat", cat_pipe, cat_cols))

    return ColumnTransformer(transformers=transformers, remainder="drop"), num_cols, cat_cols


def _extract_feature_importances(
    pipeline: Pipeline, num_cols: List[str], cat_cols: List[str]
) -> List[Dict[str, Any]]:
    try:
        preprocessor: ColumnTransformer = pipeline.named_steps["prep"]
        model = pipeline.named_steps["model"]
        names: List[str] = []
        if num_cols:
            names.extend(num_cols)
        if cat_cols:
            ohe = preprocessor.named_transformers_["cat"].named_steps["ohe"]
            names.extend([str(n) for n in ohe.get_feature_names_out(cat_cols)])

        if hasattr(model, "feature_importances_"):
            scores = model.feature_importances_
        elif hasattr(model, "coef_"):
            coef = model.coef_
            scores = np.abs(coef).mean(axis=0) if coef.ndim > 1 else np.abs(coef)
        else:
            return []

        pairs = sorted(zip(names, scores), key=lambda x: float(x[1]), reverse=True)[:12]
        return [{"feature": n, "importance": round(float(v), 4)} for n, v in pairs]
    except Exception:
        return []


def run_predictive_model(
    df: pd.DataFrame,
    task_type: str,
    algorithm: str,
    feature_columns: List[str],
    target_column: Optional[str] = None,
    test_size: float = 0.2,
    n_clusters: int = 3,
) -> Dict[str, Any]:
    """
    Execute supervised ML (regression/classification) or unsupervised clustering (K-Means)
    with leakage protection, pipeline isolation, and honest reliability evaluation.
    """
    # Target leakage guard: strictly remove target_column from features
    safe_features = [c for c in feature_columns if c in df.columns and c != target_column]
    if not safe_features:
        return {"available": False, "reason": "At least one valid feature column (distinct from target) is required."}

    if task_type == "clustering":
        sub = df[safe_features].copy()
        if len(sub) < max(10, n_clusters * 3):
            return {
                "available": False,
                "reason": f"Clustering requires at least {max(10, n_clusters * 3)} rows for {n_clusters} clusters.",
            }
        if len(sub) > 25000:
            sub = sub.sample(25000, random_state=42)

        prep, num_cols, cat_cols = _build_preprocessor(sub)
        X_proc = prep.fit_transform(sub)
        if X_proc.shape[1] == 0:
            return {"available": False, "reason": "No usable numeric or categorical features for clustering."}

        km = KMeans(n_clusters=n_clusters, random_state=42, n_init="auto")
        labels = km.fit_predict(X_proc)

        sil = None
        if len(set(labels)) > 1 and len(X_proc) > n_clusters:
            sample_n = min(len(X_proc), 5000)
            sil = round(float(silhouette_score(X_proc[:sample_n], labels[:sample_n])), 4)

        counts = pd.Series(labels).value_counts().sort_index()
        distribution = [
            {
                "cluster": f"Cluster {int(k)}",
                "count": int(v),
                "percentage": round((int(v) / len(labels)) * 100, 2),
            }
            for k, v in counts.items()
        ]

        # Profile numeric features per cluster
        profile_df = sub.copy()
        profile_df["_cluster"] = labels
        cluster_profiles = []
        for cid in sorted(counts.index):
            c_rows = profile_df[profile_df["_cluster"] == cid]
            summary = {}
            for nc in num_cols[:6]:
                summary[nc] = round(float(pd.to_numeric(c_rows[nc], errors="coerce").mean()), 3)
            cluster_profiles.append({"cluster": f"Cluster {int(cid)}", "size": int(len(c_rows)), "means": summary})

        quality_note = (
            "Strong cluster separation."
            if sil is not None and sil >= 0.5
            else ("Moderate cluster structure." if sil is not None and sil >= 0.25 else "Weak cluster separation; clusters may overlap significantly.")
        )

        return {
            "available": True,
            "task_type": "clustering",
            "algorithm": "kmeans",
            "features_used": safe_features,
            "rows_evaluated": int(len(sub)),
            "metrics": {
                "n_clusters": int(n_clusters),
                "silhouette_score": sil,
                "inertia": round(float(km.inertia_), 2),
            },
            "cluster_distribution": distribution,
            "cluster_profiles": cluster_profiles,
            "reliability_assessment": quality_note,
        }

    # Supervised tasks
    if not target_column or target_column not in df.columns:
        return {"available": False, "reason": "A valid target column is required for supervised modeling."}

    work = df[safe_features + [target_column]].dropna(subset=[target_column]).copy()
    if len(work) < 25:
        return {
            "available": False,
            "reason": f"At least 25 non-null target records are required for train/test modeling (found {len(work)}).",
        }

    if len(work) > 50000:
        work = work.sample(50000, random_state=42)

    X = work[safe_features]
    y_raw = work[target_column]
    prep, num_cols, cat_cols = _build_preprocessor(X)

    if task_type == "regression":
        y = pd.to_numeric(y_raw, errors="coerce")
        valid = y.notna()
        X, y = X.loc[valid], y.loc[valid]
        if len(X) < 25 or y.nunique() < 3:
            return {"available": False, "reason": "Insufficient numeric target values for regression."}

        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=test_size, random_state=42)

        reg_map = {
            "linear_regression": LinearRegression(),
            "decision_tree": DecisionTreeRegressor(max_depth=8, random_state=42),
            "random_forest": RandomForestRegressor(n_estimators=100, max_depth=12, random_state=42, n_jobs=-1),
            "gradient_boosting": GradientBoostingRegressor(n_estimators=100, random_state=42),
        }
        model = reg_map.get(algorithm)
        if model is None:
            return {"available": False, "reason": f"Algorithm '{algorithm}' does not support regression."}

        pipe = Pipeline([("prep", prep), ("model", model)])
        pipe.fit(X_train, y_train)
        preds = pipe.predict(X_test)

        mae = float(mean_absolute_error(y_test, preds))
        mse = float(mean_squared_error(y_test, preds))
        rmse = float(np.sqrt(mse))
        r2 = float(r2_score(y_test, preds))

        cv_r2 = None
        if len(X) >= 40 and len(X) <= 10000:
            try:
                cv_scores = cross_val_score(pipe, X, y, cv=5, scoring="r2")
                cv_r2 = round(float(np.mean(cv_scores)), 4)
            except Exception:
                pass

        if r2 >= 0.7:
            rel = "Strong predictive fit on held-out test split; verify domain validity before production use."
        elif r2 >= 0.35:
            rel = "Moderate predictive signal; substantial variance remains unexplained."
        else:
            rel = "Low predictive reliability (R² < 0.35). Selected features may lack strong predictive power for this target."

        sample_preds = [
            {"actual": round(float(a), 4), "predicted": round(float(p), 4)}
            for a, p in list(zip(y_test.iloc[:50], preds[:50]))
        ]

        return {
            "available": True,
            "task_type": "regression",
            "algorithm": algorithm,
            "target_column": target_column,
            "features_used": safe_features,
            "train_size": int(len(X_train)),
            "test_size": int(len(X_test)),
            "metrics": {
                "mae": round(mae, 4),
                "mse": round(mse, 4),
                "rmse": round(rmse, 4),
                "r2": round(r2, 4),
                "cv_r2_mean": cv_r2,
            },
            "feature_importance": _extract_feature_importances(pipe, num_cols, cat_cols),
            "predictions_sample": sample_preds,
            "reliability_assessment": rel,
            "leakage_prevention": f"Target '{target_column}' strictly excluded from predictors; scaling/imputation fit on training split only.",
        }

    elif task_type == "classification":
        y_str = y_raw.astype(str)
        vc = y_str.value_counts()
        # Keep classes with >= 3 samples so stratified split succeeds
        valid_classes = vc[vc >= 3].index
        mask = y_str.isin(valid_classes)
        X, y_str = X.loc[mask], y_str.loc[mask]

        n_classes = int(y_str.nunique())
        if n_classes < 2 or n_classes > 25 or len(X) < 25:
            return {
                "available": False,
                "reason": f"Classification requires 2-25 classes with >=3 samples each (found {n_classes} classes, {len(X)} rows).",
            }

        le = LabelEncoder()
        y_enc = le.fit_transform(y_str)
        X_train, X_test, y_train, y_test = train_test_split(
            X, y_enc, test_size=test_size, random_state=42, stratify=y_enc
        )

        clf_map = {
            "logistic_regression": LogisticRegression(max_iter=500, random_state=42),
            "decision_tree": DecisionTreeClassifier(max_depth=8, random_state=42),
            "random_forest": RandomForestClassifier(n_estimators=100, max_depth=12, random_state=42, n_jobs=-1),
            "gradient_boosting": GradientBoostingClassifier(n_estimators=100, random_state=42),
        }
        model = clf_map.get(algorithm)
        if model is None:
            return {"available": False, "reason": f"Algorithm '{algorithm}' does not support classification."}

        pipe = Pipeline([("prep", prep), ("model", model)])
        pipe.fit(X_train, y_train)
        preds = pipe.predict(X_test)

        avg_mode = "binary" if n_classes == 2 else "weighted"
        acc = float(accuracy_score(y_test, preds))
        prec = float(precision_score(y_test, preds, average=avg_mode, zero_division=0))
        rec = float(recall_score(y_test, preds, average=avg_mode, zero_division=0))
        f1 = float(f1_score(y_test, preds, average=avg_mode, zero_division=0))
        cm = confusion_matrix(y_test, preds).tolist()

        roc_auc = None
        if hasattr(pipe, "predict_proba"):
            try:
                proba = pipe.predict_proba(X_test)
                if n_classes == 2:
                    roc_auc = round(float(roc_auc_score(y_test, proba[:, 1])), 4)
                else:
                    roc_auc = round(float(roc_auc_score(y_test, proba, multi_class="ovr", average="weighted")), 4)
            except Exception:
                pass

        cv_acc = None
        if len(X) >= 40 and len(X) <= 10000:
            try:
                cv_scores = cross_val_score(pipe, X, y_enc, cv=5, scoring="accuracy")
                cv_acc = round(float(np.mean(cv_scores)), 4)
            except Exception:
                pass

        majority_baseline = float(vc.iloc[0] / vc.sum())
        if f1 >= 0.75 and acc > majority_baseline + 0.05:
            rel = "Model meaningfully outperforms majority-class baseline on held-out test data."
        elif acc <= majority_baseline + 0.02:
            rel = f"Warning: accuracy ({acc:.2f}) barely exceeds majority-class baseline ({majority_baseline:.2f}); model may not be practically useful."
        else:
            rel = "Moderate classification performance; review confusion matrix and class balance."

        return {
            "available": True,
            "task_type": "classification",
            "algorithm": algorithm,
            "target_column": target_column,
            "classes": [str(c) for c in le.classes_],
            "features_used": safe_features,
            "train_size": int(len(X_train)),
            "test_size": int(len(X_test)),
            "metrics": {
                "accuracy": round(acc, 4),
                "precision": round(prec, 4),
                "recall": round(rec, 4),
                "f1_score": round(f1, 4),
                "roc_auc": roc_auc,
                "cv_accuracy_mean": cv_acc,
                "majority_baseline": round(majority_baseline, 4),
            },
            "confusion_matrix": cm,
            "feature_importance": _extract_feature_importances(pipe, num_cols, cat_cols),
            "reliability_assessment": rel,
            "leakage_prevention": f"Target '{target_column}' strictly excluded from predictors; preprocessing fit on training split only.",
        }

    return {"available": False, "reason": f"Unsupported task_type '{task_type}'."}
