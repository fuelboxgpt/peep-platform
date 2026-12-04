"""0001 S1 database baseline: platform, ws and wp2 core (CL-11a)

Revision ID: 0001
Revises:
Compatibility: INITIAL
"""

from pathlib import Path

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parents[1] / "sql" / "0001_platform_ws_wp2_baseline.sql"


def upgrade() -> None:
    # Executed on the raw psycopg cursor with no parameters, inside Alembic's transaction: neither ':name'
    # (SQLAlchemy text) nor '%' (driver placeholders) in the SQL file is interpreted (PR-CL-11a-020).
    # psycopg runs a parameterless multi-statement string in one call.
    with op.get_bind().connection.dbapi_connection.cursor() as cur:
        cur.execute(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    raise RuntimeError("forward-only: create a forward-fix migration instead")
