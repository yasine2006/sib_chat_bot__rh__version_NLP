"""
embedding-service/consumer.py
Kafka consumer that listens to PostgreSQL CDC events and upserts into Chroma.
Uses Chroma HTTP REST API directly (no chromadb Python package).
"""

import os
import json
import time
import logging
import requests
from kafka import KafkaConsumer

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger("embedding")

KAFKA_BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "kafka:9092")
CHROMA_URL = os.getenv("CHROMA_URL", "http://chroma:8000")
DB_HOST = os.getenv("DB_HOST", "postgres")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "sib_rh")
DB_USER = os.getenv("DB_USER", "sib_user")
DB_PASSWORD = os.getenv("DB_PASSWORD", "sib_password")

POLICIES_TOPIC = "sib_rh.policies"
HR_KNOWLEDGE_TOPIC = "sib_rh.hr_knowledge"

POLICY_DOCS = [
    {
        "id": "policy_conge_annuel",
        "text": "Politique Congé Annuel SIB: Chaque employé a droit à 30 jours de congé annuel payé. Les congés doivent être demandés au moins 48 heures à l'avance. La validation se fait par le manager hiérarchique. Le solde de congé est calculé au prorata de la date d'embauche pour la première année.",
        "metadata": {"category": "conge", "type": "policy", "lang": "fr", "visibility": "public"}
    },
    {
        "id": "policy_conge_maladie",
        "text": "Politique Congé Maladie SIB: Le congé maladie est accordé sur présentation d'un justificatif médical. La durée maximale est de 90 jours par an. Les 3 premiers jours sont payés à 100%, les jours suivants à 60%. Tout congé maladie sans justificatif est considéré comme absent.",
        "metadata": {"category": "conge", "type": "policy", "lang": "fr", "visibility": "public"}
    },
    {
        "id": "policy_remuneration",
        "text": "Politique Rémunération SIB: Le salaire est versé le 28 de chaque mois. Il comprend un salaire de base plus des primes selon le poste (prime terrain, prime performance, indemnité transport). Les primes sont réévaluées annuellement. Le bulletin de paie est disponible sur le portail RH.",
        "metadata": {"category": "salaire", "type": "policy", "lang": "fr", "visibility": "public"}
    },
    {
        "id": "policy_reglement_interieur",
        "text": "Règlement Intérieur SIB: Horaires de travail: 8h30-17h30 du lundi au vendredi. Pause déjeuner: 12h00-13h00. Retard toléré: 15 minutes, au-delà déduction sur le salaire. Télétravail: possible 2 jours par semaine avec accord du manager. Code vestimentaire: tenue professionnelle.",
        "metadata": {"category": "reglement", "type": "policy", "lang": "fr", "visibility": "public"}
    },
    {
        "id": "policy_conge_sans_solde",
        "text": "Politique Congé Sans Solde SIB: Le congé sans solde peut être accordé pour des raisons personnelles exceptionnelles. Durée maximale: 30 jours par an. Demande écrite avec justification. Validation par la direction RH. L'ancienneté est maintenue mais le salaire n'est pas versé.",
        "metadata": {"category": "conge", "type": "policy", "lang": "fr", "visibility": "public"}
    },
    {
        "id": "policy_conge_maternite",
        "text": "Politique Congé Maternité SIB: Durée: 14 semaines payées à 100%. Prolongation possible de 2 semaines en cas de complications médicales. Congé paternité: 3 jours payés. Demande avec certificat médical. Le retour est garanti au même poste.",
        "metadata": {"category": "conge", "type": "policy", "lang": "fr", "visibility": "public"}
    },
]


def ensure_chroma_collection():
    """Create hr_policies collection if it doesn't exist."""
    try:
        resp = requests.get(f"{CHROMA_URL}/api/v1/collections/hr_policies", timeout=5)
        if resp.status_code == 200:
            log.info("Collection hr_policies already exists")
            return
    except Exception:
        pass

    try:
        resp = requests.post(f"{CHROMA_URL}/api/v1/collections", json={
            "name": "hr_policies",
            "get_or_create": True,
        }, timeout=10)
        log.info(f"Created/verified collection hr_policies: {resp.status_code}")
    except Exception as e:
        log.error(f"Failed to create collection: {e}")


def upsert_to_chroma(doc_id: str, text: str, metadata: dict):
    """Upsert a document into Chroma via HTTP API."""
    try:
        resp = requests.post(
            f"{CHROMA_URL}/api/v1/collections/hr_policies/upsert",
            json={
                "ids": [doc_id],
                "documents": [text],
                "metadatas": [metadata],
            },
            timeout=10,
        )
        if resp.status_code == 200:
            log.info(f"Upserted {doc_id} into Chroma")
        else:
            log.warning(f"Chroma upsert returned {resp.status_code}: {resp.text[:200]}")
    except Exception as e:
        log.error(f"Failed to upsert {doc_id}: {e}")


def backfill_policies():
    """Initial backfill: embed all policy documents."""
    log.info("Starting policy backfill...")
    for doc in POLICY_DOCS:
        upsert_to_chroma(doc["id"], doc["text"], doc["metadata"])
    log.info(f"Backfill complete: {len(POLICY_DOCS)} documents")


def handle_cdc_event(event_value: dict):
    """Handle a CDC event from Kafka and upsert to Chroma."""
    try:
        payload = event_value.get("payload", {})
        before = payload.get("before")
        after = payload.get("after")
        op = payload.get("op")

        if op == "d":
            log.info(f"DELETE event - not embedding deleted rows")
            return

        if not after:
            return

        table = event_value.get("source", {}).get("table", "")
        pk = after.get("id", after.get("matricule", "unknown"))

        doc_id = f"{table}:{pk}"
        text = json.dumps(after, default=str, ensure_ascii=False)
        metadata = {
            "source_table": table,
            "source_pk": str(pk),
            "visibility": "public",
            "type": "knowledge",
        }

        upsert_to_chroma(doc_id, text, metadata)

    except Exception as e:
        log.error(f"Error processing CDC event: {e}")


def start_consumer():
    """Start Kafka consumer for CDC events."""
    log.info(f"Connecting to Kafka at {KAFKA_BOOTSTRAP}...")

    try:
        consumer = KafkaConsumer(
            HR_KNOWLEDGE_TOPIC,
            bootstrap_servers=KAFKA_BOOTSTRAP,
            group_id="embedding-service",
            auto_offset_reset="earliest",
            value_deserializer=lambda m: json.loads(m.decode("utf-8")),
            consumer_timeout_ms=5000,
        )
        log.info(f"Connected to Kafka, listening on {HR_KNOWLEDGE_TOPIC}")
    except Exception as e:
        log.error(f"Failed to connect to Kafka: {e}")
        return

    for message in consumer:
        try:
            handle_cdc_event(message.value)
        except Exception as e:
            log.error(f"Error processing message: {e}")

    consumer.close()


if __name__ == "__main__":
    log.info("Embedding Service starting...")
    ensure_chroma_collection()
    backfill_policies()

    log.info("Starting Kafka consumer loop...")
    while True:
        try:
            start_consumer()
        except Exception as e:
            log.error(f"Consumer error, restarting in 10s: {e}")
            time.sleep(10)
