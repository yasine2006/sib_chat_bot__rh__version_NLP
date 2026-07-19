"""
main.py — FastAPI Backend SIB Chatbot RH v9.0
Base de données : PostgreSQL (asyncpg)
NLP             : Rasa NLU + Gemini + LangChain + Chroma RAG (knowledge)
Auth            : JWT + bcrypt
"""

import os
import uuid
import asyncio
import time
import google.generativeai as genai
from collections import defaultdict
from contextlib import asynccontextmanager
from typing import Optional

import httpx
import re
from fastapi import FastAPI, HTTPException, Depends, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
import asyncpg

from core.database  import get_pool, close_pool, get_db
from core.security  import (
    verify_password, create_token, get_current_user, hash_password
)
from nlp.pipeline          import pipeline, reset_session
from nlp.response_generator import generate_response
from nlp.langchain_pipeline import langchain_chat, clear_session as lc_clear_session
from security_context import SecurityContext

RASA_URL   = os.getenv("RASA_URL", "http://rasa:5005")
CHROMA_URL = os.getenv("CHROMA_URL", "http://chroma:8000")
GEMINI_KEY = os.getenv("GEMINI_KEY", "")
RATE_LIMIT_PER_MINUTE = int(os.getenv("RATE_LIMIT_PER_MINUTE", "30"))

if GEMINI_KEY:
    genai.configure(api_key=GEMINI_KEY)


# ── Rate Limiter ───────────────────────────────────────────────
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

_rate_limiter = RateLimiter(RATE_LIMIT_PER_MINUTE)


# ── PII Redaction ──────────────────────────────────────────────
def redact_pii(text: str) -> str:
    """Redact emails, phones, CIN numbers from logs."""
    text = re.sub(r'\b[\w.+-]+@[\w-]+\.[\w.-]+\b', '[EMAIL]', text)
    text = re.sub(r'\b0[5-7]\d{8}\b', '[PHONE]', text)
    text = re.sub(r'\b[A-Z]{1,2}\d{6,8}\b', '[CIN]', text)
    return text


# ══════════════════════════════════════════════════════════════════════════════
#  APP STARTUP / SHUTDOWN
# ══════════════════════════════════════════════════════════════════════════════

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("🚀  SIB Chatbot RH v5.0 — Démarrage...")
    await get_pool()          # init connection pool
    yield
    await close_pool()
    print("👋  Arrêt propre.")


