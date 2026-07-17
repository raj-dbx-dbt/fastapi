"""Single place for the app's runtime settings.

On Databricks Apps these come from the bundle bindings in app.yaml
(DATABRICKS_WAREHOUSE_ID, USERS_TABLE). Locally, set them via env vars (see
.env.example) — the placeholders below are only fallbacks so the module imports
without a configured environment; they are NOT valid targets to run against.
"""

import os

# SQL warehouse the CRUD statements run against. Set DATABRICKS_WAREHOUSE_ID.
WAREHOUSE_ID: str = os.environ.get("DATABRICKS_WAREHOUSE_ID", "<your-warehouse-id>")

# Fully-qualified UC table backing the API. Set USERS_TABLE=<catalog>.<schema>.users.
USERS_TABLE: str = os.environ.get("USERS_TABLE", "main.default.users")

# How long to wait synchronously for a statement before erroring.
STATEMENT_TIMEOUT: str = os.environ.get("STATEMENT_TIMEOUT", "30s")
