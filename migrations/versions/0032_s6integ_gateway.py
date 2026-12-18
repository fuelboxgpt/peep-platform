"""0032 S6-INTEG: integration gateway (MOD-16) and the Q.5 file pipeline — schema integ, role peep_integ (ADR-096)

Revision ID: 0032
Revises: 0031
Compatibility: EXPAND (new role, schema and tables)
"""

from pathlib import Path

from alembic import op

revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parents[1] / "sql" / "0032_s6integ_gateway.sql"


def upgrade() -> None:
    # raw psycopg cursor, no parameters: nothing in the SQL file is interpreted (PR-CL-11a-020)
    with op.get_bind().connection.dbapi_connection.cursor() as cur:
        cur.execute(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    raise RuntimeError("forward-only: create a forward-fix migration instead")