app = FastAPI(
    title="SIB Chatbot RH",
    version="8.0",
    description="Chatbot RH intelligent — NLP + Rasa + Gemini + Chroma RAG + CDC",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# ══════════════════════════════════════════════════════════════════════════════
#  DB HELPERS
# ══════════════════════════════════════════════════════════════════════════════

async def fetch_employee(conn, matricule: str) -> dict | None:
    row = await conn.fetchrow(
        "SELECT * FROM employees WHERE matricule = $1 AND is_active = TRUE", matricule
    )
    return dict(row) if row else None


async def fetch_hr_data(conn, matricule: str, intent: str) -> dict | None:
    if intent == "LEAVE":
        from datetime import date
        annee = date.today().year
        row = await conn.fetchrow(
            "SELECT * FROM leaves WHERE matricule = $1 AND annee = $2", matricule, annee
        )
        return dict(row) if row else None

    if intent == "SALARY":
        row = await conn.fetchrow(
            "SELECT * FROM salaries WHERE matricule = $1", matricule
        )
        if not row:
            return None
        sal = dict(row)
        primes = await conn.fetch(
            "SELECT libelle, montant FROM salary_primes WHERE matricule = $1 AND recurrente = TRUE",
            matricule
        )
        sal["primes"] = [dict(p) for p in primes]
        return sal

    if intent == "ASSIGNMENT":
        row = await conn.fetchrow(
            "SELECT * FROM assignments WHERE matricule = $1 AND statut = 'En cours' ORDER BY date_debut DESC LIMIT 1",
            matricule
        )
        return dict(row) if row else None

    if intent == "CONTRACT":
        row = await conn.fetchrow(
            "SELECT * FROM contracts WHERE matricule = $1 AND statut = 'Actif' ORDER BY date_debut DESC LIMIT 1",
            matricule
        )
        return dict(row) if row else None

    if intent == "LOGISTICS":
        row = await conn.fetchrow(
            "SELECT * FROM logistics WHERE matricule = $1", matricule
        )
        return dict(row) if row else None

    return None


async def log_chat(conn, matricule: str, question: str, intent: str,
                   confidence: float, method: str, response: str,
                   lang: str, session_id: str):
    await conn.execute(
        """INSERT INTO chat_history
           (matricule, question, intent, confidence, method, response, lang, session_id)
           VALUES ($1,$2,$3,$4,$5,$6,$7,$8)""",
        matricule, question, intent, confidence, method, response, lang, session_id
    )


async def log_chat_audit(conn, matricule: str, role: str, scope: str,
                         question: str, intent: str, confidence: float,
                         source: str, response: str, lang: str, session_id: str):
    try:
        safe_q = redact_pii(question)
        safe_r = redact_pii(response)
        await conn.execute(
            """INSERT INTO rh_chat_audit
               (matricule, role, scope, question, intent, confidence,
                source, response, lang, session_id)
               VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10)""",
            matricule, role, scope, safe_q, intent, confidence,
            source, safe_r, lang, session_id
        )
    except Exception:
        pass


# ══════════════════════════════════════════════════════════════════════════════
#  SCHEMAS
# ══════════════════════════════════════════════════════════════════════════════

class LoginRequest(BaseModel):
    matricule: str
    password:  str

class ChatRequest(BaseModel):
    question:   str
    lang:       str = "fr"
    session_id: Optional[str] = None

class EmployeeUpdate(BaseModel):
    nom:          Optional[str] = None
    prenom:       Optional[str] = None
    email:        Optional[str] = None
    telephone:    Optional[str] = None
    poste:        Optional[str] = None
    departement:  Optional[str] = None
    is_active:    Optional[bool] = None
    role:         Optional[str] = None

class LeaveUpdate(BaseModel):
    total:    Optional[int] = None
    pris:     Optional[int] = None
    planifie: Optional[int] = None

class SalaryUpdate(BaseModel):
    base:             Optional[float] = None
    jour_versement:   Optional[int]   = None

class ContractUpdate(BaseModel):
    type:        Optional[str]  = None
    date_debut:  Optional[str]  = None
    date_fin:    Optional[str]  = None
    departement: Optional[str]  = None
    statut:      Optional[str]  = None

class LogisticsUpdate(BaseModel):
    vehicule:        Optional[str] = None
    immatriculation: Optional[str] = None
    permis_expiry:   Optional[str] = None
    visite_expiry:   Optional[str] = None
    carte_carburant: Optional[str] = None
    telephone_pro:   Optional[str] = None


# ══════════════════════════════════════════════════════════════════════════════
#  AUTH
# ══════════════════════════════════════════════════════════════════════════════

@app.post("/api/login")
async def login(body: LoginRequest, conn=Depends(get_db)):
    mat = body.matricule.upper().strip()
    row = await conn.fetchrow(
        "SELECT * FROM employees WHERE matricule = $1 AND is_active = TRUE", mat
    )
    if not row:
        raise HTTPException(401, "Matricule introuvable")
    emp = dict(row)
    if not verify_password(body.password, emp["password_hash"]):
        raise HTTPException(401, "Mot de passe incorrect")

    session_id = str(uuid.uuid4())
    token = create_token(emp["matricule"], emp.get("role", "employee"))
    safe = {k: v for k, v in emp.items()
            if k not in ("password_hash",) and not callable(v)}
    # Convert dates to strings for JSON
    for k, v in safe.items():
        if hasattr(v, "isoformat"):
            safe[k] = v.isoformat()
    return {"token": token, "employee": safe, "session_id": session_id}


@app.get("/api/me")
async def me(user=Depends(get_current_user), conn=Depends(get_db)):
    emp = await fetch_employee(conn, user["matricule"])
    if not emp:
        raise HTTPException(404, "Employé introuvable")
    safe = {k: v for k, v in emp.items() if k != "password_hash"}
    for k, v in safe.items():
        if hasattr(v, "isoformat"):
            safe[k] = v.isoformat()
    return safe


# ══════════════════════════════════════════════════════════════════════════════
#  CHAT
# ══════════════════════════════════════════════════════════════════════════════

@app.post("/api/chat")
async def chat(body: ChatRequest, user=Depends(get_current_user), conn=Depends(get_db)):
    emp = await fetch_employee(conn, user["matricule"])
    if not emp:
        raise HTTPException(404, "Employé introuvable")

    session_id = body.session_id or user["matricule"]

    # ── NLP ──────────────────────────────────────────────────────────────
    result     = pipeline.predict(body.question, session_id=session_id)
    intent     = result["intent"]
    confidence = result["confidence"]
    method     = result["method"]

    # ── Données HR ───────────────────────────────────────────────────────
    hr_data = await fetch_hr_data(conn, user["matricule"], intent)

    # Sérialiser hr_data (dates → str)
    hr_safe = None
    if hr_data:
        hr_safe = {}
        for k, v in hr_data.items():
            hr_safe[k] = v.isoformat() if hasattr(v, "isoformat") else v

    # ── Réponse naturelle ─────────────────────────────────────────────────
    emp_safe = {k: (v.isoformat() if hasattr(v, "isoformat") else v)
                for k, v in emp.items() if k != "password_hash"}
    text = generate_response(emp_safe, intent, hr_safe, body.lang)

    # ── Log en base ───────────────────────────────────────────────────────
    await log_chat(conn, user["matricule"], body.question, intent,
                   confidence, method, text, body.lang, session_id)

    return {
        "text":       text,
        "intent":     intent,
        "hrData":     hr_safe,
        "confidence": confidence,
        "scores":     result.get("scores", {}),
        "method":     method,
        "source":     "tfidf-decision-tree-context",
        "context":    result.get("context", []),
    }


# ══════════════════════════════════════════════════════════════════════════════
#  EMPLOYEES (CRUD)
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/api/employees")
async def list_employees(user=Depends(get_current_user), conn=Depends(get_db)):
    if user.get("role") not in ("rh", "admin", "manager"):
        raise HTTPException(403, "Accès non autorisé")
    rows = await conn.fetch("SELECT * FROM employees ORDER BY matricule")
    result = []
    for row in rows:
        d = {k: (v.isoformat() if hasattr(v, "isoformat") else v)
             for k, v in dict(row).items() if k != "password_hash"}
        result.append(d)
    return result


@app.get("/api/employees/{matricule}")
async def get_employee(matricule: str, user=Depends(get_current_user), conn=Depends(get_db)):
    if user["matricule"] != matricule and user.get("role") not in ("rh","admin","manager"):
        raise HTTPException(403, "Accès non autorisé")
    emp = await fetch_employee(conn, matricule.upper())
    if not emp:
        raise HTTPException(404, "Employé introuvable")
    return {k: (v.isoformat() if hasattr(v, "isoformat") else v)
            for k, v in emp.items() if k != "password_hash"}


@app.patch("/api/employees/{matricule}")
async def update_employee(matricule: str, body: EmployeeUpdate,
                          user=Depends(get_current_user), conn=Depends(get_db)):
    if user.get("role") not in ("rh", "admin"):
        raise HTTPException(403, "Réservé aux RH/Admin")
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(400, "Aucune donnée à mettre à jour")
    fields = ", ".join(f"{k} = ${i+2}" for i, k in enumerate(updates))
    values = list(updates.values())
    await conn.execute(
        f"UPDATE employees SET {fields} WHERE matricule = $1",
        matricule.upper(), *values
    )
    return {"message": "Employé mis à jour", "matricule": matricule.upper()}


# ══════════════════════════════════════════════════════════════════════════════
#  LEAVES (CRUD)
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/api/leaves/{matricule}")
async def get_leaves(matricule: str, annee: int = Query(default=None),
                     user=Depends(get_current_user), conn=Depends(get_db)):
    from datetime import date as dt
    annee = annee or dt.today().year
    if user["matricule"] != matricule and user.get("role") not in ("rh","admin","manager"):
        raise HTTPException(403, "Accès non autorisé")
    row = await conn.fetchrow(
        "SELECT * FROM leaves WHERE matricule = $1 AND annee = $2",
        matricule.upper(), annee
    )
    if not row:
        raise HTTPException(404, "Données de congés introuvables")
    return dict(row)


@app.patch("/api/leaves/{matricule}")
async def update_leaves(matricule: str, body: LeaveUpdate,
                        user=Depends(get_current_user), conn=Depends(get_db)):
    if user.get("role") not in ("rh", "admin"):
        raise HTTPException(403, "Réservé aux RH/Admin")
    from datetime import date as dt
    annee = dt.today().year
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(400, "Rien à mettre à jour")
    fields = ", ".join(f"{k} = ${i+3}" for i, k in enumerate(updates))
    values = list(updates.values())
    await conn.execute(
        f"UPDATE leaves SET {fields} WHERE matricule = $1 AND annee = $2",
        matricule.upper(), annee, *values
    )
    return {"message": "Congés mis à jour"}


# ══════════════════════════════════════════════════════════════════════════════
#  SALARY (CRUD)
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/api/salary/{matricule}")
async def get_salary(matricule: str, user=Depends(get_current_user), conn=Depends(get_db)):
    if user["matricule"] != matricule and user.get("role") not in ("rh","admin"):
        raise HTTPException(403, "Accès non autorisé")
    row = await conn.fetchrow("SELECT * FROM salaries WHERE matricule = $1", matricule.upper())
    if not row:
        raise HTTPException(404, "Données de salaire introuvables")
    sal = dict(row)
    primes = await conn.fetch(
        "SELECT * FROM salary_primes WHERE matricule = $1", matricule.upper()
    )
    sal["primes"] = [dict(p) for p in primes]
    for k, v in sal.items():
        if hasattr(v, "isoformat"):
            sal[k] = v.isoformat()
    return sal


@app.patch("/api/salary/{matricule}")
async def update_salary(matricule: str, body: SalaryUpdate,
                        user=Depends(get_current_user), conn=Depends(get_db)):
    if user.get("role") not in ("rh", "admin"):
        raise HTTPException(403, "Réservé aux RH/Admin")
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(400, "Rien à mettre à jour")
    fields = ", ".join(f"{k} = ${i+2}" for i, k in enumerate(updates))
    values = list(updates.values())
    await conn.execute(
        f"UPDATE salaries SET {fields} WHERE matricule = $1",
        matricule.upper(), *values
    )
    return {"message": "Salaire mis à jour"}


# ══════════════════════════════════════════════════════════════════════════════
#  ASSIGNMENTS (CRUD)
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/api/assignments/{matricule}")
async def get_assignments(matricule: str, user=Depends(get_current_user), conn=Depends(get_db)):
    if user["matricule"] != matricule and user.get("role") not in ("rh","admin","manager"):
        raise HTTPException(403, "Accès non autorisé")
    rows = await conn.fetch(
        "SELECT * FROM assignments WHERE matricule = $1 ORDER BY date_debut DESC",
        matricule.upper()
    )
    result = []
    for row in rows:
        d = {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in dict(row).items()}
        result.append(d)
    return result


# ══════════════════════════════════════════════════════════════════════════════
#  LOGISTICS (CRUD)
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/api/logistics/{matricule}")
async def get_logistics(matricule: str, user=Depends(get_current_user), conn=Depends(get_db)):
    if user["matricule"] != matricule and user.get("role") not in ("rh","admin"):
        raise HTTPException(403, "Accès non autorisé")
    row = await conn.fetchrow("SELECT * FROM logistics WHERE matricule = $1", matricule.upper())
    if not row:
        raise HTTPException(404, "Logistique introuvable")
    d = {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in dict(row).items()}
    return d


@app.patch("/api/logistics/{matricule}")
async def update_logistics(matricule: str, body: LogisticsUpdate,
                           user=Depends(get_current_user), conn=Depends(get_db)):
    if user.get("role") not in ("rh", "admin"):
        raise HTTPException(403, "Réservé aux RH/Admin")
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(400, "Rien à mettre à jour")
    fields = ", ".join(f"{k} = ${i+2}" for i, k in enumerate(updates))
    values = list(updates.values())
    await conn.execute(
        f"UPDATE logistics SET {fields} WHERE matricule = $1",
        matricule.upper(), *values
    )
    return {"message": "Logistique mise à jour"}


# ══════════════════════════════════════════════════════════════════════════════
#  CONTRACTS (CRUD)
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/api/contracts/{matricule}")
async def get_contracts(matricule: str, user=Depends(get_current_user), conn=Depends(get_db)):
    if user["matricule"] != matricule and user.get("role") not in ("rh","admin","manager"):
        raise HTTPException(403, "Accès non autorisé")
    rows = await conn.fetch(
        "SELECT * FROM contracts WHERE matricule = $1 ORDER BY date_debut DESC",
        matricule.upper()
    )
    result = []
    for row in rows:
        d = {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in dict(row).items()}
        result.append(d)
    return result


# ══════════════════════════════════════════════════════════════════════════════
#  CHAT HISTORY
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/api/chat/history")
async def chat_history(user=Depends(get_current_user), conn=Depends(get_db),
                       limit: int = Query(default=20, le=100)):
    rows = await conn.fetch(
        """SELECT question, intent, confidence, method, response, lang, created_at
           FROM chat_history WHERE matricule = $1
           ORDER BY created_at DESC LIMIT $2""",
        user["matricule"], limit
    )
    result = []
    for row in rows:
        d = {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in dict(row).items()}
        result.append(d)
    return result


# ══════════════════════════════════════════════════════════════════════════════
#  NLP ENDPOINTS
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/api/nlp/stats")
async def nlp_stats(user=Depends(get_current_user)):
    return pipeline.stats()


@app.get("/api/nlp/test")
async def nlp_test(q: str, user=Depends(get_current_user)):
    return pipeline.predict(q)


@app.delete("/api/nlp/session/{session_id}")
async def nlp_reset_session(session_id: str, user=Depends(get_current_user)):
    reset_session(session_id)
    return {"message": f"Session {session_id} réinitialisée"}


# ══════════════════════════════════════════════════════════════════════════════
#  CHAT V2 — Rasa NLU + DB (Phase 1)
# ══════════════════════════════════════════════════════════════════════════════

class ChatRequestV2(BaseModel):
    message: str
    lang: str = "fr"
    session_id: Optional[str] = None


def build_security_context(user: dict) -> SecurityContext:
    return SecurityContext.from_jwt(user)


async def fetch_hr_data_sc(conn, matricule: str, intent: str, sc: SecurityContext) -> dict | None:
    """Fetch HR data with row-level RBAC filtering."""
    target = matricule  # default: self

    # managers can see team (we'll allow any matricule for now via query param)
    # rh/admin can see anyone
    if sc.scope == "self":
        target = sc.matricule  # force self

    return await fetch_hr_data(conn, target, intent)


async def call_rasa_nlu(message: str) -> dict:
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{RASA_URL}/model/parse",
                json={"text": message},
                timeout=10.0,
            )
            if resp.status_code != 200:
                return {"intent": {"name": "fallback", "confidence": 0.0}}
            return resp.json()
    except Exception:
        return {"intent": {"name": "fallback", "confidence": 0.0}}


