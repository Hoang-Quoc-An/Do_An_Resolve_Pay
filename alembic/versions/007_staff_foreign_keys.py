"""Link financial decisions and workflow signatures to the staff directory."""

import sqlalchemy as sa

from alembic import op
from src.models.staff import approval_chains_table, seed_staff, staff

revision = "007_staff_foreign_keys"
down_revision = "006_merge_conv_intake"
branch_labels = None
depends_on = None

TABLES = ("approval_chains", "workflow_signature")


def upgrade() -> None:
    bind = op.get_bind()
    staff.create(bind, checkfirst=True)
    seed_staff(bind)
    # Older installations created the financial history at application startup.
    approval_chains_table.create(bind, checkfirst=True)
    inspector = sa.inspect(bind)
    for table in TABLES:
        history = sa.table(table, sa.column("approver_id"))
        invalid = bind.execute(
            sa.select(history.c.approver_id)
            .where(
                history.c.approver_id.is_(None)
                | history.c.approver_id.not_in(sa.select(staff.c.staff_id))
                | (sa.func.length(history.c.approver_id) > 128)
            )
            .limit(1)
        ).first()
        if invalid is not None:
            raise RuntimeError(f"Resolve missing or invalid staff ID in {table}: {invalid[0]!r}")
    for table in TABLES:
        if any(
            fk["constrained_columns"] == ["approver_id"] and fk["referred_table"] == "staff"
            for fk in inspector.get_foreign_keys(table)
        ):
            continue
        with op.batch_alter_table(table) as batch:
            if table == "approval_chains":
                batch.alter_column("approver_id", existing_type=sa.String(), type_=sa.String(128), nullable=False)
            batch.create_foreign_key(f"fk_{table}_staff", "staff", ["approver_id"], ["staff_id"], ondelete="RESTRICT")


def downgrade() -> None:
    for table in TABLES:
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(f"fk_{table}_staff", type_="foreignkey")
            if table == "approval_chains":
                batch.alter_column("approver_id", existing_type=sa.String(128), type_=sa.String(), nullable=True)
    op.drop_table("staff")
