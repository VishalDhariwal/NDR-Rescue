"""Mandatory automated evaluation endpoints (gated by ENABLE_EVAL_API)."""

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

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
) -> StartEvalConversationResponse:
    """Start or resume an evaluation conversation for a shipment AWB."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Evaluation orchestrator will be wired in Phase 3/4.",
    )


@router.post("/conversations/{conversation_id}/messages", response_model=SendEvalMessageResponse)
def send_eval_message(
    conversation_id: str,
    payload: SendEvalMessageRequest,
) -> SendEvalMessageResponse:
    """Deliver a customer message and return replies after synchronous action handling."""
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Evaluation orchestrator will be wired in Phase 3/4.",
    )