async def call_rasa_chat(message: str, sender_id: str) -> list:
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{RASA_URL}/webhooks/rest/webhook",
                json={"sender": sender_id, "message": message},
                timeout=10.0,
            )
            if resp.status_code != 200:
                return [{"text": "Ma fhemtekch."}]
            return resp.json()
    except Exception:
        return [{"text": "Ma fhemtekch."}]


def _serialize(data):
    """Convert asyncpg types to JSON-safe dicts."""
    if not data:
        return None
    if isinstance(data, dict):
        return {k: v.isoformat() if hasattr(v, "isoformat") else v for k, v in data.items()}
    return data


# ══════════════════════════════════════════════════════════════════════════════
#  GEMINI — Small Talk + Greeting
# ══════════════════════════════════════════════════════════════════════════════

GEMINI_SYSTEM = """Nta assistant RH dyal shirkat SIB (Société Internationale de Banque).
Kan t-addi b darija maghribiya, fransawi, english, w 3arabi.
Kan jaweb 3la les questions HR: salaire, congés, contrats, affectations.
Ma 3ndekch l-ma3loumat 3la les salaries具体 dial les employés — goul "chuf l-admin".
Jaweb b nass li t-kellmou bik b nafs l-lougha (darija → darija, fr → fr, en → en).
B sora w mukhtasara (max 3 juml)."""


