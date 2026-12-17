"""Merge staff, transfer notices and wallet history without changing their existing revision IDs."""

revision = "008_merge_staff_transfer_wallet"
down_revision = ("007_staff_foreign_keys", "007_transfer_notice", "007_wallet_trace")
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
