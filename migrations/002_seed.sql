-- ═══════════════════════════════════════════════════════════
--  SIB Chatbot RH — Migration 002 : Données de démonstration
-- ═══════════════════════════════════════════════════════════

-- Passwords : tous "1234" hashé bcrypt (for demo — remplacer en prod)
-- Hash de "1234" : $2b$12$TwZSyBph4o0mjFIzoVU9.uBrr9HSZadKS3rp1Y1b8vOba7XG3Pxn6

INSERT INTO employees (matricule, nom, prenom, email, telephone, poste, departement, date_embauche, password_hash, role)
VALUES
  ('EMP-2024-001','Benali',  'Omar',    'o.benali@sib.ma',   '+212661001001', 'Technicien Réseau',     'Réseau',      '2022-03-15', '$2b$12$TwZSyBph4o0mjFIzoVU9.uBrr9HSZadKS3rp1Y1b8vOba7XG3Pxn6', 'employee'),
  ('EMP-2024-002','Chraibi', 'Fatima',  'f.chraibi@sib.ma',  '+212661002002', 'Ingénieure Systèmes',   'Systèmes',    '2021-07-01', '$2b$12$TwZSyBph4o0mjFIzoVU9.uBrr9HSZadKS3rp1Y1b8vOba7XG3Pxn6', 'employee'),
  ('EMP-2024-003','Tahiri',  'Youssef', 'y.tahiri@sib.ma',   '+212661003003', 'Chef de Projet',        'Projets',     '2020-01-10', '$2b$12$TwZSyBph4o0mjFIzoVU9.uBrr9HSZadKS3rp1Y1b8vOba7XG3Pxn6', 'manager'),
  ('EMP-2024-004','Ouali',   'Nadia',   'n.ouali@sib.ma',    '+212661004004', 'Technicienne Support',  'Support',     '2023-05-20', '$2b$12$TwZSyBph4o0mjFIzoVU9.uBrr9HSZadKS3rp1Y1b8vOba7XG3Pxn6', 'employee'),
  ('EMP-2024-005','Lahlou',  'Mehdi',   'm.lahlou@sib.ma',   '+212661005005', 'Développeur Backend',   'Dev',         '2023-09-01', '$2b$12$TwZSyBph4o0mjFIzoVU9.uBrr9HSZadKS3rp1Y1b8vOba7XG3Pxn6', 'employee'),
  ('RH-2024-001', 'Mansouri','Sara',    's.mansouri@sib.ma', '+212661006006', 'Responsable RH',        'RH',          '2019-04-01', '$2b$12$TwZSyBph4o0mjFIzoVU9.uBrr9HSZadKS3rp1Y1b8vOba7XG3Pxn6', 'rh')
ON CONFLICT (matricule) DO NOTHING;

-- CONTRACTS
INSERT INTO contracts (matricule, type, date_debut, date_fin, departement, statut, salaire_base)
VALUES
  ('EMP-2024-001','CDI',      '2022-03-15', NULL,         'Réseau',   'Actif', 8500),
  ('EMP-2024-002','CDI',      '2021-07-01', NULL,         'Systèmes', 'Actif', 10200),
  ('EMP-2024-003','CDI',      '2020-01-10', NULL,         'Projets',  'Actif', 14000),
  ('EMP-2024-004','CDD',      '2023-05-20', '2025-05-20', 'Support',  'Actif', 7200),
  ('EMP-2024-005','CDI',      '2023-09-01', NULL,         'Dev',      'Actif', 11500),
  ('RH-2024-001', 'CDI',      '2019-04-01', NULL,         'RH',       'Actif', 12000)
ON CONFLICT DO NOTHING;

-- SALARIES
INSERT INTO salaries (matricule, base, jour_versement, dernier_versement)
VALUES
  ('EMP-2024-001', 8500,  28, '2025-06-28'),
  ('EMP-2024-002', 10200, 28, '2025-06-28'),
  ('EMP-2024-003', 14000, 28, '2025-06-28'),
  ('EMP-2024-004', 7200,  28, '2025-06-28'),
  ('EMP-2024-005', 11500, 28, '2025-06-28'),
  ('RH-2024-001',  12000, 28, '2025-06-28')