async def call_gemini(message: str) -> str:
    if not GEMINI_KEY:
        return get_local_fallback(message)
    try:
        model = genai.GenerativeModel(
            model_name="gemini-2.0-flash",
            system_instruction=GEMINI_SYSTEM,
        )
        loop = asyncio.get_event_loop()
        resp = await asyncio.wait_for(
            loop.run_in_executor(None, lambda: model.generate_content(message)),
            timeout=8.0,
        )
        return resp.text or get_local_fallback(message)
    except Exception:
        return get_local_fallback(message)


# ══════════════════════════════════════════════════════════════════════════════
#  CHROMA RAG — Knowledge (policy / procedure / faq) — raw HTTP (no chromadb pkg)
# ══════════════════════════════════════════════════════════════════════════════

async def chroma_query(text: str, n_results: int = 3) -> list[str]:
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"{CHROMA_URL}/api/v1/collections/hr_policies/query",
                json={"query_texts": [text], "n_results": n_results},
            )
            if resp.status_code == 200:
                data = resp.json()
                docs = data.get("documents", [[]])[0]
                return docs if docs else []
    except Exception:
        pass
    return []


GEMINI_RAG_SYSTEM = """Nta assistant RH dyal SIB. Khassek t-jaweb 3la l-question b based 3la les documents li ghadi nt3tik.
Les documents hiya les politiques w procédures HR dial SIB.
Jaweb b nass li t-kellmou bik b nafs l-lougha (darija → darija, fr → fr, en → en).
B sora, w direct. Ma t-fabricchi."""


