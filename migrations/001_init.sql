-- ═══════════════════════════════════════════════════════════
--  SIB Chatbot RH — Migration 001 : Schéma complet PostgreSQL
-- ═══════════════════════════════════════════════════════════

-- Extension pour UUID
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- ─── EMPLOYEES ────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS employees (
    id            SERIAL PRIMARY KEY,
    matricule     VARCHAR(20) UNIQUE NOT NULL,
    nom           VARCHAR(100) NOT NULL,
    prenom        VARCHAR(100) NOT NULL,
    email         VARCHAR(150) UNIQUE NOT NULL,
    telephone     VARCHAR(20),
    poste         VARCHAR(100),
    departement   VARCHAR(100),
    date_embauche DATE,
    password_hash VARCHAR(255) NOT NULL,
    is_active     BOOLEAN DEFAULT TRUE,
    role          VARCHAR(20) DEFAULT 'employee' CHECK (role IN ('employee','manager','admin','rh')),
    created_at    TIMESTAMPTZ DEFAULT NOW(),
    updated_at    TIMESTAMPTZ DEFAULT NOW()
);

-- ─── CONTRACTS ────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS contracts (
    id           SERIAL PRIMARY KEY,
    matricule    VARCHAR(20) REFERENCES employees(matricule) ON UPDATE CASCADE,
    type         VARCHAR(20) NOT NULL CHECK (type IN ('CDI','CDD','Stage','Freelance','Intérim')),
    date_debut   DATE NOT NULL,
    date_fin     DATE,
    departement  VARCHAR(100),
    statut       VARCHAR(20) DEFAULT 'Actif' CHECK (statut IN ('Actif','Suspendu','Résilié','Expiré')),
    salaire_base NUMERIC(12,2) DEFAULT 0,
    created_at   TIMESTAMPTZ DEFAULT NOW(),
    updated_at   TIMESTAMPTZ DEFAULT NOW()
);

-- ─── SALARIES ─────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS salaries (
    id                  SERIAL PRIMARY KEY,
    matricule           VARCHAR(20) REFERENCES employees(matricule) ON UPDATE CASCADE,
    base                NUMERIC(12,2) NOT NULL,
    jour_versement      SMALLINT NOT NULL CHECK (jour_versement BETWEEN 1 AND 31),
    dernier_versement   DATE,
    created_at          TIMESTAMPTZ DEFAULT NOW(),
    updated_at          TIMESTAMPTZ DEFAULT NOW()
);

