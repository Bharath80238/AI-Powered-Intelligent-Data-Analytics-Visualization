from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import AnalysisSession, Dataset, DatasetInsight, ReportRecord, User
from app.services.job_manager import job_manager

router = APIRouter(tags=["Dashboard & History"])


@router.get("/dashboard/overview")
def get_dashboard_overview(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    datasets = (
        db.query(Dataset)
        .filter(Dataset.user_id == current_user.id)
        .order_by(Dataset.created_at.desc())
        .all()
    )
    reports_count = db.query(ReportRecord).filter(ReportRecord.user_id == current_user.id).count()
    sessions = (
        db.query(AnalysisSession)
        .filter(AnalysisSession.user_id == current_user.id)
        .order_by(AnalysisSession.created_at.desc())
        .limit(8)
        .all()
    )
    insights = (
        db.query(DatasetInsight)
        .filter(DatasetInsight.user_id == current_user.id)
        .order_by(DatasetInsight.created_at.desc())
        .limit(6)
        .all()
    )

    return {
        "total_datasets": len(datasets),
        "total_reports": reports_count,
        "total_sessions": db.query(AnalysisSession).filter(AnalysisSession.user_id == current_user.id).count(),
        "recent_datasets": [
            {
                "id": d.id,
                "name": d.name,
                "file_format": d.file_format,
                "row_count": d.row_count,
                "column_count": d.column_count,
                "is_sample": d.is_sample,
                "is_cleaned_active": d.is_cleaned_active,
                "created_at": d.created_at.isoformat(),
            }
            for d in datasets[:6]
        ],
        "recent_sessions": [
            {
                "id": s.id,
                "dataset_id": s.dataset_id,
                "title": s.title,
                "status": s.status,
                "summary": s.summary,
                "created_at": s.created_at.isoformat(),
            }
            for s in sessions
        ],
        "recent_insights": [
            {
                "id": i.id,
                "dataset_id": i.dataset_id,
                "category": i.category,
                "title": i.title,
                "finding": i.finding,
                "supporting_metric": i.supporting_metric,
                "created_at": i.created_at.isoformat(),
            }
            for i in insights
        ],
        "processing_activity": job_manager.list_user_jobs(current_user.id),
    }


@router.get("/history/sessions")
def list_analysis_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = (
        db.query(AnalysisSession)
        .filter(AnalysisSession.user_id == current_user.id)
        .order_by(AnalysisSession.created_at.desc())
        .all()
    )
    return {
        "sessions": [
            {
                "id": s.id,
                "dataset_id": s.dataset_id,
                "title": s.title,
                "status": s.status,
                "config": s.config,
                "summary": s.summary,
                "created_at": s.created_at.isoformat(),
            }
            for s in rows
        ]
    }


@router.delete("/history/sessions/{session_id}")
def delete_analysis_session(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    sess = (
        db.query(AnalysisSession)
        .filter(AnalysisSession.id == session_id, AnalysisSession.user_id == current_user.id)
        .first()
    )
    if not sess:
        raise HTTPException(status_code=404, detail="Analysis session not found.")
    db.delete(sess)
    db.commit()
    return {"deleted": True, "session_id": session_id}
