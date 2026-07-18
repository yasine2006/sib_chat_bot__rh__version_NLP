"""
routers/chat.py — Chat Gateway for Rasa + LangChain + Gemini
Handles: POST /api/chat, GET /api/chat/history
"""

import os
from typing import Optional
from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel
import httpx

from core.security import get_current_user
from security_context import SecurityContext

router = APIRouter(prefix="/api/chat", tags=["chat"])

RASA_URL = os.getenv("RASA_URL", "http://rasa:5005")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")


# ── Schemas ────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    lang: str = "fr"


class ChatResponse(BaseModel):
    text: str
    intent: str
    confidence: float
    source: str  # "rasa" | "rag" | "tool_call"
    hr_data: Optional[dict] = None


# ── Helpers ────────────────────────────────────────────────────

async def call_rasa(message: str, sender_id: str) -> dict:
    """Y-dir call m3a Rasa REST API."""
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{RASA_URL}/webhooks/rest/webhook",
            json={"sender": sender_id, "message": message},
            timeout=30.0
        )
        if response.status_code != 200:
            raise HTTPException(502, "Rasa ma t-t-tkallmch")
        return response.json()


async def call_rasa_nlu(message: str) -> dict:
    """Y-dir NLU prediction m3a Rasa."""
    async with httpx.AsyncClient() as client:
        response = await client.post(
            f"{RASA_URL}/model/parse",
            json={"text": message},
            timeout=30.0
        )
        if response.status_code != 200:
            raise HTTPException(502, "Rasa NLU ma khdmch")
        return response.json()


def get_security_context(jwt_payload: dict) -> SecurityContext:
    """Y-dir SecurityContext men JWT payload."""
    return SecurityContext.from_jwt(jwt_payload)


# ── Endpoints ──────────────────────────────────────────────────

@router.post("", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    user=Depends(get_current_user)
):
    """
    Chat endpoint — y-dir:
    1. SecurityContext men JWT
    2. Rasa NLU → intent + entities
    3. Route: RAG (policy) OR Tool Call (operational) OR Gemini (small talk)
    4. Return response
    """
    # 1. SecurityContext
    ctx = get_security_context(user)
    session_id = body.session_id or ctx.matricule

    # 2. Rasa NLU
    try:
        nlu_result = await call_rasa_nlu(body.message)
        intent = nlu_result.get("intent", {}).get("name", "fallback")
        confidence = nlu_result.get("intent", {}).get("confidence", 0.0)
        entities = nlu_result.get("entities", [])
    except Exception:
        intent = "fallback"
        confidence = 0.0
        entities = []

    # 3. Route based on intent
    if intent in ("leave_balance", "payroll", "pointage", "contract", "logistics"):
        # Operational data → Tool Call (live SQL)
        hr_data = await fetch_hr_data_tool(ctx, intent, entities)
        text = format_operational_response(intent, hr_data, body.lang)
        source = "tool_call"

    elif intent in ("policy_question", "procedure", "faq"):
        # Knowledge → RAG (Vector DB)
        rag_result = await call_rag_chain(body.message, ctx)
        text = rag_result.get("text", "Ma n-jib-ch l-ma3loumat")
        source = "rag"

    else:
        # Small talk / greeting / fallback → Gemini
        gemini_result = await call_gemini(body.message, body.lang)
        text = gemini_result.get("text", "Ma fhemtekch")
        source = "gemini"

    # 4. Return
    return ChatResponse(
        text=text,
        intent=intent,
        confidence=confidence,
        source=source,
        hr_data=None
    )


@router.get("/history")
async def chat_history(
    user=Depends(get_current_user),
    limit: int = Query(default=20, le=100)
):
    """Y-dir l-chat history dyal l-mo3tamar."""
    # Ghadi n-dirou ba3d
    return {"history": [], "message": "Coming soon"}


# ── Tool Call Functions ────────────────────────────────────────

async def fetch_hr_data_tool(ctx: SecurityContext, intent: str, entities: list) -> dict:
    """
    Y-dir tool call bach y-jib l-data men FastAPI HR services.
    Row-level filtering b SecurityContext.
    """
    # L-mochkil: Khassek t-dir call m3a l-backend dial l-mowadama
    # Hadchi ghadi n-dirou ba3d f Phase 1
    return {"intent": intent, "scope": ctx.scope.value, "entities": entities}


def format_operational_response(intent: str, hr_data: dict, lang: str) -> str:
    """Y-dir format l-response dyal l-operational data."""
    # Ghadi n-dirou ba3d m3a Gemini
    return f"L-ma3loumat: {hr_data}"


# ── RAG Functions ──────────────────────────────────────────────

async def call_rag_chain(message: str, ctx: SecurityContext) -> dict:
    """Y-dir RAG chain m3a LangChain + Chroma."""
    # Ghadi n-dirou ba3d f Phase 1
    return {"text": "RAG chain coming soon", "source": "chroma"}


# ── Gemini Functions ───────────────────────────────────────────

async def call_gemini(message: str, lang: str) -> dict:
    """Y-dir call m3a Gemini API."""
    # Ghadi n-dirou ba3d f Phase 1
    return {"text": "Gemini coming soon", "source": "gemini"}
