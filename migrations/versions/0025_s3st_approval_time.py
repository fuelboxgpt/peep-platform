"""0025 An approved component revision records its approval time (S3-ST, leftover PR-S3COMP-023)

Revision ID: 0025
Revises: 0024 (S3-SEL; linear: 0014 → 0016 → 0020 → 0023 → 0024 → 0025)
Compatibility: EXPAND (one CHECK constraint)
"""

from pathlib import Path

from alembic import op

revision = "0025"
down_revision = "0024"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parents[1] / "sql" / "0025_s3st_approval_time.sql"


def upgrade() -> None:
    # raw psycopg cursor, no parameters: nothing in the SQL file is interpreted (PR-CL-11a-020)
    with op.get_bind().connection.dbapi_connection.cursor() as cur:
        cur.execute(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    raise RuntimeError("forward-only: create a forward-fix migration instead")
