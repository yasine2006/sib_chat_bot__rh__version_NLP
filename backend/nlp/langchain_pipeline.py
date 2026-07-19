"""
nlp/langchain_pipeline.py
LangChain integration: Prompt Templates + Memory + Retriever + Tools + Parser
Wraps Gemini with structured conversation management.
"""

import os
import json
import httpx
import asyncio
from typing import Optional

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain.memory import ConversationBufferWindowMemory
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.tools import tool
from langchain.agents import AgentExecutor, create_tool_calling_agent

CHROMA_URL = os.getenv("CHROMA_URL", "http://chroma:8000")
GEMINI_KEY = os.getenv("GEMINI_KEY", "")


# ══════════════════════════════════════════════════════════════════
#  TOOLS — HR functions exposed to the agent
# ══════════════════════════════════════════════════════════════════

@tool
def search_hr_policies(query: str) -> str:
    """Search SIB HR policies and procedures. Use this for questions about:
    leave rules, salary policies, contract types, internal regulations,
    company procedures, and general HR knowledge."""
    try:
        resp = httpx.post(
            f"{CHROMA_URL}/api/v1/collections/hr_policies/query",
            json={"query_texts": [query], "n_results": 3},
            timeout=10.0,
        )
        if resp.status_code == 200:
            docs = resp.json().get("documents", [[]])[0]
            if docs:
                return "\n\n---\n\n".join(docs)
    except Exception:
        pass
    return "Ma kaynch documents HR available."


@tool
def get_employee_profile(matricule: str) -> str:
    """Get employee profile info. Always use this when asked about
    who someone is, their role, department, or contact info."""
    return f"Profile data for {matricule} is available in the database. Please refer to the DB route for structured data."


@tool
def explain_leave_policy() -> str:
    """Explain SIB leave policy in detail. Covers annual leave (30 days),
    sick leave (90 days), unpaid leave, maternity leave, and procedures."""
    return """Politique Congés SIB:
- Droit annuel: 30 jours de congé payé
- Congé maladie: 90 jours/an sur justificatif (3j à 100%, puis 60%)
- Congé sans solde: max 30 jours/an, sur demande exceptionnelle
- Congé maternité: 14 semaines payées à 100%
- Délai de demande: 48h minimum
- Validation: par le manager hiérarchique
- Télétravail: 2 jours/semaine avec accord manager"""


@tool
def explain_salary_policy() -> str:
    """Explain SIB salary policy. Covers payment date, components, and primes."""
    return """Politique Salaire SIB:
- Versement: le 28 de chaque mois
- Composantes: salaire de base + primes
- Primes selon poste: terrain, performance, indemnité transport
- Réévaluation annuelle des primes
- Bulletin de paie disponible sur le portail RH"""


@tool
def explain_intern_regulations() -> str:
    """Explain SIB internal regulations. Covers work hours, dress code, telework."""
    return """Règlement Intérieur SIB:
- Horaires: 8h30-17h30 du lundi au vendredi
- Pause déjeuner: 12h00-13h00
- Retard toléré: 15 minutes (au-delà = déduction)
- Télétravail: 2 jours/semaine avec accord manager
- Code vestimentaire: tenue professionnelle"""


# ══════════════════════════════════════════════════════════════════
#  TOOLS LIST
# ══════════════════════════════════════════════════════════════════

HR_TOOLS = [
    search_hr_policies,
    get_employee_profile,
    explain_leave_policy,
    explain_salary_policy,
    explain_intern_regulations,
]


# ══════════════════════════════════════════════════════════════════
#  PROMPT TEMPLATE
# ══════════════════════════════════════════════════════════════════

SYSTEM_PROMPT = """Nta assistant RH intelligent dyal SIB (Société Internationale de Banque).

KAT-KHDM b Darija maghribiya, fransawi, english, w 3arabi — jaweb b nafs l-lougha dial l-user.

LI 3ANDAK:
- Les politiques HR dial SIB (congés, salaire, contrat, règlement)
- Les procedures internes
- Les informations sur l'organisation

LI MA 3ANDAKCH:
- Les salaires具体 dial les employés mch les tiens → goul "chuf l-admin"
- Les décisions managériales → goul "chuf m3a l-manager"

REGLES:
1. Jaweb b sora w mukhtasara (max 5 juml)
2. Ma t-fabricchi 7ta 7aja
3. Ila ma 3andekch l-info → goul "ma 3andech l-info hadi, chuf l-admin"
4. Dir l-user feel comfortable welcome
5. Ila chkek f-chi 7aja → jaweb b "chuf l-admin"

TOOLS: Ila l-user sa2el 3la politique → kheddem l-tools bach t-9ra les documents HR."""

HUMAN_PROMPT = "{input}"

PROMPT = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_PROMPT),
    MessagesPlaceholder(variable_name="chat_history"),
    ("human", HUMAN_PROMPT),
    MessagesPlaceholder(variable_name="agent_scratchpad"),
])


