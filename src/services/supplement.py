"""Read-only checks for staff requests. The planner cannot set financial decisions."""

import logging
import re
import unicodedata

from sqlalchemy import func, select

from src.agents.facts import facts_from_partner_bank, facts_from_ticket
from src.agents.interpreter import evaluate, get_workflow
from src.agents.tools.check_fraud_signal import check_fraud_signal, refund_risk
from src.agents.tools.check_partner_bank_status import check_partner_bank_status
from src.models.ledger import LedgerDirection, LedgerEntry
from src.models.movement_trace import Confirmation, MovementEvent
from src.models.ticket import Ticket
from src.models.transaction import Account, Transaction
from src.models.transfer_intent import TransferIntent
from src.services.db import SessionLocal
from src.services.ledger_service import has_refund_journal
from src.services.llm_provider import invoke_chat, llm_available
from src.services.settlement_registry import get_settlement_source
from src.services.transaction_repository import TransactionRepository, duplicate_window

logger = logging.getLogger(__name__)


def plan(reason: str, category: str) -> list[str]:
    words = unicodedata.normalize("NFD", reason.lower().replace("đ", "d"))
    words = "".join(c for c in words if not unicodedata.combining(c))
    checks = {"ledger", "refund", "fraud"}
    if category == "tru_tien_hai_lan" or re.search("trung|hai lan|2 lan|nguoi nhan", words):
        checks.add("duplicate")
    if category == "tien_chua_ve" or re.search("doi soat|doi tac|ngan hang|merchant", words):
        checks.add("partner")
    if llm_available():
        try:
            answer = invoke_chat(
                "Chọn công cụ bổ sung cho yêu cầu nhân viên. Chỉ trả về tên cách nhau bằng dấu phẩy: "
                "duplicate (giao dịch trùng), partner (đối soát ngân hàng), none (đã kiểm tra sổ cái, "
                "hoàn tiền và gian lận). Yêu cầu: " + reason[:500]
            )
            checks.update({word.strip() for word in answer.split(",")} & {"duplicate", "partner"})
        except Exception:
            logger.warning("Supplement planner unavailable, using local rules")
    return sorted(checks)


def trace(db, tx, facts, gaps, debits, entries):
    event = db.get(MovementEvent, tx.tx_id)
    if (
        len(entries) != 2
        or len({e.journal_id for e, _ in entries}) != 1
        or any(e.amount != tx.amount for e, _ in entries)
        or sum(e.direction == LedgerDirection.CREDIT for e, _ in entries) != 1
    ):
        gaps.append(f"{tx.tx_id} chưa có cặp bút toán cân bằng.")
    if not event:
        facts.append(f"{tx.tx_id} · Không có nhật ký xác nhận cho giao dịch cũ hoặc dữ liệu mẫu.")
        return None
    intent = db.get(TransferIntent, event.intent_id)
    if not intent or intent.owner_id != tx.owner_id:
        gaps.append("Chủ yêu cầu không khớp giao dịch.")
        return None
    confirmation = db.scalar(
        select(Confirmation).where(Confirmation.intent_id == intent.intent_id, Confirmation.owner_id == tx.owner_id)
    )
    if not confirmation or not confirmation.confirmed_at:
        facts.append(f"{tx.tx_id} · Yêu cầu {intent.intent_id} không có bước xác nhận riêng.")
        return None
    facts.append(
        f"{tx.tx_id} · Yêu cầu {intent.intent_id} lúc {confirmation.requested_at:%H:%M:%S} UTC "
        f"→ Xác nhận {confirmation.confirmation_id} lúc {confirmation.confirmed_at:%H:%M:%S} UTC "
        f"→ {event.outcome} lúc {event.recorded_at:%H:%M:%S} UTC · Nhật ký sổ cái {event.journal_id or 'không ghi sổ'}"
        + (" · Mô phỏng" if tx.is_simulated else "")
    )
    if tx.partner_reference:
        facts.append(f"Tham chiếu đối tác: {tx.partner_reference}")
    if (
        not event.journal_id
        or len(entries) != 2
        or len(debits) != 1
        or any(e.journal_id != event.journal_id or e.amount != tx.amount for e, _ in entries)
        or sum(e.direction == LedgerDirection.CREDIT for e, _ in entries) != 1
    ):
        gaps.append(f"Nhật ký {tx.tx_id} chưa khớp cặp bút toán ghi nợ và ghi có.")
    return confirmation.confirmation_id


