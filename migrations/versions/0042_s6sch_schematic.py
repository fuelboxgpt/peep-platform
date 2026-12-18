"""0042 S6-SCH: electrical design repository sch.* (MOD-09, Part I.3), module role peep_sch, scaffolds never cited as
evidence (DR-021)

Revision ID: 0042
Revises: 0041
Compatibility: EXPAND (new role, new schema sch and tables, registry kinds, one CHECK widened, one trigger on wp2.trace_link)
"""

from pathlib import Path

from alembic import op

revision = "0042"
down_revision = "0041"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parents[1] / "sql" / "0042_s6sch_schematic.sql"


def upgrade() -> None:
    # raw psycopg cursor, no parameters: nothing in the SQL file is interpreted (PR-CL-11a-020)
    with op.get_bind().connection.dbapi_connection.cursor() as cur:
        cur.execute(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    raise RuntimeError("forward-only: create a forward-fix migration instead")