# ══════════════════════════════════════════════════════════════════
#  MEMORY — per-session conversation memory
# ══════════════════════════════════════════════════════════════════

class ConversationMemory:
    """In-memory conversation store with sliding window."""

    def __init__(self, window_size: int = 10):
        self.window_size = window_size
        self.sessions: dict[str, list] = {}

    def get_history(self, session_id: str) -> list:
        return self.sessions.get(session_id, [])

    def add(self, session_id: str, human_msg: str, ai_msg: str):
        if session_id not in self.sessions:
            self.sessions[session_id] = []
        history = self.sessions[session_id]
        history.append(HumanMessage(content=human_msg))
        history.append(AIMessage(content=ai_msg))
        if len(history) > self.window_size * 2:
            self.sessions[session_id] = history[-(self.window_size * 2):]

    def clear(self, session_id: str):
        self.sessions.pop(session_id, None)


_memory_store = ConversationMemory(window_size=10)


# ══════════════════════════════════════════════════════════════════
#  LOCAL FALLBACK — when Gemini is down (429 quota)
# ══════════════════════════════════════════════════════════════════

LOCAL_LC_FALLBACK = {
    "default": (
        "Ana assistant RH dyal SIB.\n\n"
        "N-t-t-3awnek f:\n"
        "• 📅 Congés (solde, demande)\n"
        "• 💰 Salaire\n"
        "• 📄 Contrat\n"
        "• 📍 Affectation\n"
        "• 🚗 Véhicule\n"
        "• 📋 Règlement intérieur\n\n"
        "Posez votre question!"
    ),
    "greeting": (
        "Labas alhamdulillah! 👋\n\n"
        "Ana assistant RH dyal SIB.\n\n"
        "N-t-t-3awnek f:\n"
        "• 📅 Congés (solde, demande)\n"
        "• 💰 Salaire\n"
        "• 📄 Contrat\n"
        "• 📍 Affectation\n"
        "• 🚗 Véhicule\n"
        "• 📋 Règlement intérieur\n\n"
        "Posez votre question!"
    ),
    "profile": (
        "Pour consulter votre profil, posez-moi une question sur votre profil "
        "ou utilisez le bouton 👤 Profil ci-dessous.\n\n"
        "Je peux aussi vous renseigner sur:\n"
        "• 💰 Salaire\n"
        "• 📅 Congés\n"
        "• 📄 Contrat\n"
        "• 📍 Affectation\n"
        "• 🚗 Véhicule"
    ),
    "salary": (
        "Pour connaître votre salaire, tapez:\n"
        "**« Chhal salaire dyali »**\n\n"
        "Je vérifierai dans la base de données et vous donnerai "
        "vos informations salariales détaillées."
    ),
    "leave": (
        "Pour vérifier votre solde congés, tapez:\n"
        "• **« Chhal men congé 3ndi »**\n"
        "• **« Solde congé »**\n\n"
        "Pour faire une demande:\n"
        "• **« Bghit nehder »**\n\n"
        "Droit annuel: **30 jours** de congé payé."
    ),
    "contract": (
        "Pour consulter votre contrat, tapez:\n"
        "**« Contrat dyali »**\n\n"
        "Je vous montrerai le type, la durée et le statut de votre contrat."
    ),
    "assignment": (
        "Pour voir votre affectation, tapez:\n"
        "**« Wach ana m3awed f chi blasa »**\n\n"
        "Je vous montrerai le client, la ville et les dates de mission."
    ),
    "logistics": (
        "Pour votre véhicule de service, tapez:\n"
        "**« Wiri9a dyali »**\n\n"
        "Je vérifierai la plaque, le permis et la visite technique."
    ),
    "teletravail": (
        "**Politique Télétravail SIB**\n\n"
        "• Télétravail possible: **2 jours/semaine**\n"
        "• Condition: accord du manager hiérarchique\n"
        "• Demande: formulaire en ligne via portail RH\n"
        "• Durée: renouvelable par période de 3 mois\n"
        "• Horaires: flexibles avec pointages"
    ),
    "retard": (
        "**Règlement — Retards SIB**\n\n"
        "• Retard toléré: **15 minutes**\n"
        "• Au-delà: déduction sur le salaire\n"
        "• Fréquent: entretien avec le manager\n"
        "• Horaires: 8h30-17h30"
    ),
    "formation": (
        "**Politique Formation SIB**\n\n"
        "• Formation annuelle obligatoire\n"
        "• Budget formation par employé\n"
        "• Formations internes et externes\n"
        "• Certifications prises en charge\n"
        "• Demande via manager → RH"
    ),
    "promotion": (
        "**Politique Promotion SIB**\n\n"
        "• Évaluation annuelle de performance\n"
        "• Commission des promotions\n"
        "• Critères: ancienneté, résultats, compétences\n"
        "• Processus: évaluation → sélection → notification"
    ),
    "employe_droits": (
        "**Droits de l'employé SIB**\n\n"
        "• Droit au congé annuel (30 jours)\n"
        "• Droit à la formation\n"
        "• Droit à la confidentialité des données\n"
        "• Droit de représentation syndicale\n"
        "• Protection contre le harcèlement"
    ),
}

