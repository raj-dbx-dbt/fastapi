# users-api

A FastAPI + Pydantic CRUD service over the `users.rajeev_buggaveeti.users`
Delta table, packaged as a Databricks Asset Bundle and deployed as a Databricks
App. Data access goes through the SQL Statement Execution API against a SQL
warehouse.

## Layout

```
users-api/
├── variables.yml             # ← EDIT THIS to retarget: workspace, catalog, schema, warehouse
├── databricks.yml            # bundle: app resource + warehouse/table bindings, dev target
├── setup/
│   └── seed.sql              # creates + populates the users table (idempotent, committed data)
└── app/
    ├── app.yaml              # Databricks App runtime: uvicorn command + env wiring
    ├── requirements.txt      # fastapi, uvicorn, pydantic, databricks-sdk
    └── src/
        ├── config.py         # ← app-side settings in one place (warehouse, table, timeout)
        ├── main.py           # FastAPI app: routes, deps, error handling, lifespan
        ├── models.py         # Pydantic models: User / UserCreate / UserUpdate
        └── db.py             # SQL Statement Execution API data layer (parameterized)
```

## Adopting this solution

Two files hold everything you'd change:

- **`variables.yml`** — bundle-side settings: workspace host, warehouse id,
  catalog, schema, table name. Change these to point the deployment at your own
  workspace. (The workspace host is also mirrored literally in `databricks.yml`
  under `targets.dev.workspace` — the CLI resolves auth before variables, so it
  can't be a `${var...}` there; keep the two in sync.)
- **`app/src/config.py`** — app-side runtime settings, read from env with
  sensible local defaults. On Databricks Apps these come from the bundle
  bindings in `app.yaml`; locally they fall back to the defaults here.

To seed your own table, find-replace `users.rajeev_buggaveeti` in
`setup/seed.sql` with your `<catalog>.<schema>` and run it (see below).

## Sample data — you get it automatically

**The app seeds itself.** On startup it creates the table if missing and, if the
table is empty, inserts 20 sample rows (`app/src/bootstrap.py`). This runs the
same whether you launch locally or as a deployed Databricks App — so a fresh
deployment comes up already populated, and you never lose real data (rows are
only inserted when the table has none).

The sample models a small fictional company ("Northwind Analytics") across 8
departments, with staggered join dates and **2 intentionally inactive**
(offboarded) users, so the `?department=` filter and `is_active` handling are
demonstrable immediately.

`setup/seed.py` is an optional manual reset (drops + reseeds) — you don't need
it for normal setup:

```bash
python3 setup/seed.py --profile e2-demo-west            # hard reset to seed data
python3 setup/seed.py --profile e2-demo-west --no-reset # seed only if empty
```

`SEED_ROWS` in `bootstrap.py` is the single source of truth for the sample data;
`setup/seed.sql` is a standalone copy of the same rows for running by hand in a
SQL editor.

### Table

`users.rajeev_buggaveeti.users`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | BIGINT | sequential: seed rows 1–20; new rows get `max(id)+1` |
| `name` | STRING | required |
| `email` | STRING | required |
| `department` | STRING | nullable |
| `is_active` | BOOLEAN | defaults to true |
| `created_at` | TIMESTAMP | server-set on create |
| `updated_at` | TIMESTAMP | bumped on every update |

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/healthz` | health check |
| GET | `/users?limit=&offset=&department=` | list (paginated, optional filter) |
| GET | `/users/{id}` | fetch one (404 if missing) |
| POST | `/users` | create (201) |
| PATCH | `/users/{id}` | partial update |
| DELETE | `/users/{id}` | delete (204) |

Interactive docs at `/docs` (Swagger) and `/redoc`.

## Run locally

The Databricks SDK uses your CLI profile for auth.

```bash
cd app
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

export DATABRICKS_CONFIG_PROFILE=e2-demo-west
export DATABRICKS_WAREHOUSE_ID=75fd8278393d07eb
export USERS_TABLE=users.rajeev_buggaveeti.users

uvicorn src.main:app --reload --port 8000
# open http://localhost:8000/docs
```

## Deploy (Databricks App)

```bash
# First-time only: create the table so the bundle can grant on it.
# (App resource grants target a TABLE, which must already exist; the app then
#  seeds it on startup. After the first deploy you never need this again.)
python3 setup/seed.py --profile e2-demo-west

databricks bundle validate -t dev -p e2-demo-west
databricks bundle deploy   -t dev -p e2-demo-west
databricks bundle run users_api -t dev -p e2-demo-west
```

On Databricks Apps the runtime injects credentials and resolves
`DATABRICKS_WAREHOUSE_ID` from the bundle bindings in `app.yaml` (`USERS_TABLE`
is a literal there) — no profile or env exports needed. On startup the app
ensures the table exists and seeds it if empty, so the deployed app is
populated without any manual data step.
