from datetime import UTC, datetime
from typing import Literal, cast
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import or_, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.api.transactions import get_authenticated_user_id
from src.models.customer import Customer
from src.models.ticket import Ticket, TransferNotice
from src.models.transaction import Account, AccountStatus, Transaction, TransactionStatus
from src.models.transfer_intent import TransferIntent, TransferIntentStatus
from src.services.db import get_db
from src.services.ledger_service import post_transfer
from src.services.transfer_notice import RETURN_PREFIX, has_sender_consent, verified_accounts

router = APIRouter(prefix="/transfer-notices", tags=["Transfer notices"])


class ReturnConfirmation(BaseModel):
    amount: int
    account_number: str


class Reply(BaseModel):
    answer: Literal["agree", "decline"]


def _verified_notices():
    return (
        select(TransferNotice, Transaction, Ticket)
        .join(Ticket, Ticket.ticket_id == TransferNotice.ticket_id)
        .join(Transaction, Transaction.tx_id == TransferNotice.tx_id)
        .where(
            Transaction.owner_id == TransferNotice.sender_id, Transaction.counterparty_id == TransferNotice.recipient_id
        )
    )


@router.get("", response_model=None)
def list_notices(
    user: str = Depends(get_authenticated_user_id), db: Session = Depends(get_db)
) -> list[dict[str, object]]:
    rows = db.execute(
        _verified_notices()
        .add_columns(Customer.full_name, Customer.phone_number, TransferIntent.tx_id)
        .outerjoin(TransferIntent, TransferIntent.intent_id == RETURN_PREFIX + TransferNotice.tx_id)
        .join(Customer, Customer.customer_id == Transaction.owner_id)
        .where(or_(TransferNotice.sender_id == user, TransferNotice.recipient_id == user))
        .order_by(TransferNotice.sent_at.desc())
    )
    return [
        {
            "tx_id": notice.tx_id,
            "amount": int(tx.amount),
            "transferred_at": tx.created_at.replace(tzinfo=UTC) if tx.created_at.tzinfo is None else tx.created_at,
            "incoming": notice.recipient_id == user,
            "sender": {"name": name, "account_number": phone} if notice.recipient_id == user else None,
            "answer": notice.answer,
            "return_tx_id": return_tx_id,
        }
        for notice, tx, ticket, name, phone, return_tx_id in rows
        if has_sender_consent(ticket, tx)
    ]


@router.post("/{tx_id}/reply", response_model=None)
def reply(
    tx_id: str, body: Reply, user: str = Depends(get_authenticated_user_id), db: Session = Depends(get_db)
) -> dict[str, str]:
    row = db.execute(
        _verified_notices().where(TransferNotice.tx_id == tx_id, TransferNotice.recipient_id == user)
    ).one_or_none()
    if row is None or not has_sender_consent(row.Ticket, row.Transaction):
        raise HTTPException(404, detail="Không có thông báo đang chờ phản hồi.")
    result = db.execute(
        update(TransferNotice)
        .where(TransferNotice.tx_id == tx_id, TransferNotice.recipient_id == user, TransferNotice.answer.is_(None))
        .values(answer=body.answer, answered_at=datetime.now(UTC))
    )
    if cast(CursorResult, result).rowcount != 1:
        raise HTTPException(404, detail="Không có thông báo đang chờ phản hồi.")
    db.commit()
    return {"answer": body.answer}


@router.post("/{tx_id}/return", response_model=None)
def confirm_return(
    tx_id: str, body: ReturnConfirmation, user: str = Depends(get_authenticated_user_id), db: Session = Depends(get_db)
) -> dict[str, str | None]:
    row = db.execute(
        _verified_notices().where(TransferNotice.tx_id == tx_id, TransferNotice.recipient_id == user)
    ).one_or_none()
    if row is None or not has_sender_consent(row.Ticket, row.Transaction):
        raise HTTPException(404, detail="Không tìm thấy thông báo.")
    notice, original, ticket = row
    if notice.answer != "agree":
        raise HTTPException(409, detail="Bạn chưa đồng ý hoàn trả.")
    intent_id = RETURN_PREFIX + tx_id
    existing = db.get(TransferIntent, intent_id)
    if existing:
        return {"return_tx_id": existing.tx_id}
    sender = db.get(Customer, notice.sender_id)
    if not sender or body.account_number != sender.phone_number or body.amount != original.amount:
        raise HTTPException(409, detail="Thông tin giao dịch đã thay đổi. Vui lòng tải lại để kiểm tra.")
    accounts = verified_accounts(db, ticket)
    if not accounts:
        raise HTTPException(409, detail="Không thể xác minh giao dịch gốc.")
    destination_id, source_id = accounts
    now = datetime.now(UTC)
    intent = TransferIntent(
        intent_id=intent_id,
        owner_id=user,
        idempotency_key=uuid4().hex,
        status=TransferIntentStatus.CREATED,
        created_at=now,
    )
    # Reserve the return before touching either balance. A concurrent request
    # must wait for this transaction to commit or roll back.
    try:
        db.add(intent)
        db.flush()
    except IntegrityError:
        db.rollback()
        existing = db.get(TransferIntent, intent_id)
        if existing and existing.tx_id:
            return {"return_tx_id": existing.tx_id}
        raise

    locked = db.scalars(
        select(Account)
        .where(Account.account_id.in_(accounts))
        .order_by(Account.account_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    ).all()
    by_id = {a.account_id: a for a in locked}
    if (
        len(locked) != 2
        or by_id[source_id].customer_id != user
        or by_id[destination_id].customer_id != notice.sender_id
        or any(a.status != AccountStatus.ACTIVE for a in locked)
    ):
        db.rollback()
        raise HTTPException(409, detail="Tài khoản không khả dụng để chuyển trả.")
    if by_id[source_id].balance < original.amount:
        db.rollback()
        raise HTTPException(422, detail="INSUFFICIENT_BALANCE")

    transfer = Transaction(
        tx_id=f"RT-{uuid4().hex[:12].upper()}",
        owner_id=user,
        counterparty_id=notice.sender_id,
        amount=original.amount,
        status=TransactionStatus.SUCCESS,
        money_deducted=True,
        created_at=now,
        is_simulated=original.is_simulated,
    )
    db.add(transfer)
    db.flush()
    post_transfer(
        db,
        from_account_id=source_id,
        to_account_id=destination_id,
        amount=original.amount,
        tx_id=transfer.tx_id,
        created_at=now,
    )
    intent.tx_id = transfer.tx_id
    intent.status = TransferIntentStatus.POSTED
    db.commit()
    return {"return_tx_id": transfer.tx_id}
