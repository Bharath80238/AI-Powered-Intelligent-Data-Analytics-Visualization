import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.ai.conversational_analyst import answer_natural_language_query
from app.ai.insight_generator import generate_insights_for_dataset
from app.ai.llm_provider import get_llm_provider
from app.api.deps import get_current_user
from app.database.session import get_db
from app.models import ChatMessage, DatasetInsight, User
from app.schemas import ChatQueryRequest
from app.services.dataset_service import get_owned_dataset, load_dataset_df

router = APIRouter(tags=["AI Insights & Conversational Analyst"])


@router.get("/ai/status")
def get_ai_status(current_user: User = Depends(get_current_user)):
    llm = get_llm_provider()
    return {
        "provider": llm.provider_name,
        "llm_configured": llm.is_configured,
        "mode": "hybrid-llm-plus-deterministic" if llm.is_configured else "deterministic-fallback",
        "note": (
            "Gemini API is configured for narrative enrichment."
            if llm.is_configured
            else "GEMINI_API_KEY not set; deterministic statistical & NLP engine handles all queries without fabrication."
        ),
    }


@router.post("/datasets/{dataset_id}/insights/generate")
async def generate_dataset_insights(
    dataset_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    df, filter_notes = load_dataset_df(ds)
    bundle = await generate_insights_for_dataset(
        df,
        ds.name,
        profile=ds.profile_cache if not ds.active_filters else None,
        quality=ds.quality_cache if not ds.active_filters else None,
        eda=ds.eda_cache if not ds.active_filters else None,
    )

    # Replace stored insights for this dataset so revisited sessions have latest findings
    db.query(DatasetInsight).filter(
        DatasetInsight.dataset_id == ds.id,
        DatasetInsight.user_id == current_user.id,
    ).delete()

    for ins in bundle["insights"]:
        db.add(
            DatasetInsight(
                user_id=current_user.id,
                dataset_id=ds.id,
                category=ins["category"],
                title=ins["title"],
                finding=ins["finding"],
                supporting_metric=ins.get("supporting_metric"),
                column_name=ins.get("column_name"),
                evidence=ins.get("evidence"),
                explanation=ins["explanation"],
                implication=ins.get("implication"),
                confidence=ins.get("confidence", "verified"),
                limitation=ins.get("limitation"),
                source=ins.get("source", "deterministic"),
            )
        )
    db.commit()
    bundle["applied_filters"] = filter_notes
    return bundle


@router.get("/datasets/{dataset_id}/insights")
def list_dataset_insights(
    dataset_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    rows = (
        db.query(DatasetInsight)
        .filter(DatasetInsight.dataset_id == ds.id, DatasetInsight.user_id == current_user.id)
        .order_by(DatasetInsight.created_at.asc())
        .all()
    )
    return {
        "dataset_id": ds.id,
        "insights": [
            {
                "id": r.id,
                "category": r.category,
                "title": r.title,
                "finding": r.finding,
                "supporting_metric": r.supporting_metric,
                "column_name": r.column_name,
                "evidence": r.evidence,
                "explanation": r.explanation,
                "implication": r.implication,
                "confidence": r.confidence,
                "limitation": r.limitation,
                "source": r.source,
                "created_at": r.created_at.isoformat(),
            }
            for r in rows
        ],
    }


@router.post("/datasets/{dataset_id}/chat")
async def chat_with_dataset(
    dataset_id: str,
    payload: ChatQueryRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    conv_id = payload.conversation_id or str(uuid.uuid4())
    df, filter_notes = load_dataset_df(ds, filter_group=payload.filters)

    prior_msgs = (
        db.query(ChatMessage)
        .filter(
            ChatMessage.dataset_id == ds.id,
            ChatMessage.user_id == current_user.id,
            ChatMessage.conversation_id == conv_id,
        )
        .order_by(ChatMessage.created_at.asc())
        .all()
    )
    history = [{"role": m.role, "content": m.content} for m in prior_msgs]

    user_msg = ChatMessage(
        user_id=current_user.id,
        dataset_id=ds.id,
        conversation_id=conv_id,
        role="user",
        content=payload.question,
        applied_filters=filter_notes,
    )
    db.add(user_msg)
    db.flush()

    response = await answer_natural_language_query(
        df=df,
        dataset_name=ds.name,
        question=payload.question,
        history=history,
        filter_notes=filter_notes,
    )

    assistant_msg = ChatMessage(
        user_id=current_user.id,
        dataset_id=ds.id,
        conversation_id=conv_id,
        role="assistant",
        content=response["answer"],
        operation_spec=response.get("operation_spec"),
        computed_result=response.get("computed_result"),
        chart_spec=response.get("chart_spec"),
        applied_filters=filter_notes,
    )
    db.add(assistant_msg)
    db.commit()
    db.refresh(assistant_msg)

    return {
        "conversation_id": conv_id,
        "message": {
            "id": assistant_msg.id,
            "role": "assistant",
            "content": assistant_msg.content,
            "operation_spec": assistant_msg.operation_spec,
            "computed_result": assistant_msg.computed_result,
            "chart_spec": assistant_msg.chart_spec,
            "applied_filters": assistant_msg.applied_filters,
            "created_at": assistant_msg.created_at.isoformat(),
        },
    }


@router.get("/datasets/{dataset_id}/chat/history")
def get_chat_history(
    dataset_id: str,
    conversation_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    ds = get_owned_dataset(db, dataset_id, current_user.id)
    q = db.query(ChatMessage).filter(
        ChatMessage.dataset_id == ds.id,
        ChatMessage.user_id == current_user.id,
    )
    if conversation_id:
        q = q.filter(ChatMessage.conversation_id == conversation_id)
    msgs = q.order_by(ChatMessage.created_at.asc()).all()

    conversations = sorted({m.conversation_id for m in msgs})
    return {
        "dataset_id": ds.id,
        "conversations": conversations,
        "messages": [
            {
                "id": m.id,
                "conversation_id": m.conversation_id,
                "role": m.role,
                "content": m.content,
                "operation_spec": m.operation_spec,
                "computed_result": m.computed_result,
                "chart_spec": m.chart_spec,
                "applied_filters": m.applied_filters,
                "created_at": m.created_at.isoformat(),
            }
            for m in msgs
        ],
    }
