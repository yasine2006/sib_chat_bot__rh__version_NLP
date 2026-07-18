"""
tests/load_test.py
Locust load test for SIB Chatbot RH API.

Run:
    locust -f tests/load_test.py --host=http://localhost:8000

Open browser: http://localhost:8089
"""

from locust import HttpUser, task, between, events
import random
import string
import json


EMPLOYEES = [
    {"matricule": "EMP001", "password": "1234"},
    {"matricule": "EMP002", "password": "1234"},
    {"matricule": "MGR001", "password": "1234"},
    {"matricule": "RH001",  "password": "1234"},
    {"matricule": "ADM001", "password": "1234"},
]

CHAT_MESSAGES = [
    "Bonjour", "Slt", "Chno 3ndi mn le7ya9",
    "Chno smyty", "3rftini", "Salaire dyali",
    "Chno derti f les conges", "Véhicule dyali",
    "Contrat dyali", "Affectation dyali",
    "C'est quoi les congés maladie", "How many leave days do I have?",
    "شنو هي سياسة الإجازات", "Profile dyali",
    "Merci", "Ciao", "Bye",
    "Wa333", "hwd", "Kifach n-s-9a7",
]


class ChatUser(HttpUser):
    wait_time = between(1, 3)
    token = None
    matricule = None
    role = None

    def on_start(self):
        creds = random.choice(EMPLOYEES)
        with self.client.post("/api/login", json=creds,
                             catch_response=True) as resp:
            if resp.status_code == 200:
                data = resp.json()
                self.token = data.get("token")
                self.matricule = creds["matricule"]
                self.role = data.get("employee", {}).get("role", "employee")
                resp.success()
            else:
                resp.failure(f"Login failed: {resp.status_code}")

    def _auth_headers(self):
        return {"Authorization": f"Bearer {self.token}"} if self.token else {}

    @task(10)
    def chat_v2(self):
        if not self.token:
            return
        msg = random.choice(CHAT_MESSAGES)
        with self.client.post("/api/chat/v2",
                             json={"message": msg},
                             headers=self._auth_headers(),
                             catch_response=True) as resp:
            if resp.status_code == 429:
                resp.success()  # rate limited is expected
            elif resp.status_code != 200:
                resp.failure(f"Chat v2: {resp.status_code}")

    @task(5)
    def get_profile(self):
        if not self.token:
            return
        with self.client.get("/api/me",
                            headers=self._auth_headers(),
                            catch_response=True) as resp:
            if resp.status_code != 200:
                resp.failure(f"Profile: {resp.status_code}")

    @task(3)
    def get_leaves(self):
        if not self.token:
            return
        with self.client.get(f"/api/leaves/{self.matricule}",
                            headers=self._auth_headers(),
                            catch_response=True) as resp:
            if resp.status_code in (200, 404):
                resp.success()
            elif resp.status_code == 403:
                resp.success()  # expected for non-self
            else:
                resp.failure(f"Leaves: {resp.status_code}")

    @task(3)
    def get_salary(self):
        if not self.token:
            return
        with self.client.get(f"/api/salary/{self.matricule}",
                            headers=self._auth_headers(),
                            catch_response=True) as resp:
            if resp.status_code in (200, 403):
                resp.success()
            else:
                resp.failure(f"Salary: {resp.status_code}")

    @task(3)
    def get_contracts(self):
        if not self.token:
            return
        with self.client.get(f"/api/contracts/{self.matricule}",
                            headers=self._auth_headers(),
                            catch_response=True) as resp:
            if resp.status_code in (200, 403):
                resp.success()
            else:
                resp.failure(f"Contracts: {resp.status_code}")

    @task(2)
    def get_assignments(self):
        if not self.token:
            return
        with self.client.get(f"/api/assignments/{self.matricule}",
                            headers=self._auth_headers(),
                            catch_response=True) as resp:
            if resp.status_code in (200, 403):
                resp.success()
            else:
                resp.failure(f"Assignments: {resp.status_code}")

    @task(2)
    def chat_history(self):
        if not self.token:
            return
        with self.client.get("/api/chat/history?limit=10",
                            headers=self._auth_headers(),
                            catch_response=True) as resp:
            if resp.status_code == 200:
                resp.success()
            else:
                resp.failure(f"Chat history: {resp.status_code}")

    @task(1)
    def monitoring_health(self):
        with self.client.get("/api/monitoring/health",
                            catch_response=True) as resp:
            if resp.status_code == 200:
                resp.success()
            else:
                resp.failure(f"Monitoring health: {resp.status_code}")

    @task(1)
    def monitoring_metrics(self):
        if not self.token:
            return
        with self.client.get("/api/monitoring/metrics",
                            headers=self._auth_headers(),
                            catch_response=True) as resp:
            if resp.status_code == 200:
                resp.success()
            else:
                resp.failure(f"Monitoring metrics: {resp.status_code}")

    @task(1)
    def chat_v2_stream(self):
        if not self.token:
            return
        msg = random.choice(CHAT_MESSAGES)
        with self.client.post("/api/chat/v2/stream",
                             json={"message": msg},
                             headers=self._auth_headers(),
                             catch_response=True) as resp:
            if resp.status_code in (200, 429):
                resp.success()
            else:
                resp.failure(f"Stream: {resp.status_code}")

    @task(1)
    def rbac_test(self):
        if not self.token:
            return
        with self.client.get("/api/monitoring/rbac-test",
                            headers=self._auth_headers(),
                            catch_response=True) as resp:
            if resp.status_code == 200:
                resp.success()
            else:
                resp.failure(f"RBAC test: {resp.status_code}")
