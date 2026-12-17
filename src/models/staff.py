"""Persistent staff directory and financial approval history."""

import json
from pathlib import Path

from sqlalchemy import CheckConstraint, Column, Float, ForeignKey, String, Table, Text, select
from sqlalchemy.engine import Connection

from src.models.approval import ApproverRole
from src.services.db import Base

staff = Table(
    "staff",
    Base.metadata,
    Column("staff_id", String(128), primary_key=True),
    Column("full_name", String(255), nullable=False),
    Column("role", String(64), nullable=False),
    Column("status", String(20), nullable=False, server_default="ACTIVE"),
    CheckConstraint("status IN ('ACTIVE', 'INACTIVE')", name="ck_staff_status"),
)

approval_chains_table = Table(
    "approval_chains",
    Base.metadata,
    Column("approval_id", String, primary_key=True),
    Column("proposal_id", String),
    Column("tier", String),
    Column(
        "approver_id",
        String(128),
        ForeignKey("staff.staff_id", name="fk_approval_chains_staff", ondelete="RESTRICT"),
        nullable=False,
    ),
    Column("decision", String),
    Column("note", Text),
    Column("amount_before", Float),
    Column("amount_after", Float),
    Column("decided_at", String),
)


def seed_staff(connection: Connection) -> None:
    """Populate an empty directory once. Never override roles or reactivate staff."""
    if connection.scalar(select(staff.c.staff_id).limit(1)) is not None:
        return
    path = Path(__file__).resolve().parents[2] / "data" / "seed_approvers.json"
    rows = [
        dict(staff_id=item["approver_id"], full_name=item["full_name"], role=ApproverRole(item["role"]).value)
        for item in json.loads(path.read_text(encoding="utf-8"))
    ]
    from sqlalchemy.dialects.postgresql import insert as pg_insert
    from sqlalchemy.dialects.sqlite import insert as sqlite_insert

    insert = pg_insert if connection.dialect.name == "postgresql" else sqlite_insert
    connection.execute(insert(staff).on_conflict_do_nothing(index_elements=["staff_id"]), rows)
