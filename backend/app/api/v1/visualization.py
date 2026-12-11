from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.schemas import ChartRequest
from app.services.dataset_service import get_owned_dataset, load_dataset_df
from app.visualization.chart_recommender import recommend_charts
from app.visualization.plotly_builder import build_plotly_chart

router = APIRouter(prefix="/datasets/{dataset_id}/charts", tags=["Visualizations"])


@router.get("/recommended")
def get_recommended_charts(
    dataset_id: str,
    max_charts: int = Query(default=6, ge=1, le=12),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    df, filter_notes = load_dataset_df(ds)
    charts = recommend_charts(df, max_charts=max_charts)
    return {"dataset_id": ds.id, "applied_filters": filter_notes, "charts": charts}


@router.post("/build")
def build_custom_chart(
    dataset_id: str,
    payload: ChartRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    df, filter_notes = load_dataset_df(ds, filter_group=payload.filters)
    try:
        chart = build_plotly_chart(
            df,
            chart_type=payload.chart_type,
            x_column=payload.x_column,
            y_column=payload.y_column,
            color_column=payload.color_column,
            size_column=payload.size_column,
            aggregation=payload.aggregation,
            title=payload.title,
            x_label=payload.x_label,
            y_label=payload.y_label,
            top_n=payload.top_n,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    chart["applied_filters"] = filter_notes
    return chart