def compare(report, customer_note=None):
    """Send only categorical signals to the model. It cannot clear an evidence gap."""
    signal = report.get("confirmation_state")
    if not signal:
        return
    statement = (report.get("reply") or customer_note or "").lower()
    # Extract only explicit counts of customer actions, never amounts, IDs or raw customer notes.
    counts = set(re.findall(r"(?:xác nhận|thao tác|bấm|thực hiện|nhấn)\s+(?:đúng |có )?(một|hai|1|2) lần", statement))
    declared = {1 if word in ("một", "1") else 2 for word in counts}
    claim = next(iter(declared)) if len(declared) == 1 else None
    if claim and signal != "unknown" and claim != (1 if signal == "same" else 2):
        report["gaps"].append(f"Khách khai thao tác {claim} lần, khác với lịch sử xác nhận. Cần làm rõ.")
    fallback = "Đối chiếu theo quy tắc"
    labels = {
        "same": "Một xác nhận chung cho hai giao dịch.",
        "distinct": "Hai xác nhận riêng. Cần kiểm tra khả năng khách thực hiện hai lần.",
        "unknown": "Không xác định được số lần xác nhận.",
    }
    report["assessment"] = fallback + " · " + labels[signal]
    if not llm_available():
        return
    signals = [{k: v for k, v in row.items() if k != "amount"} for row in report.get("ledger_summary", [])]
    try:
        answer = (
            invoke_chat(
                "Đánh giá khiếu nại trừ hai lần. Chỉ trả một mã: DUPLICATE nếu một xác nhận và hai ghi nợ khớp, "
                "SEPARATE nếu hai xác nhận riêng, REVIEW nếu thiếu hoặc mâu thuẫn. "
                f"Xác nhận={signal}, có điểm cần xác minh={bool(report['gaps'])}, "
                f"Số thao tác khách khai={claim}, sổ cái từng giao dịch={signals}, "
                f"khoảng cách giây={report.get('seconds')}, khớp tham chiếu và bên nhận={report.get('matched')}."
            )
            .strip()
            .upper()
        )
    except Exception:
        logger.warning("Evidence assessment unavailable")
        return
    messages = {
        "DUPLICATE": "Hai giao dịch cùng một lần xác nhận và các bút toán khớp. Có dấu hiệu ghi nợ trùng. Đối chiếu đơn hàng trước khi duyệt.",
        "SEPARATE": "Có hai lần xác nhận riêng. Kiểm tra xem khách có chủ động thực hiện cả hai giao dịch hay không.",
        "REVIEW": "Chưa đủ căn cứ kết luận ghi nợ trùng. Cần nhân viên đối chiếu hồ sơ.",
    }
    if answer not in messages:
        return
    if answer == "SEPARATE" and signal != "distinct":
        report["gaps"].append("Chưa có bằng chứng về hai xác nhận riêng như AI nhận định.")
        return
    if answer == "DUPLICATE" and (signal != "same" or report["gaps"]):
        report["gaps"].append("Nhận định AI không đủ căn cứ từ nhật ký.")
        return
    if answer != "DUPLICATE" and signal == "same" and not report["gaps"]:
        report["gaps"].append("Nhận định AI cần được đối chiếu thủ công.")
    report["assessment"] = "Nhận định AI · " + messages[answer]