async def call_rasa_chat_fallback(message: str) -> str:
    try:
        rasa_chat = await call_rasa_chat(message, "fallback-user")
        return rasa_chat[0].get("text", "Ma fhemtekch.") if rasa_chat else "Ma fhemtekch."
    except Exception:
        return "Ana assistant RH dyal SIB. Kifach n-t-t-3awnek?"


async def rag_answer(question: str, context_docs: list[str]) -> str:
    if not GEMINI_KEY:
        return get_local_fallback(question)
    context = "\n\n---\n\n".join(context_docs) if context_docs else "Ma kaynch documents."
    prompt = f"Context:\n{context}\n\nQuestion: {question}\n\nJaweb:"
    try:
        model = genai.GenerativeModel(
            model_name="gemini-2.0-flash",
            system_instruction=GEMINI_RAG_SYSTEM,
        )
        loop = asyncio.get_event_loop()
        resp = await asyncio.wait_for(
            loop.run_in_executor(None, lambda: model.generate_content(prompt)),
            timeout=8.0,
        )
        return resp.text or get_local_fallback(question)
    except Exception:
        docs_summary = " ".join(context_docs[:2]) if context_docs else ""
        return f"**Information SIB:**\n\n{docs_summary[:500]}" if docs_summary else get_local_fallback(question)


async def get_rag_response(question: str) -> str:
    docs = await chroma_query(question, n_results=3)
    if not docs:
        return get_local_fallback(question)
    return await rag_answer(question, docs)


def format_payroll(sal: dict) -> str:
    base = sal.get("base", 0)
    primes = sal.get("primes", [])
    total_primes = sum(p.get("montant", 0) for p in primes)
    total = base + total_primes
    lines = [
        f"**Salaire — {sal.get('matricule', '')}**",
        f"",
        f"Base: **{base:,.0f} DH/mois**",
    ]
    if primes:
        lines.append("Primes:")
        for p in primes:
            lines.append(f"  • {p.get('libelle', 'N/A')}: {p.get('montant', 0):,.0f} DH")
    lines.append(f"**Total: {total:,.0f} DH/mois**")
    versement = sal.get("jour_versement")
    dernier = sal.get("dernier_versement")
    if versement:
        lines.append(f"Versement: le {versement} de chaque mois")
    if dernier:
        lines.append(f"Dernier versement: {dernier}")
    return "\n".join(lines)


def format_leave_balance(leaves: dict) -> str:
    total = leaves.get("total", 0)
    pris = leaves.get("pris", 0)
    planifie = leaves.get("planifie", 0)
    restant = total - pris
    disponible = restant - planifie
    return (
        f"**Solde congé — {leaves.get('matricule', '')} ({leaves.get('annee', '')})**\n"
        f"\n"
        f"Total annuel: **{total} jours**\n"
        f"Déjà pris: **{pris} jours**\n"
        f"Planifié: **{planifie} jours**\n"
        f"Restant: **{restant} jours**\n"
        f"Disponible (hors planifié): **{disponible} jours**"
    )


def format_leave_request() -> str:
    return (
        "**Demande de congé**\n"
        "\n"
        "Pour soumettre votre demande:\n"
        "1. Précisez le type (annuel / maladie / sans solde)\n"
        "2. Indiquez les dates souhaitées\n"
        "3. Justification si nécessaire\n"
        "\n"
        "La demande sera envoyée à votre manager pour validation."
    )


def format_contract(contract: dict) -> str:
    date_fin = contract.get("date_fin")
    sal_base = contract.get("salaire_base", 0) or 0
    return (
        f"**Contrat — {contract.get('matricule', '')}**\n"
        f"\n"
        f"Type: **{contract.get('type', 'N/A')}**\n"
        f"Statut: **{contract.get('statut', 'N/A')}**\n"
        f"Département: {contract.get('departement', 'N/A')}\n"
        f"Date début: {contract.get('date_debut', 'N/A')}\n"
        f"Date fin: {date_fin if date_fin else 'CDI — pas de date de fin'}\n"
        f"Salaire base: {sal_base:,.0f} DH"
    )


def format_assignment(assignment: dict) -> str:
    return (
        f"**Affectation — {assignment.get('matricule', '')}**\n"
        f"\n"
        f"Code mission: **{assignment.get('code', 'N/A')}**\n"
        f"Client: {assignment.get('client', 'N/A')}\n"
        f"Ville: {assignment.get('ville', 'N/A')}\n"
        f"Date début: {assignment.get('date_debut', 'N/A')}\n"
        f"Date fin: {assignment.get('date_fin', 'En cours')}\n"
        f"Statut: {assignment.get('statut', 'N/A')}"
    )


