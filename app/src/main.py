"""FastAPI CRUD service over users.rajeev_buggaveeti.users.

Endpoints:
    GET    /healthz            liveness/readiness probe
    GET    /users             list (paginated, optional ?department=)
    GET    /users/{id}        fetch one
    POST   /users             create
    PATCH  /users/{id}        partial update
    DELETE /users/{id}        delete

Data access is in db.py; request/response shapes are in models.py.
"""

import logging
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_redoc_html
from fastapi.responses import HTMLResponse, JSONResponse

from . import bootstrap, db
from .models import User, UserCreate, UserUpdate

logging.basicConfig(level=logging.INFO)
# Also lift the app logger to INFO explicitly: under uvicorn the root config
# above may not apply, so set the level on our named logger directly so
# startup/bootstrap lines actually reach the app logs.
logger = logging.getLogger("users-api")
logger.setLevel(logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: log the binding, then self-provision the table + sample data so
    # the app works out of the box even on a brand-new deployment (create if
    # missing, seed only if empty — real data is never overwritten). A failure
    # here (e.g. missing schema privileges) is logged but does not stop the app
    # from serving, so the cause is visible in the logs rather than a crash loop.
    logger.info("users-api starting; table=%s warehouse=%s", db.TABLE, db.WAREHOUSE_ID)
    try:
        bootstrap.ensure()
    except Exception as exc:  # noqa: BLE001 — never let bootstrap crash startup
        logger.error("bootstrap failed (app will still serve): %s", exc)
    yield
    logger.info("users-api shutting down")


app = FastAPI(
    title="Users API",
    version="1.0.0",
    summary="CRUD over the users.rajeev_buggaveeti.users Delta table.",
    description=(
        "A FastAPI + Pydantic service that reads, creates, updates, and deletes "
        "rows in Unity Catalog via the SQL Statement Execution API."
    ),
    lifespan=lifespan,
    # Disable the built-in ReDoc: its default CDN asset is the unstable
    # redoc@next tag, which renders a blank page. A custom /redoc route below
    # serves a pinned ReDoc version instead. Swagger (/docs) is unaffected.
    redoc_url=None,
)

# Permissive CORS so the interactive docs and any front-end can call the API.
# Tighten allow_origins to known hosts before any real production use.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RuntimeError)
async def sql_error_handler(_request, exc: RuntimeError):
    # db.py raises RuntimeError on a failed statement. Log the detail, return a
    # clean 502 so a backend failure never leaks SQL internals to the caller.
    logger.error("data layer error: %s", exc)
    return JSONResponse(
        status_code=status.HTTP_502_BAD_GATEWAY,
        content={"detail": "data store error"},
    )


def get_existing_user(user_id: int) -> dict:
    """Dependency: load a user or 404. Shared by GET/PATCH/DELETE-by-id.

    Declaring user_id as int makes FastAPI validate the path param — a
    non-numeric id returns 422 before the handler runs.
    """
    user = db.get_user(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"user {user_id!r} not found",
        )
    return user


_LANDING_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Users API</title>
<style>
  :root { color-scheme: light dark; }
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
         max-width: 760px; margin: 3rem auto; padding: 0 1.25rem; line-height: 1.55; }
  h1 { margin-bottom: .25rem; }
  .sub { color: #6b7280; margin-top: 0; }
  h2 { margin-top: 2rem; font-size: 1.05rem; text-transform: uppercase; letter-spacing: .04em; color: #6b7280; }
  a { color: #2563eb; text-decoration: none; }
  a:hover { text-decoration: underline; }
  ul { padding-left: 0; list-style: none; }
  li { margin: .5rem 0; }
  code { background: rgba(127,127,127,.15); padding: .1rem .4rem; border-radius: 4px;
         font-size: .9em; }
  .method { display: inline-block; min-width: 3.6rem; font-weight: 600; font-size: .8rem; }
  .get { color: #059669; } .post { color: #2563eb; }
  .patch { color: #d97706; } .delete { color: #dc2626; }
  .card { border: 1px solid rgba(127,127,127,.25); border-radius: 10px; padding: 1rem 1.25rem;
          margin-top: 1rem; }
</style>
</head>
<body>
  <h1>Users API</h1>
  <p class="sub">FastAPI CRUD service over the <code>__TABLE__</code> Unity Catalog table.</p>

  <div class="card">
    <strong>Interactive docs</strong> — the easiest way to explore and try requests:
    <ul>
      <li><a href="docs">/docs</a> — Swagger UI (Try it out &amp; Execute)</li>
      <li><a href="redoc">/redoc</a> — clean reference documentation</li>
      <li><a href="openapi.json">/openapi.json</a> — raw OpenAPI schema</li>
    </ul>
  </div>

  <h2>Endpoints</h2>
  <ul>
    <li><span class="method get">GET</span> <a href="healthz">/healthz</a> — health check</li>
    <li><span class="method get">GET</span> <a href="users?limit=10">/users</a> — list users
        (<a href="users?limit=5">?limit=5</a>, <a href="users?department=Data">?department=Data</a>)</li>
    <li><span class="method get">GET</span> <a href="users/1">/users/1</a> — fetch one user</li>
    <li><span class="method post">POST</span> <code>/users</code> — create a user (use <a href="docs">/docs</a>)</li>
    <li><span class="method patch">PATCH</span> <code>/users/{id}</code> — update a user (use <a href="docs">/docs</a>)</li>
    <li><span class="method delete">DELETE</span> <code>/users/{id}</code> — delete a user (use <a href="docs">/docs</a>)</li>
  </ul>

  <p class="sub">Links above use relative paths, so they work whether the app is
  served at a domain root or behind a path prefix.</p>
</body>
</html>"""


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
def index() -> str:
    # Landing page so first-time visitors hitting the root URL get a map of the
    # API instead of a 404. Links are relative so they resolve correctly behind
    # the Databricks Apps path as well as at localhost root.
    return _LANDING_HTML.replace("__TABLE__", db.TABLE)


@app.get("/redoc", include_in_schema=False)
def redoc_html():
    # Serve ReDoc from a pinned version rather than FastAPI's default
    # redoc@next, which currently ships a broken bundle (blank page).
    return get_redoc_html(
        openapi_url=app.openapi_url,
        title=f"{app.title} — ReDoc",
        redoc_js_url="https://cdn.jsdelivr.net/npm/redoc@2.1.5/bundles/redoc.standalone.js",
    )


@app.get("/healthz", tags=["meta"], summary="Health check")
def healthz() -> dict:
    return {"status": "ok"}


@app.get("/users", response_model=List[User], tags=["users"])
def list_users(
    limit: int = Query(50, ge=1, le=500, description="Max rows to return."),
    offset: int = Query(0, ge=0, description="Rows to skip (pagination)."),
    department: Optional[str] = Query(None, description="Filter by department."),
) -> list:
    return db.list_users(limit=limit, offset=offset, department=department)


@app.get("/users/{user_id}", response_model=User, tags=["users"])
def get_user(user: dict = Depends(get_existing_user)) -> dict:
    return user


@app.post(
    "/users",
    response_model=User,
    status_code=status.HTTP_201_CREATED,
    tags=["users"],
)
def create_user(payload: UserCreate) -> dict:
    # id is a sequential integer assigned by the data layer (max + 1).
    return db.create_user(payload.model_dump())


@app.patch("/users/{user_id}", response_model=User, tags=["users"])
def update_user(
    payload: UserUpdate,
    user: dict = Depends(get_existing_user),
) -> dict:
    # exclude_unset: only fields the caller actually sent are changed.
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="no fields to update",
        )
    return db.update_user(user["id"], changes)


@app.delete(
    "/users/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["users"],
)
def delete_user(user: dict = Depends(get_existing_user)) -> None:
    db.delete_user(user["id"])
