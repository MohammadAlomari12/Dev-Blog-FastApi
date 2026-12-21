"""Add per-account token generations for logout revocation.

Revision ID: 71cd4a0b9f62
Revises: be4a74dec5d8
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "71cd4a0b9f62"
down_revision: Union[str, Sequence[str], None] = "be4a74dec5d8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "session_version",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
    )
    op.add_column(
        "authors",
        sa.Column(
            "session_version",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("authors", "session_version")
    op.drop_column("users", "session_version")
