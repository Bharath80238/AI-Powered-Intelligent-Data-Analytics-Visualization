from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, EmailStr, Field


# --- Auth & User Schemas ---
class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    full_name: str = Field(min_length=1, max_length=120)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserPreferencesUpdate(BaseModel):
    theme: Optional[Literal["dark", "light"]] = None
    ai_enabled: Optional[bool] = None
    default_page_size: Optional[int] = Field(default=None, ge=10, le=500)


class UserOut(BaseModel):
    id: str
    email: str
    full_name: str
    preferences: Dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Filter Schemas ---
class FilterCondition(BaseModel):
    column: str
    operator: Literal[
        "eq",
        "neq",
        "gt",
        "gte",
        "lt",
        "lte",
        "contains",
        "not_contains",
        "between",
        "in",
        "is_null",
        "not_null",
    ]
    value: Optional[Any] = None
    value_end: Optional[Any] = None


class FilterGroup(BaseModel):
    logic: Literal["AND", "OR"] = "AND"
    conditions: List[FilterCondition] = Field(default_factory=list)
    search: Optional[str] = None
    sort_by: Optional[str] = None
    sort_dir: Literal["asc", "desc"] = "asc"


# --- Dataset Schemas ---
class DatasetOut(BaseModel):
    id: str
    name: str
    description: Optional[str]
    original_filename: str
    file_format: str
    file_size_bytes: int
    is_cleaned_active: bool
    selected_sheet: Optional[str]
    available_sheets: Optional[List[str]]
    encoding: Optional[str]
    delimiter: Optional[str]
    header_row: int
    row_count: int
    column_count: int
    memory_usage_bytes: int
    is_sample: bool
    active_filters: Optional[Dict[str, Any]]
    status: str
    error_message: Optional[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class DatasetUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=255)
    description: Optional[str] = None
    selected_sheet: Optional[str] = None
    delimiter: Optional[str] = None
    header_row: Optional[int] = Field(default=None, ge=0, le=50)


class SqlImportRequest(BaseModel):
    connection_url: str
    query_or_table: str
    name: str = Field(min_length=1, max_length=255)
    description: Optional[str] = None


# --- Cleaning Schemas ---
class CleaningActionRequest(BaseModel):
    operation_type: Literal[
        "remove_duplicates",
        "fill_missing",
        "remove_missing_rows",
        "standardize_text",
        "convert_dtype",
        "normalize_numeric",
        "handle_outliers",
        "rename_column",
        "drop_columns",
    ]
    parameters: Dict[str, Any] = Field(default_factory=dict)
    preview_only: bool = False


# --- Analytics Schemas ---
class OutlierRequest(BaseModel):
    columns: Optional[List[str]] = None
    method: Literal["iqr", "zscore", "isolation_forest", "lof"] = "iqr"
    threshold: Optional[float] = None
    contamination: float = Field(default=0.05, ge=0.005, le=0.4)
    filters: Optional[FilterGroup] = None


class ForecastRequest(BaseModel):
    date_column: str
    target_column: str
    periods: int = Field(default=6, ge=1, le=60)
    freq: Optional[Literal["auto", "D", "W", "M", "Q", "Y"]] = "auto"
    filters: Optional[FilterGroup] = None


class PredictiveRequest(BaseModel):
    task_type: Literal["regression", "classification", "clustering"]
    algorithm: Literal[
        "linear_regression",
        "logistic_regression",
        "decision_tree",
        "random_forest",
        "gradient_boosting",
        "kmeans",
    ]
    target_column: Optional[str] = None
    feature_columns: List[str]
    test_size: float = Field(default=0.2, ge=0.1, le=0.5)
    n_clusters: int = Field(default=3, ge=2, le=15)
    filters: Optional[FilterGroup] = None


class ComparisonRequest(BaseModel):
    group_column: str
    metric_columns: List[str]
    groups: Optional[List[str]] = None
    agg_func: Literal["mean", "sum", "median", "count", "min", "max"] = "mean"
    filters: Optional[FilterGroup] = None


class ChartRequest(BaseModel):
    chart_type: str
    x_column: Optional[str] = None
    y_column: Optional[str] = None
    color_column: Optional[str] = None
    size_column: Optional[str] = None
    aggregation: Literal["none", "sum", "mean", "median", "count", "min", "max"] = "none"
    title: Optional[str] = None
    x_label: Optional[str] = None
    y_label: Optional[str] = None
    top_n: int = Field(default=25, ge=3, le=200)
    filters: Optional[FilterGroup] = None


# --- AI Chat Schemas ---
class ChatQueryRequest(BaseModel):
    question: str = Field(min_length=1, max_length=4000)
    conversation_id: Optional[str] = None
    filters: Optional[FilterGroup] = None


# --- Multi-Dataset Schemas ---
class MergePreviewRequest(BaseModel):
    left_dataset_id: str
    right_dataset_id: str
    operation: Literal["inner", "left", "right", "outer", "concat"]
    left_on: Optional[str] = None
    right_on: Optional[str] = None
    execute: bool = False
    new_dataset_name: Optional[str] = None


# --- Report Schemas ---
class ReportGenerateRequest(BaseModel):
    title: Optional[str] = None
    report_format: Literal["pdf", "xlsx", "html", "csv"] = "pdf"
    sections: List[str] = Field(
        default_factory=lambda: [
            "overview",
            "quality",
            "cleaning",
            "descriptive_stats",
            "eda",
            "charts",
            "correlations",
            "trends",
            "anomalies",
            "predictive",
            "insights",
            "recommendations",
            "limitations",
        ]
    )
    filters: Optional[FilterGroup] = None
