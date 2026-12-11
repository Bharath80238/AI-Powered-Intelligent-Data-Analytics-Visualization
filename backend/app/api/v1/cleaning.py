from pathlib import Path
from typing import Any, Dict

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.analytics.cleaning import apply_cleaning_operation, replay_cleaning_pipeline
from app.analytics.data_quality import assess_data_quality
from app.analytics.profiling import profile_dataset
from app.api.deps import get_current_user
from app.core.storage import get_user_storage_dir
from app.database.session import get_db
from app.models import CleaningOperation, User
from app.schemas import CleaningActionRequest
from app.services.dataset_service import get_owned_dataset, invalidate_dataset_caches, load_dataset_df

router = APIRouter(prefix="/datasets/{dataset_id}/quality", tags=["Data Quality & Cleaning"])


@router.get("")
def get_data_quality(
    dataset_id: str,
    refresh: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    if ds.quality_cache and not refresh and not ds.active_filters:
        quality = ds.quality_cache
    else:
        df, _ = load_dataset_df(ds)
        quality = assess_data_quality(df)
        if not ds.active_filters:
            ds.quality_cache = quality
            db.commit()

    ops = (
        db.query(CleaningOperation)
        .filter(CleaningOperation.dataset_id == ds.id, CleaningOperation.user_id == current_user.id)
        .order_by(CleaningOperation.step_order.asc())
        .all()
    )
    history = [
        {
            "id": op.id,
            "step_order": op.step_order,
            "operation_type": op.operation_type,
            "parameters": op.parameters,
            "rows_before": op.rows_before,
            "rows_after": op.rows_after,
            "cols_before": op.cols_before,
            "cols_after": op.cols_after,
            "summary": op.summary,
            "is_reverted": op.is_reverted,
            "created_at": op.created_at.isoformat(),
        }
        for op in ops
    ]
    return {
        "dataset_id": ds.id,
        "is_cleaned_active": ds.is_cleaned_active,
        "quality": quality,
        "cleaning_history": history,
    }


@router.post("/clean")
def clean_dataset(
    dataset_id: str,
    payload: CleaningActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    current_df, _ = load_dataset_df(ds)
    rows_before, cols_before = current_df.shape

    try:
        cleaned_df, summary = apply_cleaning_operation(
            current_df, payload.operation_type, payload.parameters
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    rows_after, cols_after = cleaned_df.shape
    new_quality = assess_data_quality(cleaned_df)

    if payload.preview_only:
        preview_rows = cleaned_df.head(20).replace({np.nan: None}).to_dict(orient="records")
        return {
            "preview": True,
            "summary": summary,
            "rows_before": rows_before,
            "rows_after": rows_after,
            "cols_before": cols_before,
            "cols_after": cols_after,
            "projected_quality_score": new_quality["quality_score"],
            "preview_columns": [str(c) for c in cleaned_df.columns],
            "preview_rows": preview_rows,
        }

    # Save cleaned dataset separately, keeping raw dataset immutable
    cleaned_dir = get_user_storage_dir(current_user.id, subdir="cleaned")
    cleaned_path = cleaned_dir / f"{ds.id}_cleaned.parquet"
    cleaned_df.to_parquet(cleaned_path, index=False)

    last_step = (
        db.query(CleaningOperation)
        .filter(CleaningOperation.dataset_id == ds.id)
        .order_by(CleaningOperation.step_order.desc())
        .first()
    )
    next_step = (last_step.step_order + 1) if last_step else 1

    op = CleaningOperation(
        user_id=current_user.id,
        dataset_id=ds.id,
        step_order=next_step,
        operation_type=payload.operation_type,
        parameters=payload.parameters,
        rows_before=rows_before,
        rows_after=rows_after,
        cols_before=cols_before,
        cols_after=cols_after,
        summary=summary,
        is_reverted=False,
    )
    db.add(op)

    prof = profile_dataset(cleaned_df)
    ds.cleaned_file_path = str(cleaned_path)
    ds.is_cleaned_active = True
    ds.row_count = prof["row_count"]
    ds.column_count = prof["column_count"]
    ds.memory_usage_bytes = prof["memory_usage_bytes"]
    ds.profile_cache = prof
    ds.quality_cache = new_quality
    ds.eda_cache = None
    db.commit()

    return {
        "preview": False,
        "operation_id": op.id,
        "summary": summary,
        "rows_before": rows_before,
        "rows_after": rows_after,
        "quality": new_quality,
    }


@router.post("/undo/{operation_id}")
def undo_cleaning_operation(
    dataset_id: str,
    operation_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    op = (
        db.query(CleaningOperation)
        .filter(
            CleaningOperation.id == operation_id,
            CleaningOperation.dataset_id == ds.id,
            CleaningOperation.user_id == current_user.id,
        )
        .first()
    )
    if not op:
        raise HTTPException(status_code=404, detail="Cleaning operation not found.")

    op.is_reverted = not op.is_reverted
    db.flush()

    all_ops = (
        db.query(CleaningOperation)
        .filter(CleaningOperation.dataset_id == ds.id)
        .order_by(CleaningOperation.step_order.asc())
        .all()
    )
    raw_df, _ = load_dataset_df(ds, use_raw=True)
    active_ops = [
        {"operation_type": o.operation_type, "parameters": o.parameters, "is_reverted": o.is_reverted}
        for o in all_ops
        if not o.is_reverted
    ]

    if not active_ops:
        ds.is_cleaned_active = False
        rebuilt_df = raw_df
    else:
        rebuilt_df = replay_cleaning_pipeline(raw_df, active_ops)
        cleaned_dir = get_user_storage_dir(current_user.id, subdir="cleaned")
        cleaned_path = cleaned_dir / f"{ds.id}_cleaned.parquet"
        rebuilt_df.to_parquet(cleaned_path, index=False)
        ds.cleaned_file_path = str(cleaned_path)
        ds.is_cleaned_active = True

    prof = profile_dataset(rebuilt_df)
    qual = assess_data_quality(rebuilt_df)
    ds.row_count = prof["row_count"]
    ds.column_count = prof["column_count"]
    ds.profile_cache = prof
    ds.quality_cache = qual
    ds.eda_cache = None
    db.commit()

    return {"reverted": op.is_reverted, "is_cleaned_active": ds.is_cleaned_active, "quality": qual}


@router.get("/compare-raw-cleaned")
def compare_raw_and_cleaned(
    dataset_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    raw_df, _ = load_dataset_df(ds, use_raw=True)
    active_df, _ = load_dataset_df(ds, use_raw=False)

    raw_q = assess_data_quality(raw_df)
    active_q = assess_data_quality(active_df)

    return {
        "is_cleaned_active": ds.is_cleaned_active,
        "raw": {
            "rows": int(len(raw_df)),
            "columns": int(len(raw_df.columns)),
            "quality_score": raw_q["quality_score"],
            "missing_cells": int(raw_df.isna().sum().sum()),
            "duplicates": int(raw_df.duplicated().sum()),
            "preview_rows": raw_df.head(10).replace({np.nan: None}).to_dict(orient="records"),
        },
        "cleaned": {
            "rows": int(len(active_df)),
            "columns": int(len(active_df.columns)),
            "quality_score": active_q["quality_score"],
            "missing_cells": int(active_df.isna().sum().sum()),
            "duplicates": int(active_df.duplicated().sum()),
            "preview_rows": active_df.head(10).replace({np.nan: None}).to_dict(orient="records"),
        },
    }
