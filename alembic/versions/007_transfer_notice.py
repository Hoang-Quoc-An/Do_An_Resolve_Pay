"""Persist voluntary replies independently of financial proposals."""

import sqlalchemy as sa

from alembic import op

revision = "007_transfer_notice"
down_revision = "006_merge_conv_intake"


def upgrade():
    if sa.inspect(op.get_bind()).has_table("transfer_notice"):
        return
    op.create_table(
        "transfer_notice",
        sa.Column("tx_id", sa.String(), sa.ForeignKey("transaction.tx_id"), primary_key=True),
        sa.Column("ticket_id", sa.String(50), sa.ForeignKey("ticket.ticket_id"), nullable=False, unique=True),
        sa.Column("sender_id", sa.String(50), sa.ForeignKey("customer.customer_id"), nullable=False, index=True),
        sa.Column("recipient_id", sa.String(50), sa.ForeignKey("customer.customer_id"), nullable=False, index=True),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("answer", sa.String(12)),
        sa.Column("answered_at", sa.DateTime(timezone=True)),
    )


def downgrade():
    op.drop_table("transfer_notice")
