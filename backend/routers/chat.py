"""Chat router — /api/chat, /api/chat/v2, /api/chat/v2/stream, history, NLP."""
import time
from collections import defaultdict
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import StreamingResponse
from core.database import get_db
from core.security import get_current_user
from core.models import ChatRequest, ChatRequestV2
from core.serialization import serialize, safe_json_dumps
from services.hr_service import fetch_employee, log_chat, log_chat_audit
from services.chat_service import route_message
from services.ai_service import detect_language, RASA_URL
from security_context import SecurityContext
from nlp.pipeline import pipeline, reset_session
from nlp.response_generator import generate_response
import httpx

router = APIRouter()


class RateLimiter:
    def __init__(self, max_per_minute: int = 30):
        self.max_per_minute = max_per_minute
        self.hits: dict[str, list[float]] = defaultdict(list)

    def is_allowed(self, key: str) -> bool:
        now = time.time()
        self.hits[key] = [t for t in self.hits[key] if now - t < 60]
        if len(self.hits[key]) >= self.max_per_minute:
            return False
        self.hits[key].append(now)
        return True

_rate_limiter = RateLimiter(30)


@router.post("/api/chat")
async def chat(body: ChatRequest, user=Depends(get_current_user), conn=Depends(get_db)):
    emp = await fetch_employee(conn, user["matricule"])
    if not emp:
        raise HTTPException(404, "Employé introuvable")
    session_id = body.session_id or user["matricule"]
    result = pipeline.predict(body.question, session_id=session_id)
    intent = result["intent"]
    confidence = result["confidence"]
    method = result["method"]
    hr_data = await fetch_employee(conn, user["matricule"])
    hr_safe = serialize(hr_data)
    emp_safe = serialize({k: v for k, v in emp.items() if k != "password_hash"})
    text = generate_response(emp_safe, intent, hr_safe, body.lang)
    await log_chat(conn, user["matricule"], body.question, intent,
                   confidence, method, text, body.lang, session_id)
    return {
        "text": text, "intent": intent, "hrData": hr_safe,
        "confidence": confidence, "scores": result.get("scores", {}),
        "method": method, "source": "tfidf-decision-tree-context",
        "context": result.get("context", []),
    }


@router.post("/api/chat/v2")
async def chat_v2(body: ChatRequestV2, user=Depends(get_current_user), conn=Depends(get_db)):
    matricule = user["matricule"]
    sc = SecurityContext.from_jwt(user)
    session_id = body.session_id or matricule
    if not _rate_limiter.is_allowed(matricule):
        raise HTTPException(429, "Trop de requêtes — patientez une minute.")
    result = await route_message(body.message, matricule, user.get("role", "employee"), sc, conn, session_id)
    await log_chat_audit(conn, matricule, sc.role, sc.scope, body.message,
                         result["intent"], result["confidence"], result["source"],
                         result["text"], detect_language(body.message), session_id)
    result["detected_lang"] = detect_language(body.message)
    return result


@router.post("/api/chat/v2/stream")
async def chat_v2_stream(body: ChatRequestV2, user=Depends(get_current_user), conn=Depends(get_db)):
    matricule = user["matricule"]
    sc = SecurityContext.from_jwt(user)
    session_id = body.session_id or matricule
    if not _rate_limiter.is_allowed(matricule):
        raise HTTPException(429, "Trop de requêtes — patientez une minute.")
    result = await route_message(body.message, matricule, user.get("role", "employee"), sc, conn, session_id)
    text = result["text"]
    detected_lang = detect_language(body.message)
    await log_chat_audit(conn, matricule, sc.role, sc.scope, body.message,
                         result["intent"], result["confidence"], result["source"],
                         text, detected_lang, session_id)

    async def event_generator():
        yield f"event: intent\ndata: {safe_json_dumps({'intent': result['intent'], 'confidence': result['confidence'], 'source': result['source']})}\n\n"
        if result["hrData"]:
            yield f"event: hrdata\ndata: {safe_json_dumps(result['hrData'])}\n\n"
        for i in range(0, len(text), 20):
            chunk = text[i:i+20]
            yield f"event: chunk\ndata: {safe_json_dumps({'text': chunk})}\n\n"
        yield f"event: done\ndata: {safe_json_dumps({'text': text, 'detected_lang': detected_lang})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.get("/api/chat/v2/health")
async def chat_v2_health():
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{RASA_URL}/status", timeout=5.0)
            rasa_ok = resp.status_code == 200
    except Exception:
        rasa_ok = False
    return {"rasa": "ok" if rasa_ok else "down", "version": "10.0"}


@router.get("/api/chat/history")
async def chat_history(user=Depends(get_current_user), conn=Depends(get_db), limit: int = 20):
    rows = await conn.fetch(
        """SELECT question, intent, confidence, method, response, lang, created_at
           FROM chat_history WHERE matricule = $1 ORDER BY created_at DESC LIMIT $2""",
        user["matricule"], limit
    )
    return [serialize(dict(r)) for r in rows]


@router.get("/api/nlp/stats")
async def nlp_stats(user=Depends(get_current_user)):
    return pipeline.stats()


@router.get("/api/nlp/test")
async def nlp_test(q: str, user=Depends(get_current_user)):
    return pipeline.predict(q)


@router.delete("/api/nlp/session/{session_id}")
async def nlp_reset_session(session_id: str, user=Depends(get_current_user)):
    reset_session(session_id)
    return {"message": f"Session {session_id} réinitialisée"}
