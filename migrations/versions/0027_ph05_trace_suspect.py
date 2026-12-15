"""0027 PH-05 contract lock 2/3: trace links, suspect-link marking and re-confirmation, V-model tags (ADR-089 §2a, §4)

Revision ID: 0027
Revises: 0026 (PH-05-CONTRACT; linear: 0025 → 0026 → 0027 → 0028)
Compatibility: EXPAND (new tables, triggers)
"""

from pathlib import Path

from alembic import op

revision = "0027"
down_revision = "0026"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parents[1] / "sql" / "0027_ph05_trace_suspect.sql"


def upgrade() -> None:
    # raw psycopg cursor, no parameters: nothing in the SQL file is interpreted (PR-CL-11a-020)
    with op.get_bind().connection.dbapi_connection.cursor() as cur:
        cur.execute(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    raise RuntimeError("forward-only: create a forward-fix migration instead")
