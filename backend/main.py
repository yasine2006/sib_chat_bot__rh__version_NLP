"""
main.py — FastAPI Backend SIB Chatbot RH v5.0
Base de données : PostgreSQL (asyncpg)
NLP             : TF-IDF + Decision Tree + Cosine + Contexte conversationnel
Auth            : JWT + bcrypt
"""

import uuid
import asyncio
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Depends, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import asyncpg

from core.database  import get_pool, close_pool, get_db
from core.security  import (
    verify_password, create_token, get_current_user, hash_password
)
from nlp.pipeline          import pipeline, reset_session
from nlp.response_generator import generate_response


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
    version="5.0",
    description="Chatbot RH intelligent — NLP from scratch + PostgreSQL",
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
#  HEALTH
# ══════════════════════════════════════════════════════════════════════════════

@app.get("/")
async def root():
    return {
        "status":  "ok",
        "version": "5.0",
        "model":   "TF-IDF + Decision Tree + Cosine + Contexte",
        "db":      "PostgreSQL",
    }


@app.get("/api/health")
async def health(conn=Depends(get_db)):
    await conn.fetchval("SELECT 1")
    return {"status": "healthy", "db": "connected"}
