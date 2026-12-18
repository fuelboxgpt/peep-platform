"""0030 install command grants roles on a single-user install (role_change basis INSTALL_ROLES) — task
WP-05-001-CORE-FIX1, owner decision 2026-12-17

Revision ID: 0030
Revises: 0029 (linear: 0026 → 0027 → 0028 → 0029 → 0030)
Compatibility: EXPAND (a widened CHECK, a CHECK replaced by a wider one, a trigger function replaced with a new branch)
"""

from pathlib import Path

from alembic import op

revision = "0030"
down_revision = "0029"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parents[1] / "sql" / "0030_install_roles.sql"


def upgrade() -> None:
    # raw psycopg cursor, no parameters: nothing in the SQL file is interpreted (PR-CL-11a-020)
    with op.get_bind().connection.dbapi_connection.cursor() as cur:
        cur.execute(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    raise RuntimeError("forward-only: create a forward-fix migration instead")