LC_KEYWORDS = {
    "teletravail": ["teletravail", "télétravail", "travail à domicile", "remote", "home", "men-dar", "men dar", "mel dar", "mel-dar"],
    "retard": ["retard", "retards", "pointage", "horaires", "orari", "oraire"],
    "formation": ["formation", "training", "apprendre", "cours", "cursus", "certification"],
    "promotion": ["promotion", "avancement", "évolution", "takwin", "progression"],
    "employe_droits": ["droits", "droit", "employé", "rights", "7ou9o9", "7uqo9", "7oqo9"],
    "greeting": [
        "labas", "ahlan", "ahleen", "ki dyer", "kidayr", "kif dayr", "kifach", "ca va",
        "salut", "bonjour", "bonsoir", "salam", "3lik", "lahyatk", "barakallahoufik",
        "kif 7alak", "kif 7alik", "wesh labas", "wach labas", "l7amdolillah",
        "marhba", "marhaban", "ahlan wa sahlan",
    ],
    "profile": [
        "chkon ana", "chmn project", "mon profil", "profil", "ma3loumati", "ma3loumat",
        "info", "coordonnée", "moi", "ana", "wach 3ndi", "wach andi", "ession",
        "mon poste", "departement", "département", "matricule", "email dyali",
    ],
    "salary": [
        "salaire", "droit", "ddwer", "dwer", "kherouj", "khroj", "prime", "primes",
        "montant", "paye", "paie", "virement", "39da", "a9da", "khedma",
        "combien", "chhal", "kam", "sra", "flous", "flus",
    ],
    "leave": [
        "congé", "conges", "congés", "vacances", "7etta", "7eta", "ijaza",
        "a9al", "sala", "reste", "solde", "days",
    ],
    "contract": [
        "contrat", "cdi", "cdd", "3a9d", "a9d", "moa9id", "date fin",
        "date début", "durée", "statut",
    ],
    "assignment": [
        "affectation", "affecté", "affecte", "poste", "lieu", "b3d",
        "mission", "client", "ville",
    ],
    "logistics": [
        "véhicule", "voiture", "wiri9a", "wari9a", "immatriculation",
        "permis", "carburant", "visite", "sbi9", "tomobil",
    ],
}


def get_local_lc_fallback(message: str) -> str:
    """Local fallback when Gemini quota exceeded."""
    msg = message.lower()
    for key, words in LC_KEYWORDS.items():
        if any(w in msg for w in words):
            return LOCAL_LC_FALLBACK[key]
    return LOCAL_LC_FALLBACK["default"]


# ══════════════════════════════════════════════════════════════════
#  LANGCHAIN AGENT — Gemini + Tools + Memory
# ══════════════════════════════════════════════════════════════════

def get_llm():
    """Create Gemini LLM via LangChain."""
    if not GEMINI_KEY:
        return None
    return ChatGoogleGenerativeAI(
        model="gemini-2.0-flash",
        google_api_key=GEMINI_KEY,
        temperature=0.7,
        max_output_tokens=512,
        timeout=8,
    )


def create_agent():
    """Create LangChain agent with tools."""
    llm = get_llm()
    if not llm:
        return None

    agent = create_tool_calling_agent(llm, HR_TOOLS, PROMPT)
    return AgentExecutor(
        agent=agent,
        tools=HR_TOOLS,
        verbose=False,
        handle_parsing_errors=True,
        max_iterations=3,
        return_intermediate_steps=False,
    )


# ══════════════════════════════════════════════════════════════════
#  PUBLIC API
# ══════════════════════════════════════════════════════════════════

_agent_executor = None


def _get_agent():
    global _agent_executor
    if _agent_executor is None:
        _agent_executor = create_agent()
    return _agent_executor


async def langchain_chat(message: str, session_id: str = "default") -> str:
    """
    Main entry point: send message, get response.
    Uses LangChain agent with tools + memory.
    Falls back to local responses when Gemini is down.
    """
    agent = _get_agent()
    if not agent:
        return get_local_lc_fallback(message)

    history = _memory_store.get_history(session_id)

    try:
        loop = asyncio.get_event_loop()
        result = await asyncio.wait_for(
            loop.run_in_executor(
                None,
                lambda: agent.invoke({
                    "input": message,
                    "chat_history": history,
                }),
            ),
            timeout=15.0,
        )
        response = result.get("output", "")
        if response:
            _memory_store.add(session_id, message, response)
        return response
    except asyncio.TimeoutError:
        return get_local_lc_fallback(message)
    except Exception as e:
        return get_local_lc_fallback(message)


def clear_session(session_id: str):
    """Clear conversation memory for a session."""
    _memory_store.clear(session_id)
    global _agent_executor
    _agent_executor = None
