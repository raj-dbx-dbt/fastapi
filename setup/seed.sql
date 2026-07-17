-- ─────────────────────────────────────────────────────────────────────────────
-- seed.sql — creates and populates the users table for the POC.
--
-- Idempotent: safe to re-run. It DROPs and recreates the table so anyone
-- adopting this solution gets the same known starting point every time.
--
-- The data models a small fictional company ("Northwind Analytics"): a handful
-- of people per department, realistic emails, staggered join dates over the
-- last two years, and two intentionally INACTIVE users (offboarded) so that
-- the ?department= filter and is_active handling are demonstrable out of the box.
--
-- Run it with your own catalog/schema by find-replacing users.rajeev_buggaveeti,
-- or use setup/seed.py which reads variables.yml and runs this file for you.
-- ─────────────────────────────────────────────────────────────────────────────

DROP TABLE IF EXISTS users.rajeev_buggaveeti.users;

CREATE TABLE users.rajeev_buggaveeti.users (
  id          BIGINT  NOT NULL COMMENT 'Sequential user id (1, 2, 3, ...)',
  name        STRING  NOT NULL COMMENT 'Full name',
  email       STRING  NOT NULL COMMENT 'Corporate email',
  department  STRING           COMMENT 'Org department',
  is_active   BOOLEAN          COMMENT 'False = offboarded / disabled',
  created_at  TIMESTAMP        COMMENT 'When the record was created',
  updated_at  TIMESTAMP        COMMENT 'Last modification time'
)
USING DELTA
COMMENT 'Sample company directory backing the users-api CRUD POC';

INSERT INTO users.rajeev_buggaveeti.users
  (id, name, email, department, is_active, created_at, updated_at)
VALUES
  -- Engineering
  (1,  'Maya Chen',        'maya.chen@northwind.io',     'Engineering', true,  timestamp'2023-02-14 09:00:00', timestamp'2023-02-14 09:00:00'),
  (2,  'Daniel Okafor',    'daniel.okafor@northwind.io', 'Engineering', true,  timestamp'2023-05-02 09:00:00', timestamp'2024-01-20 11:30:00'),
  (3,  'Priya Nair',       'priya.nair@northwind.io',    'Engineering', true,  timestamp'2024-03-11 09:00:00', timestamp'2024-03-11 09:00:00'),
  (4,  'Tomas Novak',      'tomas.novak@northwind.io',   'Engineering', false, timestamp'2022-08-01 09:00:00', timestamp'2024-06-30 17:00:00'),

  -- Data & Analytics
  (5,  'Sofia Reyes',      'sofia.reyes@northwind.io',   'Data',        true,  timestamp'2023-09-18 09:00:00', timestamp'2023-09-18 09:00:00'),
  (6,  'Wei Zhang',        'wei.zhang@northwind.io',     'Data',        true,  timestamp'2024-01-08 09:00:00', timestamp'2024-05-14 10:15:00'),
  (7,  'Amara Diallo',     'amara.diallo@northwind.io',  'Data',        true,  timestamp'2024-07-22 09:00:00', timestamp'2024-07-22 09:00:00'),

  -- Sales
  (8,  'James Sullivan',   'james.sullivan@northwind.io','Sales',       true,  timestamp'2022-11-30 09:00:00', timestamp'2024-02-01 08:45:00'),
  (9,  'Elena Popescu',    'elena.popescu@northwind.io', 'Sales',       true,  timestamp'2023-06-12 09:00:00', timestamp'2023-06-12 09:00:00'),
  (10, 'Marcus Bell',      'marcus.bell@northwind.io',   'Sales',       false, timestamp'2023-01-05 09:00:00', timestamp'2024-04-18 16:20:00'),

  -- Marketing
  (11, 'Hana Kim',         'hana.kim@northwind.io',      'Marketing',   true,  timestamp'2023-04-03 09:00:00', timestamp'2024-03-27 13:00:00'),
  (12, 'Diego Alvarez',    'diego.alvarez@northwind.io', 'Marketing',   true,  timestamp'2024-02-19 09:00:00', timestamp'2024-02-19 09:00:00'),

  -- Finance
  (13, 'Ava Whitfield',    'ava.whitfield@northwind.io', 'Finance',     true,  timestamp'2022-10-10 09:00:00', timestamp'2024-01-12 09:30:00'),
  (14, 'Rahul Menon',      'rahul.menon@northwind.io',   'Finance',     true,  timestamp'2023-12-01 09:00:00', timestamp'2023-12-01 09:00:00'),

  -- People / HR
  (15, 'Grace Adeyemi',    'grace.adeyemi@northwind.io', 'People',      true,  timestamp'2022-07-19 09:00:00', timestamp'2024-05-05 12:00:00'),

  -- Support
  (16, 'Leo Fischer',      'leo.fischer@northwind.io',   'Support',     true,  timestamp'2024-04-29 09:00:00', timestamp'2024-04-29 09:00:00'),
  (17, 'Nadia Haddad',     'nadia.haddad@northwind.io',  'Support',     true,  timestamp'2023-08-07 09:00:00', timestamp'2024-06-11 14:40:00'),

  -- Product
  (18, 'Oliver Grant',     'oliver.grant@northwind.io',  'Product',     true,  timestamp'2023-03-20 09:00:00', timestamp'2023-03-20 09:00:00'),
  (19, 'Yuki Tanaka',      'yuki.tanaka@northwind.io',   'Product',     true,  timestamp'2024-06-03 09:00:00', timestamp'2024-06-03 09:00:00'),
  (20, 'Isabella Rossi',   'isabella.rossi@northwind.io','Product',     true,  timestamp'2022-09-26 09:00:00', timestamp'2024-02-28 10:00:00');
