"""0001 S1 database baseline: platform, ws and wp2 core (CL-11a)

Revision ID: 0001
Revises:
Compatibility: INITIAL
"""

from pathlib import Path

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parents[1] / "sql" / "0001_platform_ws_wp2_baseline.sql"


def upgrade() -> None:
    op.execute(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    raise RuntimeError("forward-only: create a forward-fix migration instead")
