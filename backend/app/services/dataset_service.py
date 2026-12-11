from pathlib import Path
from typing import Optional, Tuple

import pandas as pd
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.analytics.filtering import apply_filters
from app.models import Dataset
from app.schemas import FilterGroup
from app.services.ingestion import parse_file_to_dataframe


def get_owned_dataset(db: Session, dataset_id: str, user_id: str) -> Dataset:
    ds = db.query(Dataset).filter(Dataset.id == dataset_id, Dataset.user_id == user_id).first()
    if not ds:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Dataset not found or you do not have permission to access it.",
        )
    return ds


def load_dataset_df(
    ds: Dataset,
    use_raw: bool = False,
    filter_group: Optional[FilterGroup | dict] = None,
) -> Tuple[pd.DataFrame, list[str]]:
    """
    Load the active dataset DataFrame (cleaned Parquet if active, otherwise raw file),
    then apply optional filters without mutating stored data.
    """
    if not use_raw and ds.is_cleaned_active and ds.cleaned_file_path:
        cleaned_p = Path(ds.cleaned_file_path)
        if cleaned_p.exists():
            df = pd.read_parquet(cleaned_p)
            return apply_filters(df, filter_group or ds.active_filters)

    raw_p = Path(ds.raw_file_path)
    df, _ = parse_file_to_dataframe(
        raw_p,
        ds.file_format,
        selected_sheet=ds.selected_sheet,
        delimiter=ds.delimiter,
        encoding=ds.encoding,
        header_row=ds.header_row,
    )
    return apply_filters(df, filter_group or ds.active_filters)


def invalidate_dataset_caches(ds: Dataset) -> None:
    ds.profile_cache = None
    ds.quality_cache = None
    ds.eda_cache = None