def ledger(db, tx, facts, gaps, summary, recipient=False):
    entries = db.execute(
        select(LedgerEntry, Account.customer_id)
        .join(Account, Account.account_id == LedgerEntry.account_id)
        .where(LedgerEntry.tx_id == tx.tx_id, LedgerEntry.proposal_id.is_(None))
    ).all()
    debits = [e for e, owner in entries if owner == tx.owner_id and e.direction == LedgerDirection.DEBIT]
    credits = [
        e
        for e, owner in entries
        if e.direction == LedgerDirection.CREDIT
        and (
            (tx.merchant_id and e.account_id == tx.merchant_id) or (tx.counterparty_id and owner == tx.counterparty_id)
        )
    ]
    refunded = has_refund_journal(db, tx.tx_id)
    summary.append(
        {
            "amount": int(tx.amount),
            "debits": len(debits),
            "credits": len(credits),
            "refunded": refunded,
            "status": tx.status.value,
        }
    )
    facts.append(
        f"{tx.tx_id} · {tx.amount:,.0f} đ · {tx.status.value} · {tx.created_at:%d/%m/%Y %H:%M:%S} · "
        f"{len(debits)} bút toán ghi nợ · {len(credits)} ghi có khớp người nhận · "
        + ("đã có bút toán hoàn" if refunded else "chưa thấy bút toán hoàn")
    )
    if refunded:
        gaps.append(f"{tx.tx_id} đã có bút toán hoàn. Kiểm tra để tránh hoàn hai lần.")
    if not tx.money_deducted or len(debits) != 1 or debits[0].amount != tx.amount:
        gaps.append(f"Chưa xác minh được một lần ghi nợ đúng số tiền của {tx.tx_id}.")
    if recipient and (len(credits) != 1 or credits[0].amount != tx.amount):
        gaps.append(f"Chưa xác minh được ghi có của người nhận cho {tx.tx_id}.")

    return trace(db, tx, facts, gaps, debits, entries)


