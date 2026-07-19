"""Monitoring router — Health, metrics, audit, RBAC test."""
import os
from fastapi import APIRouter, Depends, Query
from core.database import get_db
from core.security import get_current_user
from core.serialization import serialize
from security_context import SecurityContext
import httpx

router = APIRouter()

RASA_URL = os.getenv("RASA_URL", "http://rasa:5005")
CHROMA_URL = os.getenv("CHROMA_URL", "http://chroma:8000")


@router.get("/")
async def root():
    return {
        "status": "ok", "version": "10.0",
        "model": "Rasa NLU + Gemini + LangChain + Chroma RAG",
        "db": "PostgreSQL", "chat_v2": "/api/chat/v2",
        "monitoring": "/api/monitoring/health",
    }


@router.get("/api/health")
async def health(conn=Depends(get_db)):
    await conn.fetchval("SELECT 1")
    return {"status": "healthy", "db": "connected"}


@router.get("/api/monitoring/health")
async def monitoring_health(conn=Depends(get_db)):
    checks = {"backend": "ok", "postgres": "unknown", "rasa": "unknown",
              "chroma": "unknown", "redis": "unknown"}
    try:
        await conn.fetchval("SELECT 1")
        checks["postgres"] = "ok"
    except Exception:
        checks["postgres"] = "down"
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{RASA_URL}/status", timeout=5.0)
            checks["rasa"] = "ok" if resp.status_code == 200 else "degraded"
    except Exception:
        checks["rasa"] = "down"
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{CHROMA_URL}/api/v1/collections", timeout=5.0)
            checks["chroma"] = "ok" if resp.status_code == 200 else "degraded"
    except Exception:
        checks["chroma"] = "down"
    import redis as redis_lib
    try:
        r = redis_lib.Redis(host="redis", port=6379, socket_timeout=3)
        r.ping()
        checks["redis"] = "ok"
    except Exception:
        checks["redis"] = "down"
    all_ok = all(v == "ok" for v in checks.values())
    return {"status": "healthy" if all_ok else "degraded", "checks": checks}


@router.get("/api/monitoring/metrics")
async def monitoring_metrics(conn=Depends(get_db)):
    total_users = await conn.fetchval("SELECT COUNT(*) FROM employees WHERE is_active = TRUE")
    total_chats = await conn.fetchval("SELECT COUNT(*) FROM chat_history")
    total_audit = await conn.fetchval("SELECT COUNT(*) FROM rh_chat_audit")
    top_intents = await conn.fetch(
        "SELECT intent, COUNT(*) as cnt FROM chat_history GROUP BY intent ORDER BY cnt DESC LIMIT 10")
    top_sources = await conn.fetch(
        "SELECT method, COUNT(*) as cnt FROM chat_history GROUP BY method ORDER BY cnt DESC LIMIT 10")
    avg_confidence = await conn.fetchval(
        "SELECT ROUND(AVG(confidence)::numeric, 4) FROM chat_history")
    return {
        "total_users": total_users, "total_chats": total_chats,
        "total_audit_entries": total_audit,
        "avg_confidence": float(avg_confidence) if avg_confidence else 0,
        "top_intents": [{"intent": r["intent"], "count": r["cnt"]} for r in top_intents],
        "top_sources": [{"source": r["method"], "count": r["cnt"]} for r in top_sources],
    }


@router.get("/api/monitoring/audit")
async def monitoring_audit(conn=Depends(get_db), limit: int = 50, role: str = None):
    query = "SELECT * FROM rh_chat_audit"
    params = []
    if role:
        query += " WHERE role = $1"
        params.append(role)
    query += f" ORDER BY created_at DESC LIMIT ${len(params)+1}"
    params.append(limit)
    rows = await conn.fetch(query, *params)
    return [serialize(dict(r)) for r in rows]


@router.get("/api/monitoring/rbac-test")
async def monitoring_rbac_test(user=Depends(get_current_user)):
    sc = SecurityContext.from_jwt(user)
    return {
        "matricule": sc.matricule, "role": sc.role, "scope": sc.scope,
        "can_view_self": True,
        "can_view_team": sc.role in ("manager", "rh", "admin"),
        "can_view_all": sc.role in ("rh", "admin"),
        "can_edit_employees": sc.role in ("rh", "admin"),
        "can_edit_salary": sc.role in ("rh", "admin"),
        "can_audit": sc.role in ("rh", "admin"),
    }
