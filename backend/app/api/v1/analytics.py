from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.analytics.anomaly_detection import detect_anomalies
from app.analytics.comparison import compare_and_preview_merge, run_comparative_analysis
from app.analytics.correlation import compute_correlations
from app.analytics.eda import run_automated_eda
from app.analytics.forecasting import run_time_series_analysis
from app.analytics.machine_learning import run_predictive_model
from app.analytics.profiling import profile_dataset
from app.api.deps import get_current_user
from app.core.storage import save_upload_bytes
from app.database.session import get_db
from app.models import AnalysisSession, Dataset, User
from app.schemas import (
    ComparisonRequest,
    ForecastRequest,
    MergePreviewRequest,
    OutlierRequest,
    PredictiveRequest,
)
from app.services.dataset_service import get_owned_dataset, load_dataset_df

router = APIRouter(tags=["Analytics & Advanced Intelligence"])


@router.get("/datasets/{dataset_id}/eda")
def get_eda(
    dataset_id: str,
    refresh: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    if ds.eda_cache and not refresh and not ds.active_filters:
        return ds.eda_cache

    df, filter_notes = load_dataset_df(ds)
    eda = run_automated_eda(df)
    eda["applied_filters"] = filter_notes
    if not ds.active_filters:
        ds.eda_cache = eda
        db.commit()
    return eda


@router.get("/datasets/{dataset_id}/correlations")
def get_correlations(
    dataset_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    df, filter_notes = load_dataset_df(ds)
    res = compute_correlations(df)
    res["applied_filters"] = filter_notes
    return res


@router.post("/datasets/{dataset_id}/anomalies")
def run_anomalies(
    dataset_id: str,
    payload: OutlierRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    df, filter_notes = load_dataset_df(ds, filter_group=payload.filters)
    try:
        res = detect_anomalies(
            df,
            columns=payload.columns,
            method=payload.method,
            threshold=payload.threshold,
            contamination=payload.contamination,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    res["applied_filters"] = filter_notes
    return res


@router.post("/datasets/{dataset_id}/forecast")
def run_forecast(
    dataset_id: str,
    payload: ForecastRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    df, filter_notes = load_dataset_df(ds, filter_group=payload.filters)
    res = run_time_series_analysis(
        df,
        date_column=payload.date_column,
        target_column=payload.target_column,
        periods=payload.periods,
        freq=payload.freq or "auto",
    )
    res["applied_filters"] = filter_notes
    return res


@router.post("/datasets/{dataset_id}/predictive")
def run_predictive(
    dataset_id: str,
    payload: PredictiveRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    df, filter_notes = load_dataset_df(ds, filter_group=payload.filters)
    res = run_predictive_model(
        df,
        task_type=payload.task_type,
        algorithm=payload.algorithm,
        feature_columns=payload.feature_columns,
        target_column=payload.target_column,
        test_size=payload.test_size,
        n_clusters=payload.n_clusters,
    )
    res["applied_filters"] = filter_notes
    if res.get("available"):
        db.add(
            AnalysisSession(
                user_id=current_user.id,
                dataset_id=ds.id,
                title=f"Predictive ({payload.algorithm}) — {ds.name}",
                status="completed",
                config=payload.model_dump(),
                summary=res.get("metrics"),
            )
        )
        db.commit()
    return res


@router.post("/datasets/{dataset_id}/compare")
def run_comparison(
    dataset_id: str,
    payload: ComparisonRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    df, filter_notes = load_dataset_df(ds, filter_group=payload.filters)
    res = run_comparative_analysis(
        df,
        group_column=payload.group_column,
        metric_columns=payload.metric_columns,
        groups=payload.groups,
        agg_func=payload.agg_func,
    )
    res["applied_filters"] = filter_notes
    return res


@router.post("/datasets/multi/merge")
def merge_datasets(
    payload: MergePreviewRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    left_ds = get_owned_dataset(db, payload.left_dataset_id, current_user.id)
    right_ds = get_owned_dataset(db, payload.right_dataset_id, current_user.id)

    left_df, _ = load_dataset_df(left_ds)
    right_df, _ = load_dataset_df(right_ds)

    res = compare_and_preview_merge(
        left_df,
        right_df,
        left_ds.name,
        right_ds.name,
        operation=payload.operation,
        left_on=payload.left_on,
        right_on=payload.right_on,
    )
    result_df = res.pop("result_df", None)
    if not res.get("valid") or not payload.execute:
        res["executed"] = False
        return res

    # Save merged dataset as a brand-new dataset without altering originals
    merged_name = (payload.new_dataset_name or f"{left_ds.name} + {right_ds.name} ({payload.operation})").strip()
    csv_bytes = result_df.to_csv(index=False).encode("utf-8")
    saved_path = save_upload_bytes(current_user.id, f"{merged_name}.csv", csv_bytes, subdir="uploads")
    prof = profile_dataset(result_df)

    new_ds = Dataset(
        user_id=current_user.id,
        name=merged_name,
        description=f"Merged from '{left_ds.name}' and '{right_ds.name}' via {payload.operation}.",
        original_filename=f"{merged_name}.csv",
        file_format="csv",
        file_size_bytes=len(csv_bytes),
        raw_file_path=str(saved_path),
        encoding="utf-8",
        delimiter=",",
        header_row=0,
        row_count=prof["row_count"],
        column_count=prof["column_count"],
        memory_usage_bytes=prof["memory_usage_bytes"],
        profile_cache=prof,
        status="ready",
    )
    db.add(new_ds)
    db.commit()
    db.refresh(new_ds)

    res["executed"] = True
    res["new_dataset_id"] = new_ds.id
    res["new_dataset_name"] = new_ds.name
    return res
