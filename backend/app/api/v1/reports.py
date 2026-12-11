import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.ai.insight_generator import generate_insights_for_dataset
from app.analytics.anomaly_detection import detect_anomalies
from app.analytics.correlation import compute_correlations
from app.analytics.data_quality import assess_data_quality
from app.analytics.eda import run_automated_eda
from app.analytics.forecasting import run_time_series_analysis
from app.analytics.profiling import profile_dataset
from app.api.deps import get_current_user
from app.core.storage import delete_file_safely, get_user_storage_dir, sanitize_filename
from app.database.session import get_db
from app.models import CleaningOperation, ReportRecord, User
from app.reporting.csv_exporter import export_csv_report
from app.reporting.excel_generator import generate_excel_report
from app.reporting.html_generator import generate_html_report
from app.reporting.pdf_generator import generate_pdf_report
from app.schemas import ReportGenerateRequest
from app.services.dataset_service import get_owned_dataset, load_dataset_df

router = APIRouter(tags=["Reports"])


@router.post("/datasets/{dataset_id}/reports/generate")
async def generate_report(
    dataset_id: str,
    payload: ReportGenerateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    df, _ = load_dataset_df(ds, filter_group=payload.filters)

    title = (payload.title or f"Analytical Report: {ds.name}").strip()
    fmt = payload.report_format
    reports_dir = get_user_storage_dir(current_user.id, subdir="reports")
    out_filename = f"{uuid.uuid4().hex[:8]}_{sanitize_filename(ds.name)}.{fmt}"
    out_path = reports_dir / out_filename

    if fmt == "csv":
        export_csv_report(out_path, df)
    else:
        prof = profile_dataset(df)
        qual = assess_data_quality(df)
        eda = run_automated_eda(df)
        corr = compute_correlations(df)
        anom = detect_anomalies(df, method="iqr", max_records=15)
        insights_bundle = await generate_insights_for_dataset(df, ds.name, prof, qual, eda)

        cleaning_ops = (
            db.query(CleaningOperation)
            .filter(CleaningOperation.dataset_id == ds.id)
            .order_by(CleaningOperation.step_order.asc())
            .all()
        )
        cleaning_hist = [
            {
                "step_order": op.step_order,
                "operation_type": op.operation_type,
                "rows_before": op.rows_before,
                "rows_after": op.rows_after,
                "summary": op.summary,
                "is_reverted": op.is_reverted,
            }
            for op in cleaning_ops
        ]

        ts = None
        if eda.get("datetime_columns") and eda.get("numeric_columns"):
            ts = run_time_series_analysis(df, eda["datetime_columns"][0], eda["numeric_columns"][0], periods=3)

        ds_meta = {
            "name": ds.name,
            "original_filename": ds.original_filename,
            "file_format": ds.file_format,
            "is_cleaned_active": ds.is_cleaned_active,
        }

        if fmt == "pdf":
            generate_pdf_report(
                output_path=out_path,
                report_title=title,
                dataset_meta=ds_meta,
                df=df,
                profile=prof,
                quality=qual,
                eda=eda,
                correlation=corr,
                anomalies=anom,
                insights_bundle=insights_bundle,
                cleaning_history=cleaning_hist,
                sections=payload.sections,
                time_series=ts,
            )
        elif fmt == "xlsx":
            generate_excel_report(
                output_path=out_path,
                report_title=title,
                df=df,
                profile=prof,
                quality=qual,
                eda=eda,
                insights_bundle=insights_bundle,
                cleaning_history=cleaning_hist,
            )
        elif fmt == "html":
            generate_html_report(
                output_path=out_path,
                report_title=title,
                dataset_meta=ds_meta,
                profile=prof,
                quality=qual,
                eda=eda,
                correlation=corr,
                anomalies=anom,
                insights_bundle=insights_bundle,
            )

    size_bytes = out_path.stat().st_size if out_path.exists() else 0
    rec = ReportRecord(
        user_id=current_user.id,
        dataset_id=ds.id,
        title=title,
        report_format=fmt,
        file_path=str(out_path),
        file_size_bytes=size_bytes,
        sections_included=payload.sections,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)

    return {
        "id": rec.id,
        "dataset_id": ds.id,
        "title": rec.title,
        "report_format": rec.report_format,
        "file_size_bytes": rec.file_size_bytes,
        "created_at": rec.created_at.isoformat(),
        "download_url": f"/api/v1/reports/{rec.id}/download",
    }


@router.get("/reports")
def list_reports(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = (
        db.query(ReportRecord)
        .filter(ReportRecord.user_id == current_user.id)
        .order_by(ReportRecord.created_at.desc())
        .all()
    )
    return {
        "reports": [
            {
                "id": r.id,
                "dataset_id": r.dataset_id,
                "title": r.title,
                "report_format": r.report_format,
                "file_size_bytes": r.file_size_bytes,
                "sections_included": r.sections_included,
                "created_at": r.created_at.isoformat(),
                "download_url": f"/api/v1/reports/{r.id}/download",
            }
            for r in rows
        ]
    }


@router.get("/reports/{report_id}/download")
def download_report(
    report_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rec = (
        db.query(ReportRecord)
        .filter(ReportRecord.id == report_id, ReportRecord.user_id == current_user.id)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=404, detail="Report not found.")
    path = Path(rec.file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Report file missing from storage.")

    media_map = {
        "pdf": "application/pdf",
        "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "html": "text/html",
        "csv": "text/csv",
    }
    dl_name = f"{sanitize_filename(rec.title)}.{rec.report_format}"
    return FileResponse(path=path, media_type=media_map.get(rec.report_format, "application/octet-stream"), filename=dl_name)


@router.delete("/reports/{report_id}")
def delete_report(
    report_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rec = (
        db.query(ReportRecord)
        .filter(ReportRecord.id == report_id, ReportRecord.user_id == current_user.id)
        .first()
    )
    if not rec:
        raise HTTPException(status_code=404, detail="Report not found.")
    delete_file_safely(rec.file_path)
    db.delete(rec)
    db.commit()
    return {"deleted": True, "report_id": report_id}