-- ─── SALARY PRIMES ────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS salary_primes (
    id          SERIAL PRIMARY KEY,
    salary_id   INT REFERENCES salaries(id) ON DELETE CASCADE,
    matricule   VARCHAR(20) REFERENCES employees(matricule) ON UPDATE CASCADE,
    libelle     VARCHAR(100) NOT NULL,
    montant     NUMERIC(10,2) NOT NULL,
    recurrente  BOOLEAN DEFAULT TRUE,
    mois_annee  VARCHAR(7),  -- ex: "2025-01"
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- ─── LEAVES ───────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS leaves (
    id          SERIAL PRIMARY KEY,
    matricule   VARCHAR(20) REFERENCES employees(matricule) ON UPDATE CASCADE,
    annee       SMALLINT NOT NULL DEFAULT EXTRACT(YEAR FROM NOW()),
    total       SMALLINT NOT NULL DEFAULT 30,
    pris        SMALLINT NOT NULL DEFAULT 0,
    planifie    SMALLINT NOT NULL DEFAULT 0,
    updated_at  TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(matricule, annee)
);

-- ─── LEAVE REQUESTS (nouveauté) ────────────────────────────────
CREATE TABLE IF NOT EXISTS leave_requests (
    id              SERIAL PRIMARY KEY,
    matricule       VARCHAR(20) REFERENCES employees(matricule),
    date_debut      DATE NOT NULL,
    date_fin        DATE NOT NULL,
    type_conge      VARCHAR(50) DEFAULT 'Annuel',
    motif           TEXT,
    statut          VARCHAR(20) DEFAULT 'En attente' CHECK (statut IN ('En attente','Approuvé','Refusé','Annulé')),
    approuve_par    VARCHAR(20),
    commentaire_rh  TEXT,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

-- ─── ASSIGNMENTS ──────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS assignments (
    id          SERIAL PRIMARY KEY,
    matricule   VARCHAR(20) REFERENCES employees(matricule) ON UPDATE CASCADE,
    code        VARCHAR(50) NOT NULL,
    client      VARCHAR(150) NOT NULL,
    ville       VARCHAR(100),
    date_debut  DATE NOT NULL,
    date_fin    DATE,
    statut      VARCHAR(20) DEFAULT 'En cours' CHECK (statut IN ('En cours','Terminé','Suspendu','Planifié')),
    description TEXT,
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    updated_at  TIMESTAMPTZ DEFAULT NOW()
);

-- ─── LOGISTICS ────────────────────────────────────────────────
CREATE TABLE IF NOT EXISTS logistics (
    id               SERIAL PRIMARY KEY,
    matricule        VARCHAR(20) REFERENCES employees(matricule) ON UPDATE CASCADE,
    vehicule         VARCHAR(100),
    immatriculation  VARCHAR(30),
    permis_expiry    DATE,
    visite_expiry    DATE,
    carte_carburant  VARCHAR(50),
    telephone_pro    VARCHAR(20),
    created_at       TIMESTAMPTZ DEFAULT NOW(),
    updated_at       TIMESTAMPTZ DEFAULT NOW()
);

-- ─── CHAT HISTORY (nouveauté) ──────────────────────────────────
CREATE TABLE IF NOT EXISTS chat_history (
    id          SERIAL PRIMARY KEY,
    matricule   VARCHAR(20) REFERENCES employees(matricule),
    question    TEXT NOT NULL,
    intent      VARCHAR(50),
    confidence  NUMERIC(5,4),
    method      VARCHAR(20),
    response    TEXT,
    lang        VARCHAR(5) DEFAULT 'fr',
    session_id  VARCHAR(64),
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- ─── AUDIT LOG (nouveauté) ─────────────────────────────────────
CREATE TABLE IF NOT EXISTS audit_log (
    id          SERIAL PRIMARY KEY,
    matricule   VARCHAR(20),
    action      VARCHAR(100) NOT NULL,
    table_name  VARCHAR(50),
    record_id   INT,
    old_data    JSONB,
    new_data    JSONB,
    ip_address  INET,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

-- ─── INDEXES ───────────────────────────────────────────────────
CREATE INDEX IF NOT EXISTS idx_employees_matricule ON employees(matricule);
CREATE INDEX IF NOT EXISTS idx_contracts_matricule ON contracts(matricule);
CREATE INDEX IF NOT EXISTS idx_salaries_matricule  ON salaries(matricule);
CREATE INDEX IF NOT EXISTS idx_leaves_matricule    ON leaves(matricule);
CREATE INDEX IF NOT EXISTS idx_assignments_mat     ON assignments(matricule);
CREATE INDEX IF NOT EXISTS idx_logistics_mat       ON logistics(matricule);
CREATE INDEX IF NOT EXISTS idx_chat_mat_created    ON chat_history(matricule, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_mat           ON audit_log(matricule, created_at DESC);

-- ─── TRIGGERS updated_at ──────────────────────────────────────
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DO $$
DECLARE
    t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY['employees','contracts','salaries','leaves','leave_requests','assignments','logistics'] LOOP
        EXECUTE format('
            DROP TRIGGER IF EXISTS trg_%1$s_updated_at ON %1$s;
            CREATE TRIGGER trg_%1$s_updated_at
            BEFORE UPDATE ON %1$s
            FOR EACH ROW EXECUTE FUNCTION update_updated_at();
        ', t);
    END LOOP;
END $$;
