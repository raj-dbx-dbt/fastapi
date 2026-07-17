"""Self-provisioning: make sure the users table exists and has sample data.

Called on app startup (see main.py lifespan). It is idempotent and non-
destructive:
  * CREATE TABLE IF NOT EXISTS — safe to run every boot.
  * Seed rows are inserted ONLY when the table is empty, so it never clobbers
    real data a user has added.

This is why the deployed Databricks App needs no manual seed step: the first
time it starts against an empty/missing table it populates the sample company
directory itself. For the app's service principal to CREATE the table, the
bundle grants it privileges on the *schema* (see databricks.yml).

SEED_ROWS is the single source of truth for the sample data — setup/seed.py
imports it too, so there is only ever one copy.
"""

import logging
import os

from .config import USERS_TABLE
from .db import _param, _run, _rows

logger = logging.getLogger("users-api")

# (id, name, email, department, is_active, created_at, updated_at)
# A small fictional company ("Northwind Analytics"): a few people per
# department, staggered join dates, and two intentionally inactive
# (offboarded) users so ?department= and is_active are demonstrable.
SEED_ROWS = [
    (1,  "Maya Chen",       "maya.chen@northwind.io",     "Engineering", True,  "2023-02-14 09:00:00", "2023-02-14 09:00:00"),
    (2,  "Daniel Okafor",   "daniel.okafor@northwind.io", "Engineering", True,  "2023-05-02 09:00:00", "2024-01-20 11:30:00"),
    (3,  "Priya Nair",      "priya.nair@northwind.io",    "Engineering", True,  "2024-03-11 09:00:00", "2024-03-11 09:00:00"),
    (4,  "Tomas Novak",     "tomas.novak@northwind.io",   "Engineering", False, "2022-08-01 09:00:00", "2024-06-30 17:00:00"),
    (5,  "Sofia Reyes",     "sofia.reyes@northwind.io",   "Data",        True,  "2023-09-18 09:00:00", "2023-09-18 09:00:00"),
    (6,  "Wei Zhang",       "wei.zhang@northwind.io",     "Data",        True,  "2024-01-08 09:00:00", "2024-05-14 10:15:00"),
    (7,  "Amara Diallo",    "amara.diallo@northwind.io",  "Data",        True,  "2024-07-22 09:00:00", "2024-07-22 09:00:00"),
    (8,  "James Sullivan",  "james.sullivan@northwind.io","Sales",       True,  "2022-11-30 09:00:00", "2024-02-01 08:45:00"),
    (9,  "Elena Popescu",   "elena.popescu@northwind.io", "Sales",       True,  "2023-06-12 09:00:00", "2023-06-12 09:00:00"),
    (10, "Marcus Bell",     "marcus.bell@northwind.io",   "Sales",       False, "2023-01-05 09:00:00", "2024-04-18 16:20:00"),
    (11, "Hana Kim",        "hana.kim@northwind.io",      "Marketing",   True,  "2023-04-03 09:00:00", "2024-03-27 13:00:00"),
    (12, "Diego Alvarez",   "diego.alvarez@northwind.io", "Marketing",   True,  "2024-02-19 09:00:00", "2024-02-19 09:00:00"),
    (13, "Ava Whitfield",   "ava.whitfield@northwind.io", "Finance",     True,  "2022-10-10 09:00:00", "2024-01-12 09:30:00"),
    (14, "Rahul Menon",     "rahul.menon@northwind.io",   "Finance",     True,  "2023-12-01 09:00:00", "2023-12-01 09:00:00"),
    (15, "Grace Adeyemi",   "grace.adeyemi@northwind.io", "People",      True,  "2022-07-19 09:00:00", "2024-05-05 12:00:00"),
    (16, "Leo Fischer",     "leo.fischer@northwind.io",   "Support",     True,  "2024-04-29 09:00:00", "2024-04-29 09:00:00"),
    (17, "Nadia Haddad",    "nadia.haddad@northwind.io",  "Support",     True,  "2023-08-07 09:00:00", "2024-06-11 14:40:00"),
    (18, "Oliver Grant",    "oliver.grant@northwind.io",  "Product",     True,  "2023-03-20 09:00:00", "2023-03-20 09:00:00"),
    (19, "Yuki Tanaka",     "yuki.tanaka@northwind.io",   "Product",     True,  "2024-06-03 09:00:00", "2024-06-03 09:00:00"),
    (20, "Isabella Rossi",  "isabella.rossi@northwind.io","Product",     True,  "2022-09-26 09:00:00", "2024-02-28 10:00:00"),
]

