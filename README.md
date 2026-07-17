# users-api

A **FastAPI + Pydantic CRUD service** over a Unity Catalog `users` table,
packaged as a **Databricks Asset Bundle** and deployed as a **Databricks App**.
Data access goes through the SQL Statement Execution API against a SQL warehouse.

The app is self-provisioning: on startup it creates its table if missing, seeds
sample data if the table is empty, and re-grants itself write access — so a
fresh `bundle deploy` comes up fully working, with no manual data step.

Once deployed, the app is reachable at
`https://users-api-<workspace-id>.<region>.databricksapps.com/` (the exact URL
is printed by `bundle run`).

---

## Two ways to run it

The **same app code** runs in both places — the only difference is auth and
where config comes from.

| | Local | Databricks App |
| --- | --- | --- |
| **Use it for** | development, quick iteration | sharing, production, always-on |
| **Auth** | your CLI profile | app service principal (injected) |
| **Config from** | env vars (see [Run locally](#run-locally)) | bundle bindings in `app.yaml` |
| **How** | `uvicorn src.main:app` | `databricks bundle deploy` + `run` |

- **Just want to try it / develop?** → jump to [Run locally](#run-locally).
- **Want a hosted URL?** → follow [Deploy to Databricks](#deploy-to-databricks-in-4-steps).

Either way it hits the same warehouse + table, so data is shared between them.

---

## Prerequisites

1. **Databricks CLI** (v0.240+) — <https://docs.databricks.com/dev-tools/cli/install.html>
2. **A CLI profile** authenticated to your workspace:
   ```bash
   databricks auth login --host https://<your-workspace-host> --profile <profile-name>
   ```
3. **A running SQL warehouse** in that workspace (grab its id from
   *SQL Warehouses* in the UI, or `databricks warehouses list -p <profile>`).
4. **A Unity Catalog schema** you can create tables in
   (e.g. `main.default`, or your own `catalog.schema`).
5. **Python 3.9+** — only needed to run locally or to run `setup/seed.py`.

---

## Deploy to Databricks in 4 steps

Replace `<profile-name>` below with your own CLI profile from the prerequisites.
The workspace host comes from that profile — it is **not** stored in the repo.

### 1. Set your config

The committed `variables.yml` and `app.yaml` hold placeholders, not real ids.
Copy the env template and fill in your values (`.env` is gitignored):

```bash
cp .env.example .env
# edit .env: profile name, warehouse id, catalog, schema
set -a && source .env && set +a       # load into your shell
```

`.env` drives **both** the local run and the bundle deploy (via `BUNDLE_VAR_*`),
so you never commit real ids. One thing the bundle can't read from env: the
`USERS_TABLE` literal in `app.yaml` — set that to your `<catalog>.<schema>.users`
before deploying.

*(Alternatively, just edit the `default:` values in `variables.yml` and
`app.yaml` directly if you don't mind them living in the file.)*

### 2. Create the table (first time only)

The bundle grants the app write access on the **table**, which Databricks
requires to already exist. This one command creates and seeds it:

```bash
python3 setup/seed.py --profile <profile-name>
```

After the first deploy you never need this again — the app maintains the table
itself on every startup.

### 3. Deploy and start the app

```bash
databricks bundle validate -t dev -p <profile-name>   # sanity-check config
databricks bundle deploy   -t dev -p <profile-name>   # upload + create the app
databricks bundle run users_api -t dev -p <profile-name>   # start it
```

The final command prints the app URL, e.g.
`https://users-api-<workspace-id>.<region>.databricksapps.com`.

### 4. Verify

Open the app URL in your browser (you'll sign in with your workspace login):

- **`/`** — landing page linking to everything
- **`/docs`** — Swagger UI: click any endpoint → *Try it out* → *Execute*
- **`/users`** — should return the 20 seeded rows

That's it. To ship to another environment, add a `test` / `prod` target in
`databricks.yml` with its own variables and deploy with `-t test` / `-t prod`.

---

## How it works

```
Browser ──HTTP──► Databricks App (FastAPI, uvicorn)
                        │
                        │ SQL Statement Execution API
                        ▼
                  SQL Warehouse ──► Unity Catalog table (Delta)
```

- **`app/src/main.py`** — FastAPI app: routes, validation, error handling, and a
  startup hook (`lifespan`) that runs the self-provisioning bootstrap.
- **`app/src/bootstrap.py`** — on startup: `CREATE TABLE IF NOT EXISTS`, seed
  sample rows **only if the table is empty** (real data is never overwritten),
  and re-grant the app's service principal `SELECT + MODIFY` so writes keep
  working even if a grant was lost. `SEED_ROWS` here is the single source of
  truth for the sample data.
- **`app/src/db.py`** — the data layer. Every value is bound with named SQL
  parameters (`:id`, `:name`, …), so it's injection-safe.
- **`app/src/models.py`** — Pydantic models that validate every request and
  response.
- **Auth** — locally the Databricks SDK uses your CLI profile; on Databricks
  Apps the runtime injects the app service principal's credentials. Same code,
  both places.

> **Ownership note:** for the startup self-grant to succeed, the app's service
> principal must own the table. The provided deployment transferred ownership to
> it (`ALTER TABLE … OWNER TO <app-sp>`). If you keep yourself as owner instead,
> the self-grant simply no-ops and the bundle's `MODIFY` grant covers writes.

---

## Project layout

```
users-api/
├── .env.example              # ← copy to .env, fill in profile/warehouse/catalog/schema
├── variables.yml             # bundle variables (placeholders; overridden by BUNDLE_VAR_* / .env)
├── databricks.yml            # bundle: app resource + warehouse/table grant, dev target
├── setup/
│   ├── seed.py               # one-time table create / manual reset (reuses bootstrap)
│   └── seed.sql              # same sample rows as SQL, for running by hand
└── app/
    ├── app.yaml              # Databricks App runtime: uvicorn command + env wiring
    ├── requirements.txt      # fastapi, uvicorn, pydantic, databricks-sdk
    └── src/
        ├── config.py         # app-side settings (warehouse, table, timeout)
        ├── main.py           # FastAPI app: routes, deps, error handling, lifespan
        ├── bootstrap.py      # startup: create table, seed if empty, self-grant
        ├── models.py         # Pydantic models: User / UserCreate / UserUpdate
        └── db.py             # SQL Statement Execution API data layer (parameterized)
```

---

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/` | landing page (links to docs + endpoints) |
| GET | `/healthz` | health check → `{"status":"ok"}` |
| GET | `/users?limit=&offset=&department=` | list (paginated, optional filter) |
| GET | `/users/{id}` | fetch one (404 if missing) |
| POST | `/users` | create (201) |
| PATCH | `/users/{id}` | partial update — only sent fields change |
| DELETE | `/users/{id}` | delete (204) |

Interactive docs at **`/docs`** (Swagger) and **`/redoc`**.

### Table schema

`<catalog>.<schema>.users`

| Column | Type | Notes |
| --- | --- | --- |
| `id` | BIGINT | sequential: seed rows 1–20; new rows get `max(id)+1` |
| `name` | STRING | required |
| `email` | STRING | required (regex-validated) |
| `department` | STRING | nullable |
| `is_active` | BOOLEAN | defaults to true |
| `created_at` | TIMESTAMP | server-set on create |
| `updated_at` | TIMESTAMP | bumped on every update |

Sample data models a small fictional company ("Northwind Analytics") across 8
departments, with **2 intentionally inactive** users so the `?department=`
filter and `is_active` handling are demonstrable immediately.

---

## Run locally

Runs the exact same app code as the deployed version, authenticated with your
CLI profile, against the same warehouse + table. On startup it self-provisions
the table and seeds it, so a local run works even before you deploy.

```bash
# 1. Config (once): copy the template and fill in your values
cp .env.example .env          # then edit: profile, warehouse id, catalog.schema.users
set -a && source .env && set +a

# 2. Install deps
cd app
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 3. Run
uvicorn src.main:app --reload --port 8000
# open http://localhost:8000  (landing page → /docs, /users, ...)
```

The values come from `.env` via `app/src/config.py` — no code changes needed.
Prefer explicit exports? Set `DATABRICKS_CONFIG_PROFILE`, `DATABRICKS_WAREHOUSE_ID`,
and `USERS_TABLE` directly instead of sourcing `.env`.

---

## Reset the sample data

You normally don't need this (the app self-seeds), but to force the table back
to the 20 seed rows:

```bash
python3 setup/seed.py --profile <profile-name>            # reset to seed data
python3 setup/seed.py --profile <profile-name> --no-reset # seed only if empty
```

---

## Troubleshooting

| Symptom | Cause / fix |
| --- | --- |
| `bundle deploy` fails granting on the table | The table doesn't exist yet — run step 2 (`setup/seed.py`) first. |
| `502 {"detail":"data store error"}` on writes | The app SP lost `MODIFY`. Restart the app (`bundle run …`) — the startup self-grant restores it. |
| `/users` returns `[]` | Table is empty and startup seeding didn't run — check app logs (`databricks apps logs users-api -p <profile>`). |
| `/redoc` is blank | Fixed here by pinning ReDoc; if you changed it, avoid the `redoc@next` CDN tag. |
| Blank/looping app | `databricks apps logs users-api -p <profile>` shows startup + bootstrap lines. |
