"""0031 PH-05 stage review R1 fix round: the writer of a work product's ASIL change is one of its authors (A-53); a user
account's auth_mode is recorded once (A-56) — task PH-05-STAGE-R1-FIX1, owner answers of 2026-12-17

Revision ID: 0031
Revises: 0030 (linear: 0027 → 0028 → 0029 → 0030 → 0031)
Compatibility: EXPAND (a widened CHECK, two new triggers, author rows added for existing tag-change records)
"""

from pathlib import Path

from alembic import op

revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parents[1] / "sql" / "0031_ph05_stage_r1_fix1.sql"


def upgrade() -> None:
    # raw psycopg cursor, no parameters: nothing in the SQL file is interpreted (PR-CL-11a-020)
    with op.get_bind().connection.dbapi_connection.cursor() as cur:
        cur.execute(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    raise RuntimeError("forward-only: create a forward-fix migration instead")
