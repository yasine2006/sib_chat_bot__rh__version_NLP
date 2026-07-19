"""AI Services — Gemini, Chroma RAG, Rasa NLU, language detection."""
import os
import re
import asyncio
import google.generativeai as genai
import httpx

RASA_URL = os.getenv("RASA_URL", "http://rasa:5005")
CHROMA_URL = os.getenv("CHROMA_URL", "http://chroma:8000")
GEMINI_KEY = os.getenv("GEMINI_KEY", "")

if GEMINI_KEY:
    genai.configure(api_key=GEMINI_KEY)


def detect_language(text: str) -> str:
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


LOCAL_FALLBACK = {
    "conge": "**Politique Congés SIB**\n\n"
             "• Droit annuel: **30 jours** de congé payé\n"
             "• Congé maladie: sur justificatif médical\n"
             "• Congé sans solde: sur demande exceptionnelle\n"
             "• Délai de demande: **48h minimum**\n"
             "• Validation: par le manager hiérarchique",
    "salaire": "**Information Salaire**\n\n"
               "• Versement: le **28** de chaque mois\n"
               "• Base + primes selon poste et affectation",
    "contrat": "**Information Contrat**\n\n"
               "• Types: CDI, CDD, Intérim",
    "affectation": "**Information Affectation**\n\n"
                    "• Missions terrain chez les clients SIB",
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
        "conge": ["congé", "conge", "congés", "vacances", "jour", "solde"],
        "salaire": ["salaire", "salary", "argent", "prime", "dh", "dwer"],
        "contrat": ["contrat", "contract", "cdi", "cdd"],
        "affectation": ["affectation", "mission", "client", "ville"],
    }
    for key, words in keywords.items():
        if any(w in msg for w in words):
            return LOCAL_FALLBACK[key]
    return LOCAL_FALLBACK["default"]


async def call_rasa_nlu(message: str) -> dict:
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(f"{RASA_URL}/model/parse", json={"text": message}, timeout=10.0)
            if resp.status_code != 200:
                return {"intent": {"name": "fallback", "confidence": 0.0}}
            return resp.json()
    except Exception:
        return {"intent": {"name": "fallback", "confidence": 0.0}}


async def call_rasa_chat(message: str, sender_id: str) -> list:
    try:
        async with httpx.AsyncClient() as client:
            resp = await client.post(f"{RASA_URL}/webhooks/rest/webhook",
                                     json={"sender": sender_id, "message": message}, timeout=10.0)
            if resp.status_code != 200:
                return [{"text": "Ma fhemtekch."}]
            return resp.json()
    except Exception:
        return [{"text": "Ma fhemtekch."}]


GEMINI_SYSTEM = """Nta assistant RH dyal shirkat SIB (Société Internationale de Banque).
Kan t-addi b darija maghribiya, fransawi, english, w 3arabi.
Kan jaweb 3la les questions HR: salaire, congés, contrats, affectations.
Ma 3ndekch l-ma3loumat 3la les salaries dial les employés — goul "chuf l-admin".
Jaweb b nass li t-kellmou bik b nafs l-lougha (darija → darija, fr → fr, en → en).
B sora w mukhtasara (max 3 juml)."""


async def call_gemini(message: str) -> str:
    if not GEMINI_KEY:
        return get_local_fallback(message)
    try:
        model = genai.GenerativeModel(model_name="gemini-2.0-flash", system_instruction=GEMINI_SYSTEM)
        loop = asyncio.get_event_loop()
        resp = await asyncio.wait_for(
            loop.run_in_executor(None, lambda: model.generate_content(message)), timeout=8.0
        )
        return resp.text or get_local_fallback(message)
    except Exception:
        return get_local_fallback(message)


async def chroma_query(text: str, n_results: int = 3) -> list[str]:
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(f"{CHROMA_URL}/api/v1/collections/hr_policies/query",
                                     json={"query_texts": [text], "n_results": n_results})
            if resp.status_code == 200:
                data = resp.json()
                docs = data.get("documents", [[]])[0]
                return docs if docs else []
    except Exception:
        pass
    return []


GEMINI_RAG_SYSTEM = """Nta assistant RH dyal SIB. Khassek t-jaweb 3la l-question b based 3la les documents li ghadi nt3tik.
Les documents hiya les politiques w procédures HR dial SIB.
Jaweb b nass li t-kellmou bik b nafs l-lougha. B sora, w direct. Ma t-fabricchi."""


async def rag_answer(question: str, context_docs: list[str]) -> str:
    if not GEMINI_KEY:
        return get_local_fallback(question)
    context = "\n\n---\n\n".join(context_docs) if context_docs else "Ma kaynch documents."
    prompt = f"Context:\n{context}\n\nQuestion: {question}\n\nJaweb:"
    try:
        model = genai.GenerativeModel(model_name="gemini-2.0-flash", system_instruction=GEMINI_RAG_SYSTEM)
        loop = asyncio.get_event_loop()
        resp = await asyncio.wait_for(
            loop.run_in_executor(None, lambda: model.generate_content(prompt)), timeout=8.0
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
