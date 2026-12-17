from hmac import compare_digest

from fastapi import APIRouter, Header, HTTPException, status
from sqlalchemy import select

from src.config import get_settings
from src.middleware.rbac import ROLE_LEVELS, resolve_approver_credential
from src.models.auth import (
    AuthVerifyRequest,
    AuthVerifyResponse,
    StaffLoginRequest,
    StaffProfile,
    StaffSessionResponse,
)
from src.models.customer import Customer
from src.services.auth_service import AuthService, StaffAuthService
from src.services.db import SessionLocal

router = APIRouter(prefix="/auth", tags=["Authentication"])

# Role → cấp phê duyệt cao nhất mà nhân viên được thao tác.
_ROLE_TIER: dict[str, str] = {
    "staff_l1": "L1",
    "staff_l2": "L2",
    "staff_l3": "L3",
    "staff_l4": "L4",
    "security_officer": "L4",
}

# Backwards-compatible aliases used by existing consumers/tests.  The source of
# truth is AuthService; sessions themselves are signed JWTs and need no cache.
login_attempts = AuthService.login_attempts
login_locked_until = AuthService.login_locked_until
active_sessions: dict[str, dict[str, str]] = {}


def _error(code: str, http_status: int) -> HTTPException:
    return HTTPException(http_status, detail={"error_code": code, "message": code})


@router.post("/verify", response_model=AuthVerifyResponse)
async def verify_auth(request: AuthVerifyRequest) -> AuthVerifyResponse:
    """Verify a registered customer and issue a signed session."""
    if AuthService.is_locked(request.phone_number):
        raise _error("TOO_MANY_ATTEMPTS", status.HTTP_429_TOO_MANY_REQUESTS)
    with SessionLocal() as session:
        customer = session.execute(
            select(Customer.customer_id, Customer.full_name).where(Customer.phone_number == request.phone_number)
        ).one_or_none()
    valid = compare_digest(request.password.get_secret_value().encode(), get_settings().customer_password.encode())
    if not valid or customer is None:
        AuthService.record_login_attempt(request.phone_number)
        raise _error("INVALID_CUSTOMER_CREDENTIALS", status.HTTP_401_UNAUTHORIZED)

    customer_id = customer.customer_id
    AuthService.clear_attempts(request.phone_number)
    token = AuthService.issue_session(customer_id)
    payload = AuthService.decode_session_token(token)
    active_sessions[token] = {"authenticated_user_id": customer_id, "expires_at": payload["expires_at"]}
    return AuthVerifyResponse(
        authenticated_user_id=customer_id,
        session_token=token,
        expires_at=payload["expires_at"],
        full_name=customer.full_name,
    )


def _staff_profile(approver_id: str) -> StaffProfile:
    """Dựng hồ sơ nhân viên từ bảng approver, kèm cấp duyệt tương ứng."""
    from src.services.approval_service import get_approver

    approver = get_approver(approver_id)
    if approver is None:
        raise _error("UNKNOWN_APPROVER", status.HTTP_401_UNAUTHORIZED)
    role = approver.role.value
    return StaffProfile(
        approver_id=approver.approver_id,
        full_name=approver.full_name,
        role=role,
        tier=_ROLE_TIER.get(role, "L1"),
        role_level=ROLE_LEVELS.get(role, 0),
    )


@router.post("/staff/login", response_model=StaffSessionResponse)
async def staff_login(request: StaffLoginRequest) -> StaffSessionResponse:
    """Đăng nhập cổng nhân viên và phát hành staff session token đã ký."""
    if request.passcode != get_settings().staff_portal_passcode:
        raise _error("INVALID_STAFF_CREDENTIALS", status.HTTP_401_UNAUTHORIZED)

    profile = _staff_profile(request.approver_id.strip())
    token, expires_at = StaffAuthService.issue_session(profile.approver_id, profile.role)
    return StaffSessionResponse(profile=profile, session_token=token, expires_at=expires_at)


@router.get("/staff/me", response_model=StaffProfile)
async def staff_me(authorization: str | None = Header(None)) -> StaffProfile:
    """Trả hồ sơ nhân viên gắn với staff session token hiện tại."""
    approver_id = resolve_approver_credential(authorization)
    if approver_id is None:
        raise _error("UNAUTHORIZED", status.HTTP_401_UNAUTHORIZED)
    return _staff_profile(approver_id)
