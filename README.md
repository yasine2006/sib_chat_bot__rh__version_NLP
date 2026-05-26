# 🤖 SIB Chatbot RH — v5.0 Professionnel

Assistant RH intelligent — NLP 100% from scratch + PostgreSQL + React

---

## 🏗️ Architecture

```
sib_pro/
├── backend/
│   ├── main.py                    # FastAPI app — routes CRUD + chat
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── core/
│   │   ├── database.py            # Pool PostgreSQL asyncpg
│   │   └── security.py            # JWT + bcrypt
│   └── nlp/
│       ├── corpus.py              # 280+ exemples FR+AR+Darija
│       ├── tokenizer.py           # Tokeniseur trilingue + stemming
│       ├── tfidf.py               # TF-IDF from scratch
│       ├── decision_tree.py       # Decision Tree (Shannon entropy)
│       ├── pipeline.py            # Hybride DT + Cosine + Contexte
│       └── response_generator.py  # Génération réponses naturelles
├── frontend/
│   ├── src/App.js                 # React UI professionnel
│   ├── Dockerfile
│   └── nginx.conf
├── migrations/
│   ├── 001_init.sql               # Schéma PostgreSQL complet
│   └── 002_seed.sql               # Données démo (6 employés)
└── docker-compose.yml
```

---

## 🗄️ Tables PostgreSQL

| Table | Description | CRUD |
|-------|-------------|------|
| `employees` | Employés | RH/Admin |
| `contracts` | Contrats CDI/CDD/Stage | RH |
| `salaries` | Salaires de base | RH/Admin |
| `salary_primes` | Primes & indemnités | RH |
| `leaves` | Soldes congés par année | RH |
| `leave_requests` | Demandes de congé | Employé/RH |
| `assignments` | Affectations/missions | Manager/RH |
| `logistics` | Véhicules & équipements | RH |
| `chat_history` | Historique conversations | Auto |
| `audit_log` | Journal des modifications | Auto |

---

## 🧠 Modèle NLP (100% from scratch)

```
Question utilisateur
      ↓
  Tokeniseur trilingue (FR / AR / Darija)
  → normalisation, stemming, stop words, n-grammes
      ↓
  TF-IDF Vectorizer
  → vecteur dense (vocabulaire du corpus)
      ↓
  Decision Tree (entropie Shannon, Information Gain)
      ↓ confidence < 55%?
  Cosine Similarity (centroïdes par intent)
      ↓
  Context Boost (mémoire 3 derniers tours)
      ↓
  Intent → { LEAVE, SALARY, ASSIGNMENT, CONTRACT,
             LOGISTICS, PROFILE, GENERAL }
      ↓
  Response Generator (réponse naturelle trilingue)
```

**7 intentions** × **~40 exemples** = **~280 documents**  
Langues : Français, Arabe (MSA), Darija

---

## 🚀 Démarrage rapide

### Option 1 — Docker Compose (recommandé)

```bash
# Cloner / décompresser le projet
cd sib_pro

# Démarrer tout (PostgreSQL + Backend + Frontend)
docker-compose up --build

# Accès
# Frontend : http://localhost:3000
# Backend API : http://localhost:8000
# Docs API : http://localhost:8000/docs
```

### Option 2 — Développement local

```bash
# 1. PostgreSQL (avec Docker)
docker run -d --name sib_pg `
  -e POSTGRES_DB=sib_rh `
  -e POSTGRES_USER=sib_user `
  -e POSTGRES_PASSWORD=sib_password `
  -p 5432:5432 postgres:16-alpine

# 2. Appliquer les migrations
psql postgresql://sib_user:sib_password@localhost:5432/sib_rh `
  -f migrations/001_init.sql  `
  -f migrations/002_seed.sql

# 3. Backend
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --port 8000

# 4. Frontend
cd frontend
npm install
npm start
```

---

## 🔑 Comptes démo

| Matricule | Prénom | Rôle | Password |
|-----------|--------|------|----------|
| EMP-2024-001 | Omar Benali | Employé | 1234 |
| EMP-2024-002 | Fatima Chraibi | Employé | 1234 |
| EMP-2024-003 | Youssef Tahiri | Manager | 1234 |
| EMP-2024-004 | Nadia Ouali | Employé | 1234 |
| EMP-2024-005 | Mehdi Lahlou | Employé | 1234 |
| RH-2024-001 | Sara Mansouri | RH | 1234 |

---

## 📡 API Endpoints

```
POST /api/login              → Authentification JWT
GET  /api/me                 → Profil courant
POST /api/chat               → Chat NLP

GET  /api/employees          → Liste (RH/Manager)
GET  /api/employees/:mat     → Détail employé
PATCH /api/employees/:mat    → Modifier employé (RH)

GET  /api/leaves/:mat        → Congés
PATCH /api/leaves/:mat       → Modifier congés (RH)

GET  /api/salary/:mat        → Salaire + primes
PATCH /api/salary/:mat       → Modifier salaire (RH)

GET  /api/contracts/:mat     → Contrats
GET  /api/assignments/:mat   → Affectations
GET  /api/logistics/:mat     → Logistique
PATCH /api/logistics/:mat    → Modifier logistique (RH)

GET  /api/chat/history       → Historique conversations
GET  /api/nlp/stats          → Stats modèle NLP
GET  /api/nlp/test?q=...     → Tester NLP

GET  /api/health             → Santé backend+DB
```

---

## ⚙️ Variables d'environnement

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=sib_rh
DB_USER=sib_user
DB_PASSWORD=sib_password
JWT_SECRET=change_this_in_production
JWT_EXPIRE_HOURS=8
```

---

## 🔒 Sécurité

- Passwords hashés avec **bcrypt (rounds=12)**
- Authentification **JWT HS256** (expiration 8h)
- **RBAC** : employee / manager / rh / admin
- Audit log automatique
- Paramètres SQL préparés (pas d'injection SQL)

---

## 📈 Améliorations v5.0 vs v4.0

| Feature | v4.0 | v5.0 |
|---------|------|------|
| Base de données | JSON flat file | **PostgreSQL** avec 10 tables |
| Auth password | Texte clair | **bcrypt hash** |
| Intentions NLP | 5 | **7** (+Profile, Darija) |
| Corpus | 150 docs | **~280 docs** |
| Mémoire chat | ❌ | **✅ Context window (3 tours)** |
| Historique | ❌ | **✅ Persisté en DB** |
| Audit log | ❌ | **✅ Automatique** |
| CRUD complet | ❌ | **✅ Toutes tables** |
| Docker | ❌ | **✅ docker-compose** |
| Roles | ❌ | **✅ employee/manager/rh/admin** |