_CREATE_TABLE = f"""
CREATE TABLE IF NOT EXISTS {USERS_TABLE} (
  id          BIGINT  NOT NULL COMMENT 'Sequential user id (1, 2, 3, ...)',
  name        STRING  NOT NULL COMMENT 'Full name',
  email       STRING  NOT NULL COMMENT 'Corporate email',
  department  STRING           COMMENT 'Org department',
  is_active   BOOLEAN          COMMENT 'False = offboarded / disabled',
  created_at  TIMESTAMP        COMMENT 'When the record was created',
  updated_at  TIMESTAMP        COMMENT 'Last modification time'
)
USING DELTA
COMMENT 'Sample company directory backing the users-api CRUD POC'
"""


def ensure_table() -> None:
    _run(_CREATE_TABLE)


def _is_empty() -> bool:
    rows = _rows(_run(f"SELECT COUNT(*) FROM {USERS_TABLE}"))
    return int(rows[0][0]) == 0 if rows else True


def seed_if_empty() -> int:
    """Insert the sample rows only when the table has none. Returns rows added."""
    if not _is_empty():
        return 0
    # One parameterized multi-row INSERT.
    value_clauses = []
    params = []
    for i, (uid, name, email, dept, active, created, updated) in enumerate(SEED_ROWS):
        value_clauses.append(
            f"(CAST(:id{i} AS BIGINT), :name{i}, :email{i}, :dept{i}, "
            f"CAST(:active{i} AS BOOLEAN), CAST(:created{i} AS TIMESTAMP), "
            f"CAST(:updated{i} AS TIMESTAMP))"
        )
        params += [
            _param(f"id{i}", uid),
            _param(f"name{i}", name),
            _param(f"email{i}", email),
            _param(f"dept{i}", dept),
            _param(f"active{i}", active),
            _param(f"created{i}", created),
            _param(f"updated{i}", updated),
        ]
    stmt = (
        f"INSERT INTO {USERS_TABLE} "
        f"(id, name, email, department, is_active, created_at, updated_at) VALUES "
        + ", ".join(value_clauses)
    )
    _run(stmt, params)
    return len(SEED_ROWS)


def _self_grant() -> None:
    """Best-effort: re-assert SELECT+MODIFY for the app's own service principal.

    Databricks Apps injects the SP's id as DATABRICKS_CLIENT_ID. Re-granting on
    every startup makes writes self-heal — if a grant ever goes missing (e.g. a
    table was recreated and dropped its grants), the next boot restores it. The
    GRANT only succeeds if the running principal owns the table or can manage its
    grants; if not, this is logged and skipped rather than failing startup.
    """
    sp = os.environ.get("DATABRICKS_CLIENT_ID")
    if not sp:
        return
    try:
        _run(f"GRANT SELECT, MODIFY ON TABLE {USERS_TABLE} TO `{sp}`")
        logger.info("bootstrap: ensured SELECT+MODIFY for %s on %s", sp, USERS_TABLE)
    except Exception as exc:  # noqa: BLE001
        logger.warning("bootstrap: self-grant skipped (%s)", exc)


def ensure(reset: bool = False) -> None:
    """Ensure the table exists and holds the sample data.

    reset=True truncates the table (hard reset back to the seed state) — note it
    TRUNCATEs rather than DROPs, so table grants are preserved and writes keep
    working after a reseed. Startup uses reset=False so real data is never lost.
    """
    ensure_table()
    if reset:
        _run(f"TRUNCATE TABLE {USERS_TABLE}")
    added = seed_if_empty()
    if added:
        logger.info("bootstrap: seeded %d sample rows into %s", added, USERS_TABLE)
    else:
        logger.info("bootstrap: %s already populated; no seed needed", USERS_TABLE)
    _self_grant()
