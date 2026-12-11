from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.analytics.filtering import apply_filters
from app.analytics.profiling import profile_dataset
from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.storage import delete_file_safely, save_upload_bytes
from app.database.session import get_db
from app.models import AnalysisSession, Dataset, User
from app.schemas import DatasetOut, DatasetUpdate, FilterGroup, SqlImportRequest
from app.services.dataset_service import get_owned_dataset, invalidate_dataset_caches, load_dataset_df
from app.services.ingestion import (
    SUPPORTED_EXTENSIONS,
    IngestionError,
    load_from_sql_connection,
    parse_file_to_dataframe,
)
from app.services.sample_data import SAMPLE_CATALOG, build_sample_dataframe

router = APIRouter(prefix="/datasets", tags=["Datasets"])


@router.get("", response_model=List[DatasetOut])
def list_datasets(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = (
        db.query(Dataset)
        .filter(Dataset.user_id == current_user.id)
        .order_by(Dataset.created_at.desc())
        .all()
    )
    return [DatasetOut.model_validate(r) for r in rows]


@router.post("/upload", response_model=List[DatasetOut], status_code=status.HTTP_201_CREATED)
async def upload_datasets(
    files: List[UploadFile] = File(...),
    name: Optional[str] = Form(default=None),
    description: Optional[str] = Form(default=None),
    selected_sheet: Optional[str] = Form(default=None),
    delimiter: Optional[str] = Form(default=None),
    header_row: Optional[int] = Form(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    settings = get_settings()
    if not files:
        raise HTTPException(status_code=400, detail="No files provided.")

    created: List[DatasetOut] = []
    for idx, up in enumerate(files):
        filename = up.filename or f"upload_{idx}.csv"
        ext = Path(filename).suffix.lower()
        if ext not in SUPPORTED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file format '{ext}' for '{filename}'. Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
            )

        raw_bytes = await up.read()
        if len(raw_bytes) == 0:
            raise HTTPException(status_code=400, detail=f"File '{filename}' is empty (0 bytes).")
        if len(raw_bytes) > settings.max_upload_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"File '{filename}' exceeds the {settings.MAX_UPLOAD_SIZE_MB} MB upload size limit.",
            )

        saved_path = save_upload_bytes(current_user.id, filename, raw_bytes, subdir="uploads")
        try:
            df, meta = parse_file_to_dataframe(
                saved_path,
                ext,
                selected_sheet=selected_sheet,
                delimiter=delimiter,
                header_row=header_row,
            )
            prof = profile_dataset(df)
        except IngestionError as exc:
            delete_file_safely(str(saved_path))
            raise HTTPException(status_code=400, detail=exc.message)
        except Exception as exc:
            delete_file_safely(str(saved_path))
            raise HTTPException(status_code=400, detail=f"Failed to process '{filename}': {exc}")

        ds_name = (name.strip() if name and len(files) == 1 else Path(filename).stem) or filename
        ds = Dataset(
            user_id=current_user.id,
            name=ds_name,
            description=description,
            original_filename=filename,
            file_format=ext.lstrip("."),
            file_size_bytes=len(raw_bytes),
            raw_file_path=str(saved_path),
            selected_sheet=meta.get("selected_sheet"),
            available_sheets=meta.get("available_sheets"),
            encoding=meta.get("encoding"),
            delimiter=meta.get("delimiter"),
            header_row=meta.get("header_row", 0),
            row_count=prof["row_count"],
            column_count=prof["column_count"],
            memory_usage_bytes=prof["memory_usage_bytes"],
            profile_cache=prof,
            status="ready",
        )
        db.add(ds)
        db.flush()

        # Record initial analysis session
        sess = AnalysisSession(
            user_id=current_user.id,
            dataset_id=ds.id,
            title=f"Initial Ingestion & Profile — {ds.name}",
            status="completed",
            summary={"rows": prof["row_count"], "columns": prof["column_count"], "missing_pct": prof["missing_pct"]},
        )
        db.add(sess)
        db.commit()
        db.refresh(ds)
        created.append(DatasetOut.model_validate(ds))

    return created


@router.post("/import-sql", response_model=DatasetOut, status_code=status.HTTP_201_CREATED)
def import_from_sql(
    payload: SqlImportRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        df = load_from_sql_connection(payload.connection_url, payload.query_or_table)
    except IngestionError as exc:
        raise HTTPException(status_code=400, detail=exc.message)

    csv_bytes = df.to_csv(index=False).encode("utf-8")
    saved_path = save_upload_bytes(current_user.id, f"{payload.name}.csv", csv_bytes, subdir="uploads")
    prof = profile_dataset(df)

    ds = Dataset(
        user_id=current_user.id,
        name=payload.name,
        description=payload.description or "Imported via SQL database connection",
        original_filename=f"{payload.name}.csv",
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
    db.add(ds)
    db.commit()
    db.refresh(ds)
    return DatasetOut.model_validate(ds)


@router.get("/samples/catalog")
def get_sample_catalog():
    return {"samples": SAMPLE_CATALOG}


@router.post("/samples/{sample_key}", response_model=DatasetOut, status_code=status.HTTP_201_CREATED)
def load_sample_dataset(
    sample_key: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    meta = next((s for s in SAMPLE_CATALOG if s["key"] == sample_key), None)
    if not meta:
        raise HTTPException(status_code=404, detail="Sample dataset not found.")

    df = build_sample_dataframe(sample_key)
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    saved_path = save_upload_bytes(current_user.id, meta["filename"], csv_bytes, subdir="uploads")
    prof = profile_dataset(df)

    ds = Dataset(
        user_id=current_user.id,
        name=meta["name"],
        description=f"[DEMONSTRATION DATA] {meta['description']}",
        original_filename=meta["filename"],
        file_format="csv",
        file_size_bytes=len(csv_bytes),
        raw_file_path=str(saved_path),
        encoding="utf-8",
        delimiter=",",
        header_row=0,
        row_count=prof["row_count"],
        column_count=prof["column_count"],
        memory_usage_bytes=prof["memory_usage_bytes"],
        is_sample=True,
        profile_cache=prof,
        status="ready",
    )
    db.add(ds)
    db.flush()
    db.add(
        AnalysisSession(
            user_id=current_user.id,
            dataset_id=ds.id,
            title=f"Sample Loaded — {ds.name}",
            status="completed",
            summary={"rows": prof["row_count"], "columns": prof["column_count"]},
        )
    )
    db.commit()
    db.refresh(ds)
    return DatasetOut.model_validate(ds)


@router.get("/{dataset_id}", response_model=DatasetOut)
def get_dataset(
    dataset_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    return DatasetOut.model_validate(ds)


@router.patch("/{dataset_id}", response_model=DatasetOut)
def update_dataset_config(
    dataset_id: str,
    payload: DatasetUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    reparse_needed = False

    if payload.name is not None:
        ds.name = payload.name
    if payload.description is not None:
        ds.description = payload.description
    if payload.selected_sheet is not None and payload.selected_sheet != ds.selected_sheet:
        ds.selected_sheet = payload.selected_sheet
        reparse_needed = True
    if payload.delimiter is not None and payload.delimiter != ds.delimiter:
        ds.delimiter = payload.delimiter
        reparse_needed = True
    if payload.header_row is not None and payload.header_row != ds.header_row:
        ds.header_row = payload.header_row
        reparse_needed = True

    if reparse_needed:
        try:
            df, meta = parse_file_to_dataframe(
                Path(ds.raw_file_path),
                ds.file_format,
                selected_sheet=ds.selected_sheet,
                delimiter=ds.delimiter,
                encoding=ds.encoding,
                header_row=ds.header_row,
            )
            prof = profile_dataset(df)
            ds.row_count = prof["row_count"]
            ds.column_count = prof["column_count"]
            ds.memory_usage_bytes = prof["memory_usage_bytes"]
            ds.profile_cache = prof
            ds.quality_cache = None
            ds.eda_cache = None
            ds.is_cleaned_active = False
        except IngestionError as exc:
            raise HTTPException(status_code=400, detail=exc.message)

    db.commit()
    db.refresh(ds)
    return DatasetOut.model_validate(ds)


@router.get("/{dataset_id}/profile")
def get_dataset_profile(
    dataset_id: str,
    refresh: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    if ds.profile_cache and not refresh and not ds.active_filters:
        return ds.profile_cache

    df, filter_notes = load_dataset_df(ds)
    prof = profile_dataset(df)
    prof["applied_filters"] = filter_notes
    if not ds.active_filters:
        ds.profile_cache = prof
        db.commit()
    return prof


@router.post("/{dataset_id}/preview")
def preview_dataset_rows(
    dataset_id: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=5, le=500),
    search: Optional[str] = Query(default=None),
    sort_by: Optional[str] = Query(default=None),
    sort_dir: str = Query(default="asc"),
    filters: Optional[FilterGroup] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    df, filter_notes = load_dataset_df(ds, filter_group=filters)

    # Apply query-level search/sort on top of active filters
    if search and search.strip():
        q = search.strip().lower()
        mask = df.astype(str).apply(lambda c: c.str.lower().str.contains(q, regex=False, na=False)).any(axis=1)
        df = df.loc[mask]

    if sort_by and sort_by in df.columns:
        df = df.sort_values(by=sort_by, ascending=(sort_dir != "desc"), na_position="last")

    total_filtered = int(len(df))
    start = (page - 1) * page_size
    end = start + page_size
    page_df = df.iloc[start:end].copy()

    # Convert timestamps and NaN safely for JSON
    for col in page_df.columns:
        if pd.api.types.is_datetime64_any_dtype(page_df[col]):
            page_df[col] = page_df[col].dt.strftime("%Y-%m-%d %H:%M:%S")

    records = page_df.replace({np.nan: None}).to_dict(orient="records")
    return {
        "columns": [str(c) for c in df.columns],
        "rows": records,
        "page": page,
        "page_size": page_size,
        "total_rows": total_filtered,
        "total_pages": max(1, (total_filtered + page_size - 1) // page_size),
        "applied_filters": filter_notes,
        "is_cleaned_active": ds.is_cleaned_active,
    }


@router.put("/{dataset_id}/filters")
def set_active_filters(
    dataset_id: str,
    filters: Optional[FilterGroup] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    if filters is None or (not filters.conditions and not filters.search):
        ds.active_filters = None
    else:
        ds.active_filters = filters.model_dump()
    invalidate_dataset_caches(ds)
    db.commit()
    df, notes = load_dataset_df(ds)
    return {
        "active_filters": ds.active_filters,
        "applied_descriptions": notes,
        "filtered_row_count": int(len(df)),
    }


@router.delete("/{dataset_id}", status_code=status.HTTP_200_OK)
def delete_dataset(
    dataset_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    delete_file_safely(ds.raw_file_path)
    delete_file_safely(ds.cleaned_file_path)
    for rep in ds.reports:
        delete_file_safely(rep.file_path)
    db.delete(ds)
    db.commit()
    return {"deleted": True, "dataset_id": dataset_id}
