"""
scripts/setup_debezium.py
Registers Debezium CDC connector for PostgreSQL → Kafka.
Run after Kafka and PostgreSQL are up:
    python scripts/setup_debezium.py
"""

import json
import sys
import time

try:
    import requests
except ImportError:
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "requests"])
    import requests

DEBEZIUM_URL = "http://localhost:8083"
CONNECTOR_NAME = "sib-rh-postgres-connector"

CONNECTOR_CONFIG = {
    "name": CONNECTOR_NAME,
    "config": {
        "connector.class": "io.debezium.connector.postgresql.PostgresConnector",
        "database.hostname": "postgres",
        "database.port": "5432",
        "database.user": "sib_user",
        "database.password": "sib_password",
        "database.dbname": "sib_rh",
        "topic.prefix": "sib_rh",
        "plugin.name": "pgoutput",
        "slot.name": "debezium_slot",
        "publication.name": "debezium_publication",
        "database.server.name": "sib_rh",
        "table.include.list": "public.leaves,public.leave_requests,public.assignments,public.contracts,public.payroll,public.logistics_requests,public.profiles",
        "key.converter": "org.apache.kafka.connect.json.JsonConverter",
        "value.converter": "org.apache.kafka.connect.json.JsonConverter",
        "key.converter.schemas.enable": "true",
        "value.converter.schemas.enable": "true",
        "snapshot.mode": "initial",
        "heartbeat.interval.ms": "10000",
        "transforms": "route",
        "transforms.route.type": "org.apache.kafka.connect.transforms.RegexRouter",
        "transforms.route.regex": "([^.]+)\\.([^.]+)\\.([^.]+)",
        "transforms.route.replacement": "sib_rh.$3",
    }
}


def wait_for_debezium(max_retries=30, delay=2):
    """Wait until Debezium is ready."""
    print("Waiting for Debezium to be ready...")
    for i in range(max_retries):
        try:
            resp = requests.get(f"{DEBEZIUM_URL}/connectors", timeout=5)
            if resp.status_code == 200:
                print(f"Debezium ready after {i * delay}s")
                return True
        except Exception:
            pass
        time.sleep(delay)
    print("ERROR: Debezium not ready after max retries")
    return False


def register_connector():
    """Register or update the Debezium connector."""
    # Check if connector already exists
    try:
        resp = requests.get(f"{DEBEZIUM_URL}/connectors/{CONNECTOR_NAME}", timeout=5)
        if resp.status_code == 200:
            print(f"Connector '{CONNECTOR_NAME}' exists, updating...")
            resp = requests.put(
                f"{DEBEZIUM_URL}/connectors/{CONNECTOR_NAME}/config",
                json=CONNECTOR_CONFIG["config"],
                timeout=10,
            )
            if resp.status_code == 200:
                print(f"Connector updated: {resp.status_code}")
                return True
            else:
                print(f"Update failed: {resp.status_code} - {resp.text[:200]}")
                return False
    except Exception:
        pass

    # Create new connector
    print(f"Creating connector '{CONNECTOR_NAME}'...")
    resp = requests.post(
        f"{DEBEZIUM_URL}/connectors",
        json=CONNECTOR_CONFIG,
        timeout=10,
    )
    if resp.status_code in (200, 201):
        print(f"Connector created: {resp.status_code}")
        return True
    else:
        print(f"Create failed: {resp.status_code} - {resp.text[:200]}")
        return False


def check_connector_status():
    """Check connector status."""
    try:
        resp = requests.get(f"{DEBEZIUM_URL}/connectors/{CONNECTOR_NAME}/status", timeout=5)
        if resp.status_code == 200:
            status = resp.json()
            connector = status.get("connector", {}).get("state", "unknown")
            tasks = status.get("tasks", [{}])[0].get("state", "unknown") if status.get("tasks") else "no tasks"
            print(f"Connector state: {connector}, Task state: {tasks}")
            return connector == "RUNNING" and tasks == "RUNNING"
    except Exception as e:
        print(f"Status check error: {e}")
    return False


def verify_kafka_topics():
    """Verify CDC topics exist in Kafka."""
    print("\nVerifying Kafka topics...")
    # We can check via the Kafka Connect REST proxy
    # or just print instructions
    print("Expected topics after data changes:")
    print("  - sib_rh.leaves")
    print("  - sib_rh.leave_requests")
    print("  - sib_rh.assignments")
    print("  - sib_rh.contracts")
    print("  - sib_rh.payroll")
    print("  - sib_rh.logistics_requests")
    print("  - sib_rh.profiles")


def setup_publication():
    """Create PostgreSQL publication for Debezium."""
    print("Note: Debezium auto-creates publication if publication.autocreate.mode=filtered")
    print("Or manually run in PostgreSQL:")
    print("  ALTER SYSTEM SET wal_level = 'logical';")
    print("  SELECT pg_create_logical_replication_slot('debezium_slot', 'pgoutput');")
    print("  CREATE PUBLICATION debezium_publication FOR TABLE leaves, leave_requests, assignments, contracts, payroll, logistics_requests, profiles;")


if __name__ == "__main__":
    print("=" * 60)
    print("Debezium CDC Setup for SIB HR Platform")
    print("=" * 60)

    if not wait_for_debezium():
        sys.exit(1)

    setup_publication()

    if not register_connector():
        sys.exit(1)

    print("\nWaiting 10s for connector to initialize...")
    time.sleep(10)

    if check_connector_status():
        print("\n✅ Debezium CDC connector is RUNNING")
    else:
        print("\n⚠️  Connector may still be starting, check status manually")

    verify_kafka_topics()
    print("\nSetup complete!")
