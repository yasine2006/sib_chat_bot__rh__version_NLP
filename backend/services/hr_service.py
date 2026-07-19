"""HR Services — DB queries + formatters for all HR intents."""
from datetime import date
from core.serialization import serialize


async def fetch_employee(conn, matricule: str) -> dict | None:
    row = await conn.fetchrow(
        "SELECT * FROM employees WHERE matricule = $1 AND is_active = TRUE", matricule
    )
    return dict(row) if row else None


async def fetch_hr_data(conn, matricule: str, intent: str) -> dict | None:
    if intent == "LEAVE":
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


async def fetch_hr_data_sc(conn, matricule: str, intent: str, sc) -> dict | None:
    target = matricule
    if sc.scope == "self":
        target = sc.matricule
    return await fetch_hr_data(conn, target, intent)


async def log_chat(conn, matricule, question, intent, confidence, method, response, lang, session_id):
    await conn.execute(
        """INSERT INTO chat_history
           (matricule, question, intent, confidence, method, response, lang, session_id)
           VALUES ($1,$2,$3,$4,$5,$6,$7,$8)""",
        matricule, question, intent, confidence, method, response, lang, session_id
    )


import re

def _redact_pii(text: str) -> str:
    text = re.sub(r'\b[\w.+-]+@[\w-]+\.[\w.-]+\b', '[EMAIL]', text)
    text = re.sub(r'\b0[5-7]\d{8}\b', '[PHONE]', text)
    text = re.sub(r'\b[A-Z]{1,2}\d{6,8}\b', '[CIN]', text)
    return text


async def log_chat_audit(conn, matricule, role, scope, question, intent,
                         confidence, source, response, lang, session_id):
    try:
        safe_q = _redact_pii(question)
        safe_r = _redact_pii(response)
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


def format_payroll(sal: dict) -> str:
    base = sal.get("base", 0)
    primes = sal.get("primes", [])
    total_primes = sum(p.get("montant", 0) for p in primes)
    total = base + total_primes
    lines = [f"**Salaire — {sal.get('matricule', '')}**", "", f"Base: **{base:,.0f} DH/mois**"]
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
        f"**Solde congé — {leaves.get('matricule', '')} ({leaves.get('annee', '')})**\n\n"
        f"Total annuel: **{total} jours**\n"
        f"Déjà pris: **{pris} jours**\n"
        f"Planifié: **{planifie} jours**\n"
        f"Restant: **{restant} jours**\n"
        f"Disponible (hors planifié): **{disponible} jours**"
    )


def format_leave_request() -> str:
    return (
        "**Demande de congé**\n\n"
        "Pour soumettre votre demande:\n"
        "1. Précisez le type (annuel / maladie / sans solde)\n"
        "2. Indiquez les dates souhaitées\n"
        "3. Justification si nécessaire\n\n"
        "La demande sera envoyée à votre manager pour validation."
    )


def format_contract(contract: dict) -> str:
    date_fin = contract.get("date_fin")
    sal_base = contract.get("salaire_base", 0) or 0
    return (
        f"**Contrat — {contract.get('matricule', '')}**\n\n"
        f"Type: **{contract.get('type', 'N/A')}**\n"
        f"Statut: **{contract.get('statut', 'N/A')}**\n"
        f"Département: {contract.get('departement', 'N/A')}\n"
        f"Date début: {contract.get('date_debut', 'N/A')}\n"
        f"Date fin: {date_fin if date_fin else 'CDI — pas de date de fin'}\n"
        f"Salaire base: {sal_base:,.0f} DH"
    )


def format_assignment(assignment: dict) -> str:
    return (
        f"**Affectation — {assignment.get('matricule', '')}**\n\n"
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
            f"**Logistique — {log.get('matricule', '')}**\n\n"
            f"Aucun véhicule attribué.\n"
            f"Téléphone pro: {log.get('telephone_pro', 'N/A')}"
        )
    return (
        f"**Logistique — {log.get('matricule', '')}**\n\n"
        f"Véhicule: **{vehicule}**\n"
        f"Immatriculation: {log.get('immatriculation', 'N/A')}\n"
        f"Permis expires: {log.get('permis_expiry', 'N/A')}\n"
        f"Visite technique: {log.get('visite_expiry', 'N/A')}\n"
        f"Carte carburant: {log.get('carte_carburant', 'N/A')}\n"
        f"Téléphone pro: {log.get('telephone_pro', 'N/A')}"
    )


def format_profile(emp: dict) -> str:
    return (
        f"**Profil — {emp.get('prenom', '')} {emp.get('nom', '')}**\n\n"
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
