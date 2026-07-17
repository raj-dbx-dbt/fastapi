"""Data access for the users table via the SQL Statement Execution API.

All statements run against the warehouse in DATABRICKS_WAREHOUSE_ID and use
named parameter markers (:name) so values are bound server-side rather than
string-interpolated. USERS_TABLE is a trusted config value (a UC identifier),
not user input, so it's the only thing formatted into the SQL text.

Locally, the Databricks SDK picks up the CLI profile via DATABRICKS_CONFIG_PROFILE
(or the DEFAULT profile). On Databricks Apps the runtime injects credentials, so
no profile is needed there.
"""

from datetime import datetime, timezone
from typing import Optional

from databricks.sdk import WorkspaceClient
from databricks.sdk.service.sql import StatementParameterListItem, StatementState

from .config import STATEMENT_TIMEOUT, USERS_TABLE, WAREHOUSE_ID

# Re-exported so main.py can log the binding without importing config too.
TABLE = USERS_TABLE

_w = WorkspaceClient()

# Columns selected, in order, wherever a full row is returned.
_COLS = "id, name, email, department, is_active, created_at, updated_at"


def _param(name: str, value) -> StatementParameterListItem:
    # None -> SQL NULL; everything else bound as a string and CAST in SQL as
    # needed. bool must become the SQL literals 'true'/'false'.
    if isinstance(value, bool):
        value = "true" if value else "false"
    return StatementParameterListItem(
        name=name, value=None if value is None else str(value)
    )


def _run(statement: str, params: Optional[list] = None):
    resp = _w.statement_execution.execute_statement(
        warehouse_id=WAREHOUSE_ID,
        statement=statement,
        parameters=params or [],
        wait_timeout=STATEMENT_TIMEOUT,
    )
    if resp.status and resp.status.state != StatementState.SUCCEEDED:
        msg = resp.status.error.message if resp.status.error else "unknown error"
        raise RuntimeError(f"SQL failed: {msg}")
    return resp


def _rows(resp) -> list[list]:
    if resp.result and resp.result.data_array:
        return resp.result.data_array
    return []


def _to_user(row: list) -> dict:
    return {
        # id comes back as a string over the wire; the API model coerces to int.
        "id": int(row[0]) if row[0] is not None else None,
        "name": row[1],
        "email": row[2],
        "department": row[3],
        "is_active": (str(row[4]).lower() == "true") if row[4] is not None else None,
        "created_at": row[5],
        "updated_at": row[6],
    }


def list_users(limit: int, offset: int, department: Optional[str]) -> list:
    where = ""
    params = []
    if department:
        where = "WHERE department = :department"
        params.append(_param("department", department))
    # LIMIT/OFFSET only accept integer literals, not string-bound parameters, so
    # they're coerced to int here and inlined. int() is the guard against
    # injection — a non-integer can never reach the SQL text. (FastAPI has
    # already bounded them via ge/le on the query params.)
    stmt = (
        f"SELECT {_COLS} FROM {TABLE} {where} "
        f"ORDER BY id LIMIT {int(limit)} OFFSET {int(offset)}"
    )
    return [_to_user(r) for r in _rows(_run(stmt, params))]


def get_user(user_id: int) -> Optional[dict]:
    stmt = f"SELECT {_COLS} FROM {TABLE} WHERE id = :id"
    rows = _rows(_run(stmt, [_param("id", user_id)]))
    return _to_user(rows[0]) if rows else None


def _next_id() -> int:
    # Ids are sequential integers. Next id = max(id) + 1, or 1 on an empty table.
    stmt = f"SELECT COALESCE(MAX(id), 0) + 1 FROM {TABLE}"
    rows = _rows(_run(stmt))
    return int(rows[0][0]) if rows else 1


def create_user(data: dict) -> dict:
    user_id = _next_id()
    now = datetime.now(timezone.utc).isoformat()
    stmt = (
        f"INSERT INTO {TABLE} (id, name, email, department, is_active, "
        f"created_at, updated_at) VALUES (CAST(:id AS BIGINT), :name, :email, "
        f":department, CAST(:is_active AS BOOLEAN), CAST(:created_at AS TIMESTAMP), "
        f"CAST(:updated_at AS TIMESTAMP))"
    )
    _run(
        stmt,
        [
            _param("id", user_id),
            _param("name", data["name"]),
            _param("email", data["email"]),
            _param("department", data.get("department")),
            _param("is_active", data.get("is_active", True)),
            _param("created_at", now),
            _param("updated_at", now),
        ],
    )
    return get_user(user_id)


def update_user(user_id: int, changes: dict) -> Optional[dict]:
    # Only the fields present in `changes` are written; updated_at always bumps.
    sets = []
    params = [_param("id", user_id)]
    col_cast = {
        "name": ":name",
        "email": ":email",
        "department": ":department",
        "is_active": "CAST(:is_active AS BOOLEAN)",
    }
    for col, marker in col_cast.items():
        if col in changes:
            sets.append(f"{col} = {marker}")
            params.append(_param(col, changes[col]))
    now = datetime.now(timezone.utc).isoformat()
    sets.append("updated_at = CAST(:updated_at AS TIMESTAMP)")
    params.append(_param("updated_at", now))

    stmt = f"UPDATE {TABLE} SET {', '.join(sets)} WHERE id = :id"
    _run(stmt, params)
    return get_user(user_id)


def delete_user(user_id: int) -> bool:
    if get_user(user_id) is None:
        return False
    _run(f"DELETE FROM {TABLE} WHERE id = :id", [_param("id", user_id)])
    return True
