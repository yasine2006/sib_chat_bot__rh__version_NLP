"""
app.py — FastAPI app for LangChain RAG service
Provides RAG API endpoints
"""

import os
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional

from rag_chain import rag_chain

app = FastAPI(title="SIB Chatbot RAG Service", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class RAGRequest(BaseModel):
    question: str
    employee_id: str
    role: str = "employee"
    lang: str = "fr"


class RAGResponse(BaseModel):
    text: str
    source: str
    confidence: float
    documents: list


@app.on_event("startup")
async def startup():
    rag_chain.initialize()


@app.post("/api/rag/query", response_model=RAGResponse)
async def rag_query(body: RAGRequest):
    """Y-dir RAG query m3a security context."""
    from security_context import SecurityContext, Scope

    # Build SecurityContext
    ctx = SecurityContext(
        matricule=body.employee_id,
        role=body.role,
        scope=Scope.SELF  # Default
    )

    result = rag_chain.query(
        question=body.question,
        ctx=ctx,
        lang=body.lang
    )

    return RAGResponse(
        text=result.text,
        source=result.source,
        confidence=result.confidence,
        documents=result.documents
    )


@app.get("/api/rag/health")
async def health():
    return {"status": "healthy", "service": "rag"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
