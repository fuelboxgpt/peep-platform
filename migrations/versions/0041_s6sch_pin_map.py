"""0041 S6-SCH: component pin maps and footprints (OI-150), knowledge package type SYMBOL_LIBRARY (MM-09.02)

Revision ID: 0041
Revises: 0039 (S6-BOM; rechained at the merge of task/S6-BOM, was 0031)
Compatibility: EXPAND (two new tables in comp, one CHECK widened by one value)
"""

from pathlib import Path

from alembic import op

revision = "0041"
down_revision = "0039"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parents[1] / "sql" / "0041_s6sch_pin_map.sql"


def upgrade() -> None:
    # raw psycopg cursor, no parameters: nothing in the SQL file is interpreted (PR-CL-11a-020)
    with op.get_bind().connection.dbapi_connection.cursor() as cur:
        cur.execute(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    raise RuntimeError("forward-only: create a forward-fix migration instead")
