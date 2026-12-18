"""0029 PH-05 amendment A1 (ADR-092 §3): revision profile pin, derived review authors, role administration, people,
SEooC assumptions of use — written by WP-05-001-CORE fix round 1

Revision ID: 0029
Revises: 0028 (linear: 0025 → 0026 → 0027 → 0028 → 0029)
Compatibility: EXPAND (nullable columns, new tables, replaced trigger functions, one widened CHECK)
"""

from pathlib import Path

from alembic import op

revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parents[1] / "sql" / "0029_ph05_a1_core.sql"


def upgrade() -> None:
    # raw psycopg cursor, no parameters: nothing in the SQL file is interpreted (PR-CL-11a-020)
    with op.get_bind().connection.dbapi_connection.cursor() as cur:
        cur.execute(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    raise RuntimeError("forward-only: create a forward-fix migration instead")
