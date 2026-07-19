"""
main.py — FastAPI Backend SIB Chatbot RH v10.0
Architecture: Routers + Services (clean separation of concerns)

Structure:
  backend/
  ├── main.py                  ← YOU ARE HERE (app setup + router includes)
  ├── core/
  │   ├── security.py          JWT + bcrypt
  │   ├── database.py          asyncpg pool
  │   ├── models.py            Pydantic schemas
  │   └── serialization.py     JSON-safe serialization
  ├── services/
  │   ├── chat_service.py      5-route chat routing logic
  │   ├── hr_service.py        DB queries + formatters + RBAC
  │   └── ai_service.py        Gemini, Chroma RAG, Rasa NLU
  ├── routers/
  │   ├── auth.py              Login, /me
  │   ├── chat.py              /api/chat, /api/chat/v2, /api/chat/v2/stream
  │   ├── employees.py         CRUD for all HR entities
  │   └── monitoring.py        Health, metrics, audit, RBAC test
  ├── nlp/                     TF-IDF + Decision Tree + LangChain
  └── security_context.py      RBAC SecurityContext
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core.database import get_pool, close_pool

# ── App Lifespan ────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI):
    print("🚀  SIB Chatbot RH v10.0 — Démarrage...")
    await get_pool()
    yield
    await close_pool()
    print("👋  Arrêt propre.")


# ── App Setup ───────────────────────────────────────────────────
app = FastAPI(
    title="SIB Chatbot RH",
    version="10.0",
    description="Chatbot RH intelligent — Rasa NLU + Gemini + LangChain + Chroma RAG",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Include Routers ─────────────────────────────────────────────
from routers.auth import router as auth_router
from routers.chat import router as chat_router
from routers.employees import router as employees_router
from routers.monitoring import router as monitoring_router

app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(employees_router)
app.include_router(monitoring_router)
