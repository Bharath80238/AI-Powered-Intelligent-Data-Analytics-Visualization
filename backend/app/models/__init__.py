import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import relationship

from app.database.session import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=_uuid)
    email = Column(String(255), unique=True, index=True, nullable=False)
    full_name = Column(String(255), nullable=False, default="Analyst")
    hashed_password = Column(String(255), nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    preferences = Column(
        JSON,
        nullable=False,
        default=lambda: {"theme": "dark", "ai_enabled": True, "default_page_size": 50},
    )
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    datasets = relationship("Dataset", back_populates="owner", cascade="all, delete-orphan")
    sessions = relationship("AnalysisSession", back_populates="owner", cascade="all, delete-orphan")
    reports = relationship("ReportRecord", back_populates="owner", cascade="all, delete-orphan")


class Dataset(Base):
    __tablename__ = "datasets"

    id = Column(String(36), primary_key=True, default=_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    original_filename = Column(String(512), nullable=False)
    file_format = Column(String(32), nullable=False)
    file_size_bytes = Column(Integer, nullable=False, default=0)

    raw_file_path = Column(String(1024), nullable=False)
    cleaned_file_path = Column(String(1024), nullable=True)
    is_cleaned_active = Column(Boolean, default=False, nullable=False)

    selected_sheet = Column(String(255), nullable=True)
    available_sheets = Column(JSON, nullable=True)
    encoding = Column(String(64), nullable=True)
    delimiter = Column(String(16), nullable=True)
    header_row = Column(Integer, default=0, nullable=False)

    row_count = Column(Integer, default=0, nullable=False)
    column_count = Column(Integer, default=0, nullable=False)
    memory_usage_bytes = Column(Integer, default=0, nullable=False)
    is_sample = Column(Boolean, default=False, nullable=False)

    active_filters = Column(JSON, nullable=True)
    profile_cache = Column(JSON, nullable=True)
    quality_cache = Column(JSON, nullable=True)
    eda_cache = Column(JSON, nullable=True)

    status = Column(String(32), default="ready", nullable=False)
    error_message = Column(Text, nullable=True)

    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    owner = relationship("User", back_populates="datasets")
    cleaning_operations = relationship(
        "CleaningOperation", back_populates="dataset", cascade="all, delete-orphan"
    )
    insights = relationship(
        "DatasetInsight", back_populates="dataset", cascade="all, delete-orphan"
    )
    chat_messages = relationship(
        "ChatMessage", back_populates="dataset", cascade="all, delete-orphan"
    )
    reports = relationship(
        "ReportRecord", back_populates="dataset", cascade="all, delete-orphan"
    )
    sessions = relationship(
        "AnalysisSession", back_populates="dataset", cascade="all, delete-orphan"
    )


class AnalysisSession(Base):
    __tablename__ = "analysis_sessions"

    id = Column(String(36), primary_key=True, default=_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), index=True, nullable=False)
    title = Column(String(255), nullable=False)
    status = Column(String(32), default="completed", nullable=False)
    config = Column(JSON, nullable=True)
    summary = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    owner = relationship("User", back_populates="sessions")
    dataset = relationship("Dataset", back_populates="sessions")


class CleaningOperation(Base):
    __tablename__ = "cleaning_operations"

    id = Column(String(36), primary_key=True, default=_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), index=True, nullable=False)
    step_order = Column(Integer, nullable=False, default=1)
    operation_type = Column(String(64), nullable=False)
    parameters = Column(JSON, nullable=False, default=dict)
    rows_before = Column(Integer, nullable=False, default=0)
    rows_after = Column(Integer, nullable=False, default=0)
    cols_before = Column(Integer, nullable=False, default=0)
    cols_after = Column(Integer, nullable=False, default=0)
    summary = Column(Text, nullable=False)
    is_reverted = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    dataset = relationship("Dataset", back_populates="cleaning_operations")


class DatasetInsight(Base):
    __tablename__ = "dataset_insights"

    id = Column(String(36), primary_key=True, default=_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), index=True, nullable=False)
    category = Column(String(64), nullable=False)
    title = Column(String(255), nullable=False)
    finding = Column(Text, nullable=False)
    supporting_metric = Column(String(255), nullable=True)
    column_name = Column(String(255), nullable=True)
    evidence = Column(JSON, nullable=True)
    explanation = Column(Text, nullable=False)
    implication = Column(Text, nullable=True)
    confidence = Column(String(32), default="verified", nullable=False)
    limitation = Column(Text, nullable=True)
    source = Column(String(32), default="deterministic", nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    dataset = relationship("Dataset", back_populates="insights")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(String(36), primary_key=True, default=_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), index=True, nullable=False)
    conversation_id = Column(String(64), index=True, nullable=False)
    role = Column(String(16), nullable=False)
    content = Column(Text, nullable=False)
    operation_spec = Column(JSON, nullable=True)
    computed_result = Column(JSON, nullable=True)
    chart_spec = Column(JSON, nullable=True)
    applied_filters = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    dataset = relationship("Dataset", back_populates="chat_messages")


class ReportRecord(Base):
    __tablename__ = "reports"

    id = Column(String(36), primary_key=True, default=_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    dataset_id = Column(String(36), ForeignKey("datasets.id", ondelete="CASCADE"), index=True, nullable=False)
    title = Column(String(255), nullable=False)
    report_format = Column(String(16), nullable=False)
    file_path = Column(String(1024), nullable=False)
    file_size_bytes = Column(Integer, nullable=False, default=0)
    sections_included = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow, nullable=False)

    owner = relationship("User", back_populates="reports")
    dataset = relationship("Dataset", back_populates="reports")
