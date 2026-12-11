"""Initial schema: Users and Devices.

Revision ID: 0001_initial
Revises:
Create Date: 2026-01-01
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "Users",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        # Telegram ids do not fit into a 32-bit INTEGER.
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("tag", sa.String(length=64), nullable=True),
        sa.Column("devices", postgresql.ARRAY(sa.Integer()), server_default="{}", nullable=False),
        sa.Column("device_counter", sa.Integer(), server_default="0", nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("create_time", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_Users_user_id", "Users", ["user_id"], unique=True)

    op.create_table(
        "Devices",
        sa.Column("device_id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), server_default="", nullable=False),
        sa.Column("address", sa.String(length=255), nullable=False),
        sa.Column("active", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("create_time", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("device_id"),
    )
    op.create_index("ix_Devices_address", "Devices", ["address"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_Devices_address", table_name="Devices")
    op.drop_table("Devices")
    op.drop_index("ix_Users_user_id", table_name="Users")
    op.drop_table("Users")