ON CONFLICT DO NOTHING;

-- SALARY PRIMES
INSERT INTO salary_primes (matricule, salary_id, libelle, montant, recurrente)
VALUES
  ('EMP-2024-001', (SELECT id FROM salaries WHERE matricule='EMP-2024-001'), 'Prime terrain', 1200, true),
  ('EMP-2024-001', (SELECT id FROM salaries WHERE matricule='EMP-2024-001'), 'Indemnité transport', 400, true),
  ('EMP-2024-002', (SELECT id FROM salaries WHERE matricule='EMP-2024-002'), 'Prime performance', 1500, true),
  ('EMP-2024-003', (SELECT id FROM salaries WHERE matricule='EMP-2024-003'), 'Prime management', 2500, true),
  ('EMP-2024-003', (SELECT id FROM salaries WHERE matricule='EMP-2024-003'), 'Indemnité mobile', 300, true),
  ('EMP-2024-004', (SELECT id FROM salaries WHERE matricule='EMP-2024-004'), 'Indemnité transport', 400, true),
  ('EMP-2024-005', (SELECT id FROM salaries WHERE matricule='EMP-2024-005'), 'Prime développement', 1800, true),
  ('RH-2024-001',  (SELECT id FROM salaries WHERE matricule='RH-2024-001'),  'Prime RH', 2000, true)
ON CONFLICT DO NOTHING;

-- LEAVES
INSERT INTO leaves (matricule, annee, total, pris, planifie)
VALUES
  ('EMP-2024-001', 2025, 30, 12, 5),
  ('EMP-2024-002', 2025, 30, 8,  3),
  ('EMP-2024-003', 2025, 30, 15, 0),
  ('EMP-2024-004', 2025, 26, 10, 0),
  ('EMP-2024-005', 2025, 28, 4,  7),
  ('RH-2024-001',  2025, 30, 6,  5)
ON CONFLICT (matricule, annee) DO NOTHING;

-- ASSIGNMENTS
INSERT INTO assignments (matricule, code, client, ville, date_debut, date_fin, statut)
VALUES
  ('EMP-2024-001','MISS-RES-241','MAROC TELECOM',    'Rabat',        '2024-10-01','2025-09-30','En cours'),
  ('EMP-2024-002','MISS-SYS-242','OCP GROUP',        'Casablanca',   '2025-01-15','2025-12-15','En cours'),
  ('EMP-2024-003','MISS-PRJ-243','BMCE BANK',        'Casablanca',   '2024-06-01','2025-06-30','En cours'),
  ('EMP-2024-004','MISS-SUP-244','INWI',             'Rabat',        '2025-02-01','2025-08-01','En cours'),
  ('EMP-2024-005','MISS-DEV-245','BANK AL MAGHRIB',  'Rabat',        '2025-03-01',NULL,        'En cours'),
  ('RH-2024-001', 'MISS-RH-246', 'SIÈGE SIB',        'Casablanca',   '2019-04-01',NULL,        'En cours')
ON CONFLICT DO NOTHING;

-- LOGISTICS
INSERT INTO logistics (matricule, vehicule, immatriculation, permis_expiry, visite_expiry, carte_carburant, telephone_pro)
VALUES
  ('EMP-2024-001','Dacia Duster 2023',  '12345-A-6',   '2027-08-15','2025-12-01','TOTAL-4421','+212600111001'),
  ('EMP-2024-002',NULL,                  NULL,          '2026-03-20',NULL,         NULL,        '+212600111002'),
  ('EMP-2024-003','Toyota RAV4 2022',   '67890-B-6',   '2026-11-30','2025-09-15','SHELL-7732','+212600111003'),
  ('EMP-2024-004',NULL,                  NULL,          '2028-05-12',NULL,         NULL,        '+212600111004'),
  ('EMP-2024-005','Renault Clio 2024',  '11223-C-5',   '2029-02-28','2026-03-10','TOTAL-8851','+212600111005'),
  ('RH-2024-001', 'Hyundai Tucson 2023','44556-D-5',   '2027-07-01','2025-11-20','SHELL-2290','+212600111006')
ON CONFLICT DO NOTHING;
