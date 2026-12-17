"""Wallet confirmations and transaction-to-journal events."""

import sqlalchemy as sa

from alembic import op

revision = "007_wallet_trace"
down_revision = "006_merge_conv_intake"
branch_labels = None
depends_on = None


def upgrade():
    existing = set(sa.inspect(op.get_bind()).get_table_names())
    if "wallet_confirmation" not in existing:
        op.create_table(
            "wallet_confirmation",
            sa.Column("confirmation_id", sa.String(36), primary_key=True),
            sa.Column("owner_id", sa.String(), sa.ForeignKey("customer.customer_id"), nullable=False),
            sa.Column("session_hash", sa.String(64), nullable=False),
            sa.Column("payload_hash", sa.String(64), nullable=False),
            sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("confirmed_at", sa.DateTime(timezone=True)),
            sa.Column("intent_id", sa.String(), sa.ForeignKey("transfer_intent.intent_id"), unique=True),
        )
    if "movement_event" not in existing:
        op.create_table(
            "movement_event",
            sa.Column("tx_id", sa.String(), sa.ForeignKey("transaction.tx_id"), primary_key=True),
            sa.Column("intent_id", sa.String(), sa.ForeignKey("transfer_intent.intent_id"), nullable=False, index=True),
            sa.Column("journal_id", sa.String(36), unique=True),
            sa.Column("outcome", sa.String(32), nullable=False),
            sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        )


def downgrade():
    op.drop_table("movement_event")
    op.drop_table("wallet_confirmation")
