"""Alembic environment. Migrations are raw SQL files under migrations/sql (Rev 3.0 M.9)."""

import os

from alembic import context
from sqlalchemy import create_engine, pool

url = os.environ.get("PEEP_DATABASE_URL") or context.config.get_main_option("sqlalchemy.url")
if not url:
    raise RuntimeError("PEEP_DATABASE_URL is not set")


def run_migrations_online() -> None:
    engine = create_engine(url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, transaction_per_migration=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    raise RuntimeError("offline mode is not supported; run against a database")
run_migrations_online()
