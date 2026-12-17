"""Authenticated v2 wallet read endpoints."""

from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from src.api.transactions import get_authenticated_user_id
from src.models.ledger import LedgerDirection, LedgerEntry
from src.models.transaction import Account, Transaction, TransactionStatus
from src.services.db import get_db

router = APIRouter(tags=["Wallet"])


def _number(value: Decimal) -> int | float:
    return int(value) if value == value.to_integral_value() else float(value)


def _iso(value: datetime) -> str:
    return (
        value.replace(tzinfo=UTC).astimezone(UTC).isoformat().replace("+00:00", "Z")
        if value.tzinfo is None
        else value.astimezone(UTC).isoformat().replace("+00:00", "Z")
    )


class WalletResponse(BaseModel):
    account_id: str
    balance: int | float
    status: str


class WalletTransaction(BaseModel):
    tx_id: str
    amount: int | float
    status: str
    created_at: str
    counterparty_id: str | None = None
    merchant_id: str | None = None
    reference_code: str | None = None
    money_deducted: bool
    incoming: bool


class WalletTransactionsResponse(BaseModel):
    transactions: list[WalletTransaction]


def _owner_account(db: Session, owner_id: str) -> Account:
    account = db.scalar(select(Account).where(Account.customer_id == owner_id, Account.type == "personal"))
    if account is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail={"error_code": "NOT_OWNER", "message": "NOT_OWNER"})
    return account


@router.get("/wallet", response_model=WalletResponse)
def get_wallet(
    user_id: Annotated[str, Depends(get_authenticated_user_id)], db: Annotated[Session, Depends(get_db)]
) -> WalletResponse:
    account = _owner_account(db, user_id)
    return WalletResponse(account_id=account.account_id, balance=_number(account.balance), status=account.status.value)


@router.get("/wallet/transactions", response_model=WalletTransactionsResponse)
def get_wallet_transactions(
    user_id: Annotated[str, Depends(get_authenticated_user_id)],
    db: Annotated[Session, Depends(get_db)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> WalletTransactionsResponse:
    account = _owner_account(db, user_id)
    # Chỉ hiển thị tiền đến khi sổ cái đã ghi có vào chính tài khoản này.
    credited = (
        select(LedgerEntry.entry_id)
        .where(
            LedgerEntry.tx_id == Transaction.tx_id,
            LedgerEntry.account_id == account.account_id,
            LedgerEntry.direction == LedgerDirection.CREDIT,
            LedgerEntry.amount == Transaction.amount,
            LedgerEntry.proposal_id.is_(None),
        )
        .exists()
    )
    received = and_(
        Transaction.counterparty_id == user_id,
        Transaction.status == TransactionStatus.SUCCESS,
        Transaction.merchant_id.is_(None),
        Transaction.money_deducted.is_(True),
        credited,
    )
    rows = db.scalars(
        select(Transaction)
        .where(or_(Transaction.owner_id == user_id, received))
        .order_by(Transaction.created_at.desc(), Transaction.tx_id.desc())
        .limit(limit)
    ).all()
    return WalletTransactionsResponse(
        transactions=[
            WalletTransaction(
                tx_id=row.tx_id,
                amount=_number(row.amount),
                status=row.status.value,
                created_at=_iso(row.created_at),
                incoming=row.owner_id != user_id,
                counterparty_id=row.counterparty_id if row.owner_id == user_id else None,
                merchant_id=row.merchant_id,
                reference_code=row.reference_code if row.owner_id == user_id else None,
                money_deducted=row.owner_id == user_id and row.money_deducted,
            )
            for row in rows
        ]
    )
