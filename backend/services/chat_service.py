"""Chat Service — Central routing logic for all chat messages.

Architecture (5 routes):
  User Message → Rasa NLU → Intent → Route:
    1. Operational intents → DB (RBAC filtered)
    2. Knowledge intents → Chroma RAG + Gemini
    3. Conversation intents → Gemini
    3b. NLU fallback → Gemini → Rasa → LangChain → Local
    4. Unknown → LangChain agent
"""
from nlp.langchain_pipeline import langchain_chat
from services.hr_service import (
    fetch_employee, fetch_hr_data, fetch_hr_data_sc,
    INTENT_FORMATTERS, INTENT_DB_MAP,
)
from core.serialization import serialize
from services.ai_service import (
    call_rasa_nlu, call_rasa_chat, call_gemini, get_rag_response,
)

GEMINI_INTENTS = {"small_talk", "greet"}
RAG_INTENTS = {"policy_question", "procedure", "faq"}


async def route_message(message: str, matricule: str, role: str, sc, conn, session_id: str) -> dict:
    nlu_result = await call_rasa_nlu(message)
    intent = nlu_result.get("intent", {}).get("name", "fallback")
    confidence = nlu_result.get("intent", {}).get("confidence", 0.0)

    hr_data = None
    text = ""
    source = "rasa"

    if intent in INTENT_FORMATTERS:
        db_intent = INTENT_DB_MAP.get(intent)
        if db_intent:
            hr_data_raw = await fetch_hr_data_sc(conn, matricule, db_intent, sc)
            hr_data = serialize(hr_data_raw)
        elif intent == "profile":
            emp = await fetch_employee(conn, sc.matricule if sc.scope == "self" else matricule)
            hr_data = serialize(emp)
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
        text = await get_rag_response(message)
        source = "rag+gemini"

    elif intent in GEMINI_INTENTS:
        text = await call_gemini(message)
        source = "gemini"

    elif intent == "nlu_fallback":
        text = await call_gemini(message)
        source = "gemini"
        if not text:
            rasa_chat = await call_rasa_chat(message, session_id)
            text = rasa_chat[0].get("text", "") if rasa_chat else ""
            source = "rasa-fallback"
        if not text:
            text = await langchain_chat(message, session_id)
            source = "langchain"
        if not text:
            text = "Ma fhemtekch. Jarrab b-kelma o7ra."
            source = "fallback-local"

    else:
        lc_response = await langchain_chat(message, session_id)
        if lc_response:
            text = lc_response
            source = "langchain"
        else:
            rasa_chat = await call_rasa_chat(message, session_id)
            text = rasa_chat[0].get("text", "Ma fhemtekch.") if rasa_chat else "Ma fhemtekch."
            source = "rasa-fallback"

    return {
        "text": text,
        "intent": intent,
        "confidence": round(confidence, 4),
        "source": source,
        "hrData": hr_data,
    }
