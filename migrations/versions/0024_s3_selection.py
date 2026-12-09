"""0024 Component selection records: selection report, candidate evaluation, selection decision (S3-SEL, DR-072)

Revision ID: 0024
Revises: 0023 (S3-ENV; linear: 0014 → 0016 → 0020 → 0023 → 0024)
Compatibility: EXPAND (three new tables in schema comp)
"""

from pathlib import Path

from alembic import op

revision = "0024"
down_revision = "0023"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parents[1] / "sql" / "0024_s3_selection.sql"


def upgrade() -> None:
    # raw psycopg cursor, no parameters: nothing in the SQL file is interpreted (PR-CL-11a-020)
    with op.get_bind().connection.dbapi_connection.cursor() as cur:
        cur.execute(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    raise RuntimeError("forward-only: create a forward-fix migration instead")