def format_logistics(log: dict) -> str:
    vehicule = log.get("vehicule")
    if not vehicule:
        return (
            f"**Logistique — {log.get('matricule', '')}**\n"
            f"\n"
            f"Aucun véhicule attribué.\n"
            f"Téléphone pro: {log.get('telephone_pro', 'N/A')}"
        )
    return (
        f"**Logistique — {log.get('matricule', '')}**\n"
        f"\n"
        f"Véhicule: **{vehicule}**\n"
        f"Immatriculation: {log.get('immatriculation', 'N/A')}\n"
        f"Permis expires: {log.get('permis_expiry', 'N/A')}\n"
        f"Visite technique: {log.get('visite_expiry', 'N/A')}\n"
        f"Carte carburant: {log.get('carte_carburant', 'N/A')}\n"
        f"Téléphone pro: {log.get('telephone_pro', 'N/A')}"
    )


def format_profile(emp: dict) -> str:
    return (
        f"**Profil — {emp.get('prenom', '')} {emp.get('nom', '')}**\n"
        f"\n"
        f"Matricule: {emp.get('matricule', 'N/A')}\n"
        f"Poste: {emp.get('poste', 'N/A')}\n"
        f"Département: {emp.get('departement', 'N/A')}\n"
        f"Email: {emp.get('email', 'N/A')}\n"
        f"Téléphone: {emp.get('telephone', 'N/A')}\n"
        f"Date embauche: {emp.get('date_embauche', 'N/A')}"
    )


INTENT_FORMATTERS = {
    "payroll":       format_payroll,
    "leave_balance": format_leave_balance,
    "leave_request": format_leave_request,
    "contract":      format_contract,
    "logistics":     format_logistics,
    "assignment":    format_assignment,
    "profile":       format_profile,
}

INTENT_DB_MAP = {
    "leave_balance": "LEAVE",
    "leave_request": "LEAVE",
    "payroll":       "SALARY",
    "contract":      "CONTRACT",
    "logistics":     "LOGISTICS",
    "assignment":    "ASSIGNMENT",
    "profile":       None,
}


GEMINI_INTENTS = {"small_talk", "greet"}
RAG_INTENTS = {"policy_question", "procedure", "faq"}


# ── Local fallback (when Gemini is down / slow) ────────────────
LOCAL_FALLBACK = {
    "conge": "**Politique Congés SIB**\n\n"
             "• Droit annuel: **30 jours** de congé payé\n"
             "• Congé maladie: sur justificatif médical\n"
             "• Congé sans solde: sur demande exceptionnelle\n"
             "• Délai de demande: **48h minimum** avant la date souhaitée\n"
             "• Validation: par le manager hiérarchique\n"
             "• Solde disponible: vérifiez avec le bouton 📅 Congés",
    "salaire": "**Information Salaire**\n\n"
               "• Versement: le **28** de chaque mois\n"
               "• Base + primes selon poste et affectation\n"
               "• Consultez vos détails avec le bouton 💰 Salaire",
    "contrat": "**Information Contrat**\n\n"
               "• Types: CDI, CDD, Intérim\n"
               "• Consultez vos détails avec le bouton 📄 Contrat",
    "affectation": "**Information Affectation**\n\n"
                    "• Missions terrain chez les clients SIB\n"
                    "• Consultez avec le bouton 📍 Affectation",
    "default": "Bonjour ! Je suis votre assistant RH SIB.\n\n"
               "Je peux vous aider sur:\n"
               "• 📅 Congés (solde, demande)\n"
               "• 💰 Salaire\n"
               "• 📄 Contrat\n"
               "• 📍 Affectation\n"
               "• 🚗 Véhicule\n\n"
               "Posez votre question !",
}

def get_local_fallback(message: str) -> str | None:
    msg = message.lower()
    keywords = {
        "conge": ["congé", "conge", "congés", "conges", "vacances", "jour", "3andi",
                  "solde", "nchd", "nchdi", "nchdch", "demande", "demande conge"],
        "salaire": ["salaire", "salaier", "salaier", "salary", "argent", "prime",
                    "dh", "dirham", "paiement", "versement", "s1aeli", "rsaeli"],
        "contrat": ["contrat", "contract", "cdi", "cdd", "date fin", "date début"],
        "affectation": ["affectation", "mission", "client", "ville", "affecté"],
    }
    for key, words in keywords.items():
        if any(w in msg for w in words):
            return LOCAL_FALLBACK[key]
    return LOCAL_FALLBACK["default"]


def detect_language(text: str) -> str:
    """Detect message language: ar (Arabic/Darija), fr (French), en (English)."""
    text = text.strip()
    arabic_chars = len(re.findall(r'[\u0600-\u06FF\u0750-\u077F]', text))
    total_alpha = len(re.findall(r'[a-zA-Z\u0600-\u06FF\u0750-\u077F]', text))
    if total_alpha == 0:
        return "fr"
    arabic_ratio = arabic_chars / total_alpha
    if arabic_ratio > 0.3:
        return "ar"
    french_words = {"le", "la", "les", "de", "du", "des", "un", "une", "est", "sont",
                    "avoir", "faire", "aller", "mon", "ma", "mes", "je", "tu", "il",
                    "nous", "vous", "ils", "bonjour", "merci", "oui", "non", "combien"}
    english_words = {"the", "is", "are", "was", "were", "have", "has", "do", "does",
                     "can", "could", "would", "should", "my", "your", "his", "her",
                     "hello", "thank", "yes", "no", "how", "what", "when", "where"}
    words = set(text.lower().split())
    fr_count = len(words & french_words)
    en_count = len(words & english_words)
    if fr_count > en_count:
        return "fr"
    if en_count > fr_count:
        return "en"
    return "fr"