def investigate(ticket, report):
    report.update(
        ledger_summary=[],
        matched=None,
        seconds=None,
        fraud=None,
        partner=None,
        blockers=[],
        policy=None,
        risk=None,
        matched_id=None,
    )
    blockers = report["blockers"]
    category = ticket.get("category")
    inputs = facts_from_ticket(ticket)
    report.pop("assessment", None)
    report.pop("confirmation_state", None)
    facts, gaps = report["facts"], report["gaps"]
    owner = ticket.get("customer_id") or ticket.get("authenticated_user_id")
    tx_id = ticket.get("tx_id")
    report["checks"] = [key for key in report["checks"] if key != "partner" or category == "tien_chua_ve"]
    try:
        with SessionLocal() as db:
            tx = db.get(Transaction, tx_id) if tx_id else None
            if not owner or not tx or tx.owner_id != owner:
                gaps.append("Không xác minh được giao dịch gốc của khách hàng.")
                return
            recent = TransactionRepository(db).get_recent_transactions(owner, limit=20)
            complaints = db.scalar(select(func.count()).select_from(Ticket).where(Ticket.customer_id == owner))
            same_value = sum(item.amount == tx.amount and item.tx_id != tx_id for item in recent)
            facts.append(
                f"Lịch sử: {complaints} hồ sơ khiếu nại, {same_value} giao dịch khác cùng số tiền "
                f"trong {len(recent)} giao dịch gần nhất. Đây không phải bằng chứng ghi nợ trùng."
            )
            inputs.update(
                tx_found=True,
                tx_status=tx.status.value,
                amount=int(tx.amount),
                money_deducted=tx.money_deducted,
                duplicate_confirmed=False,
            )
            pair = category == "tru_tien_hai_lan"
            if not pair and "duplicate" in report["checks"]:
                candidate = TransactionRepository(db).find_duplicate_transaction(tx, duplicate_window())
                if candidate:
                    gaps.append("Có giao dịch tương tự. Cần kiểm tra riêng khả năng ghi nợ trùng.")
                else:
                    facts.append("Không tìm thấy giao dịch tương tự trong khoảng thời gian cấu hình.")
            report["tx_id"] = tx.tx_id
            if category == "hoan_tien" and tx.amount >= 5000000:
                gaps.append("Cần ghi nhận xác nhận của nhà cung cấp dịch vụ cho khoản từ 5 triệu đồng.")
            if not pair and report.get("related"):
                gaps.append("Nhân viên cần đối chiếu giao dịch khách chọn với nội dung khiếu nại.")
            first = ledger(db, tx, facts, blockers, report["ledger_summary"], bool(pair))
            if pair:
                report["confirmation_state"] = "unknown"
                window = duplicate_window()
                other = (
                    db.get(Transaction, report["related"])
                    if report.get("related")
                    else TransactionRepository(db).find_duplicate_transaction(tx, window)
                )
                if not other or other.owner_id != owner or other.tx_id == tx_id:
                    gaps.append("Thiếu giao dịch thứ hai để đối chiếu.")
                else:
                    report["matched_id"] = other.tx_id
                    second = ledger(db, other, facts, blockers, report["ledger_summary"], True)
                    if not first or not second:
                        gaps.append("Thiếu lịch sử xác nhận. Không suy ra ý định từ số tiền hoặc thời gian.")
                    elif first != second:
                        report["confirmation_state"] = "distinct"
                        gaps.append("Hai lần xác nhận riêng biệt. Cần kiểm tra lại khiếu nại ghi nợ trùng.")
                    else:
                        report["confirmation_state"] = "same"
                        facts.append("Hai giao dịch liên kết với cùng một lần xác nhận.")
                    seconds = abs((tx.created_at - other.created_at).total_seconds())
                    report.update(seconds=seconds, matched=False)
                    if (
                        not tx.reference_code
                        or tx.reference_code != other.reference_code
                        or tx.amount != other.amount
                        or tx.merchant_id != other.merchant_id
                        or tx.counterparty_id != other.counterparty_id
                        or seconds > window.total_seconds()
                    ):
                        gaps.append(
                            "Hai giao dịch không khớp tham chiếu, số tiền, bên nhận hoặc cửa sổ thời gian cấu hình."
                        )
                    else:
                        report["matched"] = True
                        inputs.update(
                            duplicate_confirmed=True,
                            duplicate_amount=int(other.amount),
                            matched_tx_id=other.tx_id,
                            time_gap_seconds=seconds,
                            source=get_settlement_source(tx.merchant_id),
                        )
                        facts.append(f"Khớp tham chiếu, số tiền và bên nhận, cách nhau {seconds:.0f} giây.")
        args = {"tx_id": tx_id, "authenticated_user_id": owner}
        signal = refund_risk(check_fraud_signal.invoke(args))
        flag = signal.get("fraud_flag")
        report.update(fraud=flag, risk=signal.get("risk_score"))
        inputs.update(fraud_flag=flag, risk_score=report["risk"])
        if signal.get("reasons") == ["high_value_transaction"]:
            facts.append("Khoản tiền lớn. Áp dụng hạn mức và cấp duyệt tương ứng.")
        facts.append("Tín hiệu gian lận: " + str(flag or "chưa rõ"))
        if flag != "none" or report["risk"] not in ("low", "medium", "high"):
            blockers.append("Chưa loại trừ rủi ro gian lận. Cần kiểm tra an ninh.")
        if category == "tien_chua_ve" and inputs["tx_status"] not in ("SUCCESS", "FAILED"):
            response = check_partner_bank_status.invoke(args)
            inputs.update(facts_from_partner_bank(response))
            status = response.get("partner_status")
            report["partner"] = status or "timeout"
            facts.append("Đối soát ngân hàng giả lập: " + str(status or "chưa phản hồi"))
            if status not in ("on_time", "failed_at_partner"):
                blockers.append("Chưa có kết quả đối soát cuối cùng.")
        workflow = get_workflow(ticket.get("workflow_version_id"))
        decision = evaluate(workflow, category, inputs)
        report["policy"] = dict(
            rule=decision.rule_id,
            clause=decision.clause_code,
            reason=decision.reason,
            option=decision.option,
            amount=decision.amount,
            eligible=decision.creates_proposal,
            target=decision.target_state,
            classification=decision.classification,
            evidence=list(decision.evidence),
        )
        if not decision.creates_proposal:
            blockers.append("Không thể duyệt đề xuất cũ. " + decision.reason)
    except Exception:
        logger.exception("Supplement check failed")
        blockers.append("Không truy vấn được đầy đủ dữ liệu hoặc chính sách. Cần xác minh lại.")
    finally:
        if not report["policy"] and not blockers:
            blockers.append("Chưa có kết quả đánh giá chính sách hợp lệ.")
        gaps.extend(blockers)
