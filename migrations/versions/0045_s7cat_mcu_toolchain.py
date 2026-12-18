"""0045 S7-CAT: package type MCU_CATALOGUE and the toolchain registry fw.toolchain (MM-04.09, MM-10.09; ADR-114)

Revision ID: 0045
Revises: 0031 (S7-CAT starts from the head of dev/S7; the lead rechains this file at merge time)
Compatibility: EXPAND (a widened CHECK, a new schema and table)
"""

from pathlib import Path

from alembic import op

revision = "0045"
down_revision = "0031"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parents[1] / "sql" / "0045_s7cat_mcu_toolchain.sql"


def upgrade() -> None:
    # raw psycopg cursor, no parameters: nothing in the SQL file is interpreted (PR-CL-11a-020)
    with op.get_bind().connection.dbapi_connection.cursor() as cur:
        cur.execute(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    raise RuntimeError("forward-only: create a forward-fix migration instead")
