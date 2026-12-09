"""0023 Generated operating points: envelope generation specification and context generation record (S3-ENV, DR-071)

Revision ID: 0023
Revises: 0020 (S3-IMP; linear: 0014 → 0016 → 0020 → 0023)
Compatibility: EXPAND (two nullable columns, checks, one index)
"""

from pathlib import Path

from alembic import op

revision = "0023"
down_revision = "0020"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parents[1] / "sql" / "0023_envelope_generation.sql"


def upgrade() -> None:
    # raw psycopg cursor, no parameters: nothing in the SQL file is interpreted (PR-CL-11a-020)
    with op.get_bind().connection.dbapi_connection.cursor() as cur:
        cur.execute(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    raise RuntimeError("forward-only: create a forward-fix migration instead")
