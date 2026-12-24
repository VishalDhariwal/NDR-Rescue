"""Mandatory automated evaluation endpoints (gated by ENABLE_EVAL_API)."""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Message
from app.db.session import get_db
from app.deps import get_tms_client
from app.services.conversation_orchestrator import (
    handle_customer_message,
    start_conversation,
)
from app.tms.client import TMSClient
from app.tms.exceptions import TMSAuthError, TMSError, TMSValidationError

router = APIRouter(prefix="/api/eval", tags=["evaluation"])


class StartEvalConversationRequest(BaseModel):
    """Request body for POST /api/eval/conversations."""

    awb: str = Field(..., min_length=1)
    tms_api_key: str = Field(..., min_length=1)


class EvalMessageOut(BaseModel):
    """Single message object in evaluation responses."""

    text: str


class StartEvalConversationResponse(BaseModel):
    """Response body for POST /api/eval/conversations."""

    conversation_id: str
    messages: list[EvalMessageOut]


class SendEvalMessageRequest(BaseModel):
    """Request body for POST /api/eval/conversations/{id}/messages."""

    text: str


class SendEvalMessageResponse(BaseModel):
    """Response body for POST /api/eval/conversations/{id}/messages."""

    messages: list[EvalMessageOut]


@router.post("/conversations", response_model=StartEvalConversationResponse)
def start_eval_conversation(
    payload: StartEvalConversationRequest,
    db: Session = Depends(get_db),
    tms_client: TMSClient = Depends(get_tms_client),
) -> StartEvalConversationResponse:
    """Start or resume an evaluation conversation for a shipment AWB."""
    try:
        conv = start_conversation(
            db,
            tms_client,
            payload.tms_api_key,
            awb=payload.awb,
        )
    except TMSAuthError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc
    except TMSValidationError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except TMSError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    outbound = db.scalars(
        select(Message)
        .where(Message.conversation_id == conv.id, Message.direction == "outbound")
        .order_by(Message.created_at)
    ).all()
    return StartEvalConversationResponse(
        conversation_id=conv.id,
        messages=[EvalMessageOut(text=m.content) for m in outbound],
    )


@router.post("/conversations/{conversation_id}/messages", response_model=SendEvalMessageResponse)
def send_eval_message(
    conversation_id: str,
    payload: SendEvalMessageRequest,
    db: Session = Depends(get_db),
    tms_client: TMSClient = Depends(get_tms_client),
) -> SendEvalMessageResponse:
    """Deliver a customer message and return replies after synchronous action handling."""
    try:
        replies = handle_customer_message(
            db,
            tms_client,
            conversation_id=conversation_id,
            text=payload.text,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except TMSError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    return SendEvalMessageResponse(messages=[EvalMessageOut(text=r) for r in replies])
