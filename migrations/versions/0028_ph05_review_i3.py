"""0028 PH-05 contract lock 3/3: review rounds, findings, approval records with I3 independence (ADR-089 §2, §4, §8)

Revision ID: 0028
Revises: 0027 (PH-05-CONTRACT; linear: 0025 → 0026 → 0027 → 0028)
Compatibility: EXPAND (new tables, triggers)
"""

from pathlib import Path

from alembic import op

revision = "0028"
down_revision = "0027"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parents[1] / "sql" / "0028_ph05_review_i3.sql"


def upgrade() -> None:
    # raw psycopg cursor, no parameters: nothing in the SQL file is interpreted (PR-CL-11a-020)
    with op.get_bind().connection.dbapi_connection.cursor() as cur:
        cur.execute(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    raise RuntimeError("forward-only: create a forward-fix migration instead")