@app.post("/api/chat/v2")
async def chat_v2(body: ChatRequestV2, user=Depends(get_current_user), conn=Depends(get_db)):
    matricule = user["matricule"]
    role = user.get("role", "employee")
    sc = build_security_context(user)
    session_id = body.session_id or matricule
    detected_lang = detect_language(body.message)

    if not _rate_limiter.is_allowed(matricule):
        raise HTTPException(429, "Trop de requêtes — patientez une minute.")

    nlu_result = await call_rasa_nlu(body.message)
    intent = nlu_result.get("intent", {}).get("name", "fallback")
    confidence = nlu_result.get("intent", {}).get("confidence", 0.0)

    hr_data = None
    text = ""
    source = "rasa"

    # ── Route 1: Operational → DB (RBAC-filtered) ───────────────
    if intent in INTENT_FORMATTERS:
        db_intent = INTENT_DB_MAP.get(intent)
        if db_intent:
            hr_data_raw = await fetch_hr_data_sc(conn, matricule, db_intent, sc)
            hr_data = _serialize(hr_data_raw)
        elif intent == "profile":
            if sc.scope == "self":
                emp = await fetch_employee(conn, sc.matricule)
            else:
                emp = await fetch_employee(conn, matricule)
            hr_data = _serialize(emp)
            if hr_data:
                hr_data.pop("password_hash", None)

        formatter = INTENT_FORMATTERS[intent]
        if intent == "leave_request":
            text = formatter()
        elif hr_data:
            text = formatter(hr_data)
        else:
            text = f"Ma l-ma3loumat dial **{intent}** mch mawjouda f la base de données."

        source = "rasa+db"

    # ── Route 2: Knowledge → Chroma RAG (with lang filter) ─────
    elif intent in RAG_INTENTS:
        text = await get_rag_response(body.message)
        source = "rag+gemini"

    # ── Route 3: Small talk / Greeting → Gemini ─────────────────
    elif intent in GEMINI_INTENTS:
        text = await call_gemini(body.message)
        source = "gemini"

    # ── Route 3b: Fallback intent → try Gemini first, then cascade ──
    elif intent == "nlu_fallback":
        text = await call_gemini(body.message)
        source = "gemini"
        if not text:
            rasa_chat = await call_rasa_chat(body.message, session_id)
            text = rasa_chat[0].get("text", "") if rasa_chat else ""
            source = "rasa-fallback"
        if not text:
            text = await langchain_chat(body.message, session_id)
            source = "langchain"
        if not text:
            text = "Ma fhemtekch. Jarrab b-kelma o7ra."
            source = "fallback-local"

    # ── Route 4: Fallback → LangChain (intelligent agent) ──────
    else:
        lc_response = await langchain_chat(body.message, session_id)
        if lc_response:
            text = lc_response
            source = "langchain"
        else:
            rasa_chat = await call_rasa_chat(body.message, session_id)
            text = rasa_chat[0].get("text", "Ma fhemtekch.") if rasa_chat else "Ma fhemtekch."
            source = "rasa-fallback"

    # ── Audit log ──────────────────────────────────────────────
    await log_chat_audit(conn, matricule, sc.role, sc.scope, body.message,
                         intent, confidence, source, text, detected_lang, session_id)

    return {
        "text": text,
        "intent": intent,
        "confidence": round(confidence, 4),
        "source": source,
        "hrData": hr_data,
        "detected_lang": detected_lang,
    }


@app.get("/api/chat/v2/health")
async def chat_v2_health():
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{RASA_URL}/status", timeout=5.0)
            rasa_ok = resp.status_code == 200
    except Exception:
        rasa_ok = False
    return {"rasa": "ok" if rasa_ok else "down", "version": "7.0"}


# ══════════════════════════════════════════════════════════════════════════════
#  CHAT V2 STREAM — SSE (Server-Sent Events)
# ══════════════════════════════════════════════════════════════════════════════

