"""Regression tests for staff identity, revocation and history retention."""

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from src.middleware.rbac import get_authenticated_staff_info
from src.models.staff import approval_chains_table, seed_staff, staff
from src.models.workflow import WorkflowChangeRequest, WorkflowDefinition, WorkflowSignature, WorkflowVersion
from src.services.approval_service import get_approver
from src.services.auth_service import StaffAuthService
from src.services.db import engine


def test_inactive_staff_is_not_restored_by_seed():
    person = "staff_revocation_test"
    with engine.begin() as conn:
        conn.execute(staff.insert().values(staff_id=person, full_name="Test", role="staff_l1"))
    try:
        token, _ = StaffAuthService.issue_session(person, "staff_l1")
        assert get_authenticated_staff_info(f"Bearer {token}") == (person, "staff_l1")
        with engine.begin() as conn:
            conn.execute(staff.update().where(staff.c.staff_id == person).values(role="staff_l2"))
        assert get_authenticated_staff_info(f"Bearer {token}") == (person, "staff_l2")
        with engine.begin() as conn:
            conn.execute(staff.update().where(staff.c.staff_id == person).values(status="INACTIVE"))
            seed_staff(conn)
        assert get_approver(person) is None
        with pytest.raises(HTTPException) as error:
            get_authenticated_staff_info(f"Bearer {token}")
        assert error.value.status_code == 401
    finally:
        with engine.begin() as conn:
            conn.execute(staff.delete().where(staff.c.staff_id == person))


def test_both_histories_require_existing_staff():
    with engine.connect() as conn:
        if conn.dialect.name == "sqlite":
            assert conn.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1
        conn.execute(WorkflowDefinition.__table__.insert().values(workflow_id="fk-test", category="fk-test"))
        conn.execute(
            WorkflowVersion.__table__.insert().values(
                version_id="fk-test", workflow_id="fk-test", version=1, authored_by="nv_editor"
            )
        )
        conn.execute(
            WorkflowChangeRequest.__table__.insert().values(
                request_id="fk-test", version_id="fk-test", submitted_by="nv_editor", summary="test"
            )
        )
        for statement in (
            approval_chains_table.insert().values(approval_id="fk-test"),
            WorkflowSignature.__table__.insert().values(request_id="fk-test", role="staff_l4"),
        ):
            with pytest.raises(IntegrityError), conn.begin_nested():
                conn.execute(statement.values(approver_id="missing-staff-test"))
            conn.execute(statement.values(approver_id="nv_104"))
        with pytest.raises(IntegrityError), conn.begin_nested():
            conn.execute(staff.delete().where(staff.c.staff_id == "nv_104"))
        conn.rollback()
