"""0006 S1 rework after the independent S1 pre-review (S1-R)

Revision ID: 0006
Revises: 0005
Compatibility: CONTRACT (instance tables), EXPAND otherwise
"""

from pathlib import Path

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parents[1] / "sql" / "0006_s1_rework.sql"


def upgrade() -> None:
    # raw psycopg cursor, no parameters: nothing in the SQL file is interpreted (PR-CL-11a-020)
    with op.get_bind().connection.dbapi_connection.cursor() as cur:
        cur.execute(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    raise RuntimeError("forward-only: create a forward-fix migration instead")