@app.post("/api/chat/v2/stream")
async def chat_v2_stream(body: ChatRequestV2, user=Depends(get_current_user),
                         conn=Depends(get_db)):
    matricule = user["matricule"]
    role = user.get("role", "employee")
    sc = build_security_context(user)
    session_id = body.session_id or matricule
    detected_lang = detect_language(body.message)

    nlu_result = await call_rasa_nlu(body.message)
    intent = nlu_result.get("intent", {}).get("name", "fallback")
    confidence = nlu_result.get("intent", {}).get("confidence", 0.0)

    hr_data = None
    text = ""
    source = "rasa"

    if intent in INTENT_FORMATTERS:
        db_intent = INTENT_DB_MAP.get(intent)
        if db_intent:
            hr_data_raw = await fetch_hr_data_sc(conn, matricule, db_intent, sc)
            hr_data = _serialize(hr_data_raw)
        elif intent == "profile":
            emp = await fetch_employee(conn, sc.matricule if sc.scope == "self" else matricule)
            hr_data = _serialize(emp)
            if hr_data:
                hr_data.pop("password_hash", None)
        formatter = INTENT_FORMATTERS[intent]
        if intent == "leave_request":
            text = formatter()
        elif hr_data:
            text = formatter(hr_data)
        else:
            text = f"Ma l-ma3loumat dial **{intent}** mch mawjouda f la base de données."
        source = "rasa+db"
    elif intent in RAG_INTENTS:
        text = await get_rag_response(body.message)
        source = "rag+gemini"
    elif intent in GEMINI_INTENTS:
        text = await call_gemini(body.message)
        source = "gemini"
    elif intent == "nlu_fallback":
        text = await call_gemini(body.message)
        source = "gemini"
        if not text:
            rasa_chat = await call_rasa_chat(body.message, session_id)
            text = rasa_chat[0].get("text", "") if rasa_chat else ""
            source = "rasa-fallback"
        if not text:
            text = await langchain_chat(body.message, session_id)
            source = "langchain"
        if not text:
            text = "Ma fhemtekch. Jarrab b-kelma o7ra."
            source = "fallback-local"
    else:
        lc_response = await langchain_chat(body.message, session_id)
        if lc_response:
            text = lc_response
            source = "langchain"
        else:
            rasa_chat = await call_rasa_chat(body.message, session_id)
            text = rasa_chat[0].get("text", "Ma fhemtekch.") if rasa_chat else "Ma fhemtekch."
            source = "rasa-fallback"

    await log_chat_audit(conn, matricule, sc.role, sc.scope, body.message,
                         intent, confidence, source, text, detected_lang, session_id)

    import json

    async def event_generator():
        yield f"event: intent\ndata: {json.dumps({'intent': intent, 'confidence': round(confidence, 4), 'source': source})}\n\n"
        if hr_data:
            yield f"event: hrdata\ndata: {json.dumps(hr_data)}\n\n"
        for i in range(0, len(text), 20):
            chunk = text[i:i+20]
            yield f"event: chunk\ndata: {json.dumps({'text': chunk})}\n\n"
        yield f"event: done\ndata: {json.dumps({'text': text, 'detected_lang': detected_lang})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


# ══════════════════════════════════════════════════════════════════════════════
#  HEALTH
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/")
async def root():
    return {
        "status":  "ok",
        "version": "9.0",
        "model":   "Rasa NLU + Gemini + LangChain + Chroma RAG",
        "db":      "PostgreSQL",
        "chat_v2": "/api/chat/v2",
        "monitoring": "/api/monitoring/health",
    }


@app.get("/api/health")
async def health(conn=Depends(get_db)):
    await conn.fetchval("SELECT 1")
    return {"status": "healthy", "db": "connected"}


# ══════════════════════════════════════════════════════════════════════════════
#  MONITORING — System health, metrics, audit stats
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/api/monitoring/health")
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


@app.get("/api/monitoring/metrics")
async def monitoring_metrics(conn=Depends(get_db)):
    total_users = await conn.fetchval("SELECT COUNT(*) FROM employees WHERE is_active = TRUE")
    total_chats = await conn.fetchval("SELECT COUNT(*) FROM chat_history")
    total_audit = await conn.fetchval("SELECT COUNT(*) FROM rh_chat_audit")

    top_intents = await conn.fetch("""
        SELECT intent, COUNT(*) as cnt
        FROM chat_history
        GROUP BY intent ORDER BY cnt DESC LIMIT 10
    """)

    top_sources = await conn.fetch("""
        SELECT method, COUNT(*) as cnt
        FROM chat_history
        GROUP BY method ORDER BY cnt DESC LIMIT 10
    """)

    avg_confidence = await conn.fetchval("""
        SELECT ROUND(AVG(confidence)::numeric, 4) FROM chat_history
    """)

    return {
        "total_users": total_users,
        "total_chats": total_chats,
        "total_audit_entries": total_audit,
        "avg_confidence": float(avg_confidence) if avg_confidence else 0,
        "top_intents": [{"intent": r["intent"], "count": r["cnt"]} for r in top_intents],
        "top_sources": [{"source": r["method"], "count": r["cnt"]} for r in top_sources],
    }


@app.get("/api/monitoring/audit")
async def monitoring_audit(conn=Depends(get_db),
                          limit: int = Query(default=50, le=200),
                          role: Optional[str] = Query(default=None)):
    query = "SELECT * FROM rh_chat_audit"
    params = []
    if role:
        query += " WHERE role = $1"
        params.append(role)
    query += f" ORDER BY created_at DESC LIMIT ${len(params)+1}"
    params.append(limit)

    rows = await conn.fetch(query, *params)
    return [
        {k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in dict(r).items()}
        for r in rows
    ]


@app.get("/api/monitoring/rbac-test")
async def monitoring_rbac_test(user=Depends(get_current_user)):
    sc = build_security_context(user)
    return {
        "matricule": sc.matricule,
        "role": sc.role,
        "scope": sc.scope,
        "can_view_self": True,
        "can_view_team": sc.role in ("manager", "rh", "admin"),
        "can_view_all": sc.role in ("rh", "admin"),
        "can_edit_employees": sc.role in ("rh", "admin"),
        "can_edit_salary": sc.role in ("rh", "admin"),
        "can_audit": sc.role in ("rh", "admin"),
    }
