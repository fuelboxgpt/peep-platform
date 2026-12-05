"""${message}

Revision ID: ${up_revision}
Revises: ${down_revision | comma,n}
Compatibility: <INITIAL | EXPAND | CONTRACT>
"""

revision = ${repr(up_revision)}
down_revision = ${repr(down_revision)}
branch_labels = None
depends_on = None


def upgrade() -> None:
    ...


def downgrade() -> None:
    raise RuntimeError("forward-only: create a forward-fix migration instead")
