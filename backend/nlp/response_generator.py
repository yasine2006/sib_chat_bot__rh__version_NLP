"""
nlp/response_generator.py
Générateur de réponses naturelles trilingue (FR / AR / Darija)
basé sur l'intent NLP + les données HR de la base PostgreSQL
"""

import random
from datetime import date

# ── Helper ─────────────────────────────────────────────────────────────────
def pick(lst: list) -> str:
    return random.choice(lst)


def fmt_date(d) -> str:
    """Format date → string lisible."""
    if d is None:
        return "—"
    if isinstance(d, date):
        return d.strftime("%d/%m/%Y")
    return str(d)


# ══════════════════════════════════════════════════════════════════════════════
#  GÉNÉRATEUR PRINCIPAL
# ══════════════════════════════════════════════════════════════════════════════

def generate_response(emp: dict, intent: str, data: dict | None, lang: str) -> str:
    p = emp.get("prenom", "")
    ar = lang == "ar"
    dz = lang == "dz"  # darija

    # ── LEAVE ──────────────────────────────────────────────────────────────
    if intent == "LEAVE":
        if not data:
            return pick([
                f"Désolé {p}, je n'ai pas trouvé vos données de congés.",
                f"{p}, aucune donnée de congés n'est disponible pour l'instant.",
            ]) if not ar else f"عذراً {p}، لا توجد بيانات إجازات."

        t, pris, plan = data["total"], data["pris"], data["planifie"]
        dispo = t - pris - plan
        annee = data.get("annee", date.today().year)

        if ar:
            return pick([
                f"{p}، رصيد إجازاتك لسنة {annee}: {t} يوماً — أخذت {pris}، خططت {plan}، يتبقى لك {dispo} يوماً متاحاً.",
                f"لديك {dispo} يوم إجازة متاح يا {p} من أصل {t} يوم مستحق هذه السنة.",
            ])
        if dz:
            return f"{p}، 3ndak {dispo} yom 3otla f {annee} (men {t} yom, khdit {pris}, planifiti {plan})."
        return pick([
            f"{p}, votre solde congés {annee} : **{t} jours** acquis — {pris} pris, {plan} planifiés — il vous reste **{dispo} jours disponibles**.",
            f"Bilan congés {annee} pour {p} : {dispo} jours disponibles sur {t} acquis ({pris} pris + {plan} planifiés).",
        ])

    # ── SALARY ─────────────────────────────────────────────────────────────
    if intent == "SALARY":
        if not data:
            return f"{'لا توجد بيانات راتب.' if ar else f'Données de salaire introuvables pour {p}.'}"

        base   = data["base"]
        primes = data.get("primes", [])
        total  = base + sum(pr["montant"] for pr in primes)
        jour   = data["jour_versement"]
        last   = fmt_date(data.get("dernier_versement"))

        prime_str_fr = ", ".join(f"{pr['libelle']}: {pr['montant']:,.0f} MAD" for pr in primes)
        prime_str_ar = "، ".join(f"{pr['libelle']}: {pr['montant']:,.0f} درهم" for pr in primes)

        if ar:
            return pick([
                f"{p}، راتبك الأساسي {base:,.0f} درهم{' + علاوات (' + prime_str_ar + ')' if primes else ''}. الإجمالي {total:,.0f} درهم، يُصرف يوم {jour} من كل شهر.",
                f"آخر تحويل كان {last} بمبلغ {total:,.0f} درهم يا {p}.",
            ])
        return pick([
            f"{p}, salaire de base **{base:,.0f} MAD**{(', primes : ' + prime_str_fr) if primes else ''}. Total brut : **{total:,.0f} MAD**, versé le {jour} de chaque mois.",
            f"{p}, dernier virement le {last} — montant total : **{total:,.0f} MAD** (base {base:,.0f} + primes {total-base:,.0f} MAD).",
        ])

    # ── ASSIGNMENT ─────────────────────────────────────────────────────────
    if intent == "ASSIGNMENT":
        if not data:
            return f"{'لا توجد مهمة مسجلة.' if ar else f'Aucune affectation trouvée pour {p}.'}"
        code  = data["code"]
        client = data["client"]
        ville  = data["ville"] or "—"
        debut  = fmt_date(data["date_debut"])
        fin    = fmt_date(data.get("date_fin")) if data.get("date_fin") else ("غير محدد" if ar else "en cours")
        statut = data.get("statut", "")

        if ar:
            return pick([
                f"{p}، مهمتك الحالية: {code} لدى {client} بـ{ville}، من {debut} إلى {fin}.",
                f"أنت معين في {ville} مع {client} (مهمة {code}) يا {p}.",
            ])
        return pick([
            f"{p}, mission actuelle : **{code}** chez **{client}** à **{ville}** — du {debut} au {fin}.",
            f"{p}, vous êtes affecté à {ville} chez {client} — mission {code} ({statut}).",
        ])

    # ── CONTRACT ───────────────────────────────────────────────────────────
    if intent == "CONTRACT":
        if not data:
            return f"{'لا توجد بيانات عقد.' if ar else f'Contrat introuvable pour {p}.'}"
        typ    = data["type"]
        debut  = fmt_date(data["date_debut"])
        fin    = fmt_date(data.get("date_fin")) if data.get("date_fin") else ("غير محدد المدة" if ar else "indéterminée")
        dept   = data.get("departement", "—")
        statut = data.get("statut", "—")

        if ar:
            return f"{p}، عقدك {typ} (منذ {debut}، النهاية: {fin})، قسم {dept}، الحالة: {statut}."
        return pick([
            f"{p}, contrat **{typ}** depuis le {debut} (fin : {fin}) — département {dept}, statut : **{statut}**.",
            f"{p} est en {typ} depuis le {debut}, rattaché au département {dept}.",
        ])

    # ── LOGISTICS ──────────────────────────────────────────────────────────
    if intent == "LOGISTICS":
        if not data or not data.get("vehicule"):
            return f"{'لا يوجد مركبة مخصصة لك يا ' + p if ar else f'{p}, aucun véhicule de fonction ne vous est attribué.'}"
        v  = data["vehicule"]
        pl = data.get("immatriculation", "—")
        pe = fmt_date(data.get("permis_expiry"))
        ve = fmt_date(data.get("visite_expiry"))
        cc = data.get("carte_carburant", "")
        tp = data.get("telephone_pro", "")

        if ar:
            return f"{p}، سيارتك: {v} ({pl}). رخصة القيادة تنتهي {pe}، المعاينة التقنية: {ve}."
        extras = []
        if cc: extras.append(f"carte carburant : {cc}")
        if tp: extras.append(f"tél. pro : {tp}")
        extra_str = " — " + ", ".join(extras) if extras else ""
        return f"{p}, véhicule de fonction : **{v}** ({pl}). Permis expire le {pe}, visite technique le {ve}{extra_str}."

    # ── PROFILE ────────────────────────────────────────────────────────────
    if intent == "PROFILE":
        poste = emp.get("poste", "—")
        dept  = emp.get("departement", "—")
        email = emp.get("email", "—")
        tel   = emp.get("telephone", "—")
        mat   = emp.get("matricule", "—")

        if ar:
            return f"{p}، رقمك الوظيفي: {mat}، منصبك: {poste}، قسمك: {dept}، البريد: {email}."
        return f"{p} — Matricule : **{mat}** | Poste : {poste} | Département : {dept} | Email : {email} | Tél : {tel}."

    # ── GENERAL ────────────────────────────────────────────────────────────
    if ar:
        return pick([
            f"مرحباً {p}! يمكنني مساعدتك في: 📅 إجازاتك، 💰 راتبك، 📍 مهمتك، 📄 عقدك، 🚗 سيارتك، أو 👤 ملفك الشخصي.",
            f"أهلاً {p}، كيف يمكنني مساعدتك؟ اسألني عن إجازاتك أو راتبك أو مهمتك.",
        ])
    return pick([
        f"Bonjour {p} ! Je peux vous renseigner sur : 📅 vos congés, 💰 votre salaire, 📍 votre affectation, 📄 votre contrat, 🚗 votre véhicule, ou 👤 votre profil.",
        f"Bonjour {p} ! Que souhaitez-vous savoir ? Congés, salaire, affectation, contrat ou véhicule — je suis là !",
    ])
