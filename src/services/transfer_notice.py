"""Only a recorded reply. This module never posts a journal or proposes a refund."""

from datetime import UTC, datetime
from typing import cast

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from src.agents.tools.check_fraud_signal import _evaluate_fraud_signal
from src.models.ledger import LedgerDirection, LedgerEntry
from src.models.ticket import Ticket, TransferNotice
from src.models.transaction import Account, AccountType, Transaction, TransactionStatus
from src.models.transfer_intent import TransferIntent, TransferIntentStatus

RETURN_PREFIX = "RETURN:"


def has_sender_consent(ticket: Ticket, tx: Transaction) -> bool:
    """Never infer permission from opening a complaint or from a previous transfer."""
    consent = (ticket.form_data or {}).get("sender_consent")
    return (
        isinstance(consent, dict)
        and consent.get("granted") is True
        and bool(consent.get("recorded_at"))
        and consent.get("scope") == "transfer_notice_name_phone_v1"
        and consent.get("tx_id") == ticket.tx_id == tx.tx_id
        and consent.get("sender_id") == ticket.customer_id == tx.owner_id
        and consent.get("recipient_id") == tx.counterparty_id
        and ticket.category == "chuyen_nham"
        and ticket.reason_code in {"wrong_person", "wrong_recipient_number"}
    )


def verified_accounts(db: Session, ticket: Ticket) -> tuple[str, str] | None:
    if (
        ticket.category != "chuyen_nham"
        or ticket.reason_code not in {"wrong_person", "wrong_recipient_number"}
        or ticket.state != "NO_ACTION_NEEDED"
        or ticket.classification != "tranh_chap_dan_su"
        or not ticket.tx_id
        or (ticket.form_data or {}).get("reported_transfer") != ticket.tx_id
    ):
        return None

    tx = db.get(Transaction, ticket.tx_id)
    if (
        not tx
        or not has_sender_consent(ticket, tx)
        or not tx.counterparty_id
        or tx.counterparty_id == tx.owner_id
        or tx.merchant_id is not None
        or tx.status != TransactionStatus.SUCCESS
        or not tx.money_deducted
        or tx.amount <= 0
        or tx.partner_reference
        or tx.partner_status
        or _evaluate_fraud_signal(tx)["fraud_flag"] != "none"
    ):
        return None

    rows = db.execute(
        select(LedgerEntry, Account)
        .join(Account, Account.account_id == LedgerEntry.account_id)
        .where(LedgerEntry.tx_id == tx.tx_id)
    ).all()
    if len(rows) != 2 or rows[0][0].journal_id != rows[1][0].journal_id:
        return None
    if any(
        entry.amount != tx.amount or entry.proposal_id or account.type != AccountType.PERSONAL
        for entry, account in rows
    ):
        return None
    if {(entry.direction, account.customer_id) for entry, account in rows} != {
        (LedgerDirection.DEBIT, tx.owner_id),
        (LedgerDirection.CREDIT, tx.counterparty_id),
    }:
        return None

    ids = {entry.direction: entry.account_id for entry, account in rows}
    return ids[LedgerDirection.DEBIT], ids[LedgerDirection.CREDIT]


def notify_if_verified(db: Session, ticket: Ticket) -> bool:
    if not verified_accounts(db, ticket):
        return False
    # verified_accounts already checked this transaction in the same session.
    tx = cast(Transaction, db.get(Transaction, ticket.tx_id))
    existing = db.get(TransferNotice, tx.tx_id)
    if existing:
        return existing.ticket_id == ticket.ticket_id
    try:
        with db.begin_nested():
            db.add(
                TransferNotice(
                    tx_id=tx.tx_id,
                    ticket_id=ticket.ticket_id,
                    sender_id=tx.owner_id,
                    recipient_id=tx.counterparty_id,
                    sent_at=datetime.now(UTC),
                )
            )
    except IntegrityError:
        existing = db.get(TransferNotice, tx.tx_id)
        if not existing:
            raise
        return existing.ticket_id == ticket.ticket_id
    return True


def _iso(timestamp: datetime) -> str:
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=UTC)
    return timestamp.isoformat()


def sender_progress(db: Session, sender_id: str, ticket_ids: list[str]) -> dict[str, dict]:
    """Build the customer view from durable replies, independent of the investigation cache."""
    if not ticket_ids:
        return {}
    returned = aliased(Transaction)
    rows = db.execute(
        select(Ticket, TransferNotice, Transaction, returned)
        .select_from(TransferNotice)
        .join(Ticket, Ticket.ticket_id == TransferNotice.ticket_id)
        .join(Transaction, Transaction.tx_id == TransferNotice.tx_id)
        .outerjoin(
            TransferIntent,
            (TransferIntent.intent_id == RETURN_PREFIX + TransferNotice.tx_id)
            & (TransferIntent.status == TransferIntentStatus.POSTED)
            & (TransferIntent.owner_id == TransferNotice.recipient_id),
        )
        .outerjoin(returned, returned.tx_id == TransferIntent.tx_id)
        .where(
            TransferNotice.ticket_id.in_(ticket_ids),
            TransferNotice.sender_id == sender_id,
            Transaction.owner_id == sender_id,
            Transaction.counterparty_id == TransferNotice.recipient_id,
            Ticket.state == "NO_ACTION_NEEDED",
        )
    )
    result = {}
    for ticket, notice, original, payment in rows:
        if not has_sender_consent(ticket, original):
            continue
        events = [{"action": "notice_sent", "timestamp": _iso(notice.sent_at)}]
        stage = "waiting"
        label = "Đang chờ người nhận phản hồi"
        message = f"Đã gửi thông báo cho người nhận giao dịch {original.tx_id}."
        if notice.answered_at and notice.answer in ("agree", "decline"):
            events.append({"action": "notice_" + notice.answer, "timestamp": _iso(notice.answered_at)})
            if notice.answer == "decline":
                stage = "declined"
                label = "Người nhận đã từ chối hoàn trả"
                message = f"Không có giao dịch chuyển trả qua thông báo cho giao dịch {original.tx_id}."
            else:
                stage = "agreed"
                label = "Người nhận đã đồng ý hoàn trả"
                message = "Đang chờ người nhận xác nhận chuyển trả. Số dư chưa thay đổi từ phản hồi này."
                if (
                    payment
                    and payment.status == TransactionStatus.SUCCESS
                    and payment.money_deducted
                    and payment.owner_id == notice.recipient_id
                    and payment.counterparty_id == sender_id
                    and payment.amount == original.amount
                ):
                    stage = "returned"
                    label = "Đã nhận lại tiền chuyển nhầm"
                    amount = f"{payment.amount:,.0f}".replace(",", ".")
                    message = f"Tài khoản của bạn đã được cộng {amount}đ. Mã giao dịch chuyển trả {payment.tx_id}."
                    events.append({"action": "notice_returned", "timestamp": _iso(payment.created_at)})
        result[ticket.ticket_id] = {
            "transfer_status": stage,
            "state_label": label,
            "response_message": message,
            "updated_at": events[-1]["timestamp"],
            "timeline": events,
        }
    return result
