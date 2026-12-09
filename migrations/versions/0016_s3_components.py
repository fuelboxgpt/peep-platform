"""0016 S3-COMP: component library, component assignments, lockfile section D, topology rule instances (DR-066)

Revision ID: 0016
Revises: 0014 (0015 is reserved for a parallel S3-PLAN fix branch; when it merges, set down_revision to "0015")
Compatibility: EXPAND (new schema comp, new tables, new columns)
"""

from pathlib import Path

from alembic import op

revision = "0016"
down_revision = "0014"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parents[1] / "sql" / "0016_s3_components.sql"


def upgrade() -> None:
    # raw psycopg cursor, no parameters: nothing in the SQL file is interpreted (PR-CL-11a-020)
    with op.get_bind().connection.dbapi_connection.cursor() as cur:
        cur.execute(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    raise RuntimeError("forward-only: create a forward-fix migration instead")
