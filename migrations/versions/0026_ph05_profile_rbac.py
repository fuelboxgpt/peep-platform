"""0026 PH-05 contract lock 1/3: compliance profile and ASIL level on the variant, membership roles (ADR-089 §4, ADR-090)

Revision ID: 0026
Revises: 0025 (S3-ST; linear: 0020 → 0023 → 0024 → 0025 → 0026)
Compatibility: EXPAND (defaulted/nullable columns, CHECKs, one trigger, two read helpers)
"""

from pathlib import Path

from alembic import op

revision = "0026"
down_revision = "0025"
branch_labels = None
depends_on = None

SQL = Path(__file__).resolve().parents[1] / "sql" / "0026_ph05_profile_rbac.sql"


def upgrade() -> None:
    # raw psycopg cursor, no parameters: nothing in the SQL file is interpreted (PR-CL-11a-020)
    with op.get_bind().connection.dbapi_connection.cursor() as cur:
        cur.execute(SQL.read_text(encoding="utf-8"))


def downgrade() -> None:
    raise RuntimeError("forward-only: create a forward-fix migration instead")
