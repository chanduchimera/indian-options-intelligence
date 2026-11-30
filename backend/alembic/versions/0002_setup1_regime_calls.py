"""Setup 1 regime, calls, evaluations, alerts, strategy config.

Revision ID: 0002_setup1
Revises: 0001_m1_auth
Create Date: 2026-11-30
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_setup1"
down_revision: Union[str, None] = "0001_m1_auth"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # create_all on startup covers SQLite agent; this revision documents Postgres path
    op.create_table(
        "strategy_configs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("strategy_id", sa.String(length=64), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("params_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("strategy_id", "version", name="uq_strategy_version"),
    )
    op.create_table(
        "market_snapshots",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("instrument", sa.String(length=32), nullable=False),
        sa.Column("data_source", sa.Enum("mock", "fixture", "kite", "secondary", "unavailable", name="datasourcelkind"), nullable=False),
        sa.Column("provider_ts", sa.DateTime(timezone=True), nullable=True),
        sa.Column("exchange_ts", sa.DateTime(timezone=True), nullable=True),
        sa.Column("received_ts", sa.DateTime(timezone=True), nullable=False),
        sa.Column("quality_json", sa.Text(), nullable=False),
        sa.Column("payload_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_market_snapshots_instrument", "market_snapshots", ["instrument"])


def downgrade() -> None:
    op.drop_index("ix_market_snapshots_instrument", table_name="market_snapshots")
    op.drop_table("market_snapshots")
    op.drop_table("strategy_configs")
    op.execute("DROP TYPE IF EXISTS datasourcelkind")
