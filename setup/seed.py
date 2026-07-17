#!/usr/bin/env python3
"""Optional manual seeder — reset the users table to the sample data.

You normally DON'T need this: the app self-provisions on startup (creates the
table if missing, seeds it if empty — see app/src/bootstrap.py), so a fresh
`bundle deploy` + `bundle run` just works.

Use this script only to force a hard reset back to the seed state (drops the
table and recreates it), or to seed from your laptop before deploying:

    python3 setup/seed.py --profile <profile-name>            # reset + seed
    python3 setup/seed.py --profile <profile-name> --warehouse <id>

It reuses the app's bootstrap logic and SEED_ROWS, so there's a single source
of truth for the sample data. Target table/warehouse come from variables.yml.
"""

import argparse
import os
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
# Make the app package importable so we reuse bootstrap + config.
sys.path.insert(0, os.path.join(ROOT, "app"))


def load_vars() -> dict:
    """Read variables.yml defaults, then let BUNDLE_VAR_<name> env vars win.

    This mirrors how the Databricks bundle resolves variables, so the same
    .env exports drive both `setup/seed.py` and `databricks bundle deploy` —
    real ids never have to be committed to variables.yml.
    """
    with open(os.path.join(ROOT, "variables.yml")) as f:
        raw = yaml.safe_load(f)
    values = {k: v.get("default") for k, v in raw.get("variables", {}).items()}
    for k in values:
        override = os.environ.get(f"BUNDLE_VAR_{k}")
        if override:
            values[k] = override
    return values


def main() -> int:
    v = load_vars()
    table = f"{v['catalog']}.{v['schema']}.{v['table_name']}"

    ap = argparse.ArgumentParser(description="Reset + seed the users table.")
    ap.add_argument("--profile", help="Databricks CLI profile to auth with.")
    ap.add_argument("--warehouse", default=v.get("warehouse_id"),
                    help="SQL warehouse id (defaults to variables.yml).")
    ap.add_argument("--no-reset", action="store_true",
                    help="Seed only if empty instead of dropping first.")
    args = ap.parse_args()

    if args.profile:
        os.environ["DATABRICKS_CONFIG_PROFILE"] = args.profile
    # Point the app's config at the resolved target before importing it.
    os.environ["USERS_TABLE"] = table
    os.environ["DATABRICKS_WAREHOUSE_ID"] = args.warehouse

    from src import bootstrap  # noqa: E402 — after env is set

    print(f"{'Resetting' if not args.no_reset else 'Seeding'} {table} "
          f"on warehouse {args.warehouse} ...")
    bootstrap.ensure(reset=not args.no_reset)
    print("Done.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
