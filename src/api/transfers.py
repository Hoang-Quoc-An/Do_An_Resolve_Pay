"""P2P transfer creation.  Intent idempotency is deliberately separate from refunds."""

from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.api.transactions import get_authenticated_user_id
from src.config import get_settings
from src.models.customer import Customer
from src.models.transaction import Account, AccountStatus, AccountType
from src.models.transfer_intent import TransferIntent, TransferIntentStatus
from src.services.db import get_db
from src.services.movement_trace import bind_confirmation, prepare, record_event
from src.services.transaction_service import TransferOutcome, WalletNotFoundError
from src.services.transaction_service import create_transfer as record_transfer

router = APIRouter(tags=["Transfers"])


INTERNAL_SCENARIOS = {
    "normal": TransferOutcome.SUCCESS,
    "blocked_before_debit": TransferOutcome.BLOCKED_BEFORE_DEBIT,
    "failed_after_debit": TransferOutcome.FAILED_AFTER_DEBIT,
    "queued": TransferOutcome.QUEUED,
}


class TransferRequest(BaseModel):
    idempotency_key: str = Field(min_length=8, max_length=128)
    recipient: str = Field(
        min_length=1, max_length=100, pattern=r"^\+?[0-9]+$", description="Internal customer phone number"
    )
    amount: Decimal = Field(gt=0, max_digits=15, decimal_places=0)
    scenario: str | None = None


class TransferResponse(BaseModel):
    intent_id: str
    tx_id: str
    status: str
    money_deducted: bool


def _error(code: str, http_status: int) -> HTTPException:
    return HTTPException(http_status, detail={"error_code": code, "message": code})


def _source(db: Session, user_id: str) -> Account:
    account = db.scalar(select(Account).where(Account.customer_id == user_id, Account.type == AccountType.PERSONAL))
    if account is None:
        raise _error("NOT_OWNER", status.HTTP_403_FORBIDDEN)
    if account.status == AccountStatus.LOCKED:
        raise _error("ACCOUNT_LOCKED", status.HTTP_423_LOCKED)
    return account


def _existing(db: Session, key: str) -> TransferResponse | None:
    intent = db.scalar(select(TransferIntent).where(TransferIntent.idempotency_key == key))
    if intent is None:
        return None
    # A repeated key is never allowed to create a second movement.
    raise _error("DUPLICATE_INTENT", status.HTTP_409_CONFLICT)


@router.post("/transfers/prepare", response_model=None)
def prepare_transfer(
    request: TransferRequest,
    user_id: str = Depends(get_authenticated_user_id),
    db: Session = Depends(get_db),
    authorization: str = Header(""),
) -> dict[str, str]:
    return prepare(db, user_id, authorization, request)


@router.post("/transfers", response_model=TransferResponse, status_code=status.HTTP_201_CREATED)
def create_transfer(
    request: TransferRequest,
    user_id: str = Depends(get_authenticated_user_id),
    db: Session = Depends(get_db),
    authorization: str = Header(""),
    x_confirmation_id: str | None = Header(None),
) -> TransferResponse:
    if request.scenario is not None and request.scenario not in INTERNAL_SCENARIOS:
        raise _error("INVALID_SCENARIO", status.HTTP_422_UNPROCESSABLE_ENTITY)
    if request.scenario is not None and not get_settings().enable_fault_injection:
        raise _error("SCENARIO_NOT_ALLOWED", status.HTTP_403_FORBIDDEN)
    _existing(db, request.idempotency_key)
    source = _source(db, user_id)
    if source.balance < request.amount:
        raise _error("INSUFFICIENT_BALANCE", status.HTTP_422_UNPROCESSABLE_ENTITY)

    recipient_customer = db.scalar(select(Customer).where(Customer.phone_number == request.recipient))
    if recipient_customer is None:
        raise _error("RECIPIENT_NOT_FOUND", status.HTTP_404_NOT_FOUND)
    if recipient_customer.customer_id == user_id:
        raise _error("INVALID_RECIPIENT", status.HTTP_422_UNPROCESSABLE_ENTITY)

    now = datetime.now(UTC)
    tx_id = f"TX-{uuid4().hex[:12].upper()}"
    intent = TransferIntent(
        intent_id=f"TI-{uuid4().hex[:12].upper()}",
        owner_id=user_id,
        idempotency_key=request.idempotency_key,
        status=TransferIntentStatus.CREATED,
        created_at=now,
    )
    try:
        movement = record_transfer(
            db,
            tx_id=tx_id,
            sender_customer_id=user_id,
            recipient_customer_id=recipient_customer.customer_id,
            amount=request.amount,
            outcome=INTERNAL_SCENARIOS[request.scenario or "normal"],
            created_at=now,
            is_simulated=request.scenario is not None,
        )
    except WalletNotFoundError as exc:
        raise _error("RECIPIENT_NOT_FOUND", status.HTTP_404_NOT_FOUND) from exc
    tx = movement.transaction
    intent.status, intent.tx_id = TransferIntentStatus.POSTED, tx.tx_id
    db.add(intent)
    db.flush()
    bind_confirmation(db, intent, request, authorization, x_confirmation_id)
    record_event(db, intent, tx, movement.journal_id)
    db.commit()
    return TransferResponse(
        intent_id=intent.intent_id, tx_id=tx.tx_id, status=tx.status.value, money_deducted=tx.money_deducted
    )
