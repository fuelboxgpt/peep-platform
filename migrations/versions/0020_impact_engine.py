"""0020 Impact engine v1: wp5.run_input and wp5.stale_index (S3-IMP, DR-067)

Revision ID: 0020
Revises: 0016 (S3-COMP; the stack is linear: S3-PLAN 0014 → S3-COMP 0016 → S3-IMP 0020; PR-S3IMP-005)
Compatibility: EXPAND (new tables, triggers)
"""

from pathlib import Path

from alembic import op

revision = "0020"
down_revision = "0016"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parents[1] / "sql" / "0020_impact_engine.sql"


def upgrade() -> None:
    # raw psycopg cursor, no parameters: nothing in the SQL file is interpreted (PR-CL-11a-020)
    with op.get_bind().connection.dbapi_connection.cursor() as cur:
        cur.execute(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    raise RuntimeError("forward-only: create a forward-fix migration instead")
