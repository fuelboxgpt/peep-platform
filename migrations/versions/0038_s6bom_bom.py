"""0038 S6-BOM: BOM module data, part 1 (role peep_bom, schema bom, BOM, items, lines, effectivity, alternates, records)

Revision ID: 0038
Revises: 0031 (the head of dev/S6 at the start; the lead rechains at merge time if another stream merged first)
Compatibility: EXPAND (new role, new schema and tables)
"""

from pathlib import Path

from alembic import op

revision = "0038"
down_revision = "0031"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parents[1] / "sql" / "0038_s6bom_bom.sql"


def upgrade() -> None:
    # raw psycopg cursor, no parameters: nothing in the SQL file is interpreted (PR-CL-11a-020)
    with op.get_bind().connection.dbapi_connection.cursor() as cur:
        cur.execute(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    raise RuntimeError("forward-only: create a forward-fix migration instead")
