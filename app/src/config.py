"""Single place for the app's runtime settings.

On Databricks Apps these come from the bundle bindings in app.yaml
(DATABRICKS_WAREHOUSE_ID, USERS_TABLE). Locally they fall back to the defaults
below, or whatever you export in your shell. Change the defaults here if you
run outside the bundle and don't want to set env vars every time.
"""

import os

# SQL warehouse the CRUD statements run against.
WAREHOUSE_ID: str = os.environ.get("DATABRICKS_WAREHOUSE_ID", "75fd8278393d07eb")

# Fully-qualified UC table backing the API.
USERS_TABLE: str = os.environ.get("USERS_TABLE", "users.rajeev_buggaveeti.users")

# How long to wait synchronously for a statement before erroring.
STATEMENT_TIMEOUT: str = os.environ.get("STATEMENT_TIMEOUT", "30s")
