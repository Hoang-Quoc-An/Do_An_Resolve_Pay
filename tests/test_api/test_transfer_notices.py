import pytest
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from src.api.complaints import authenticated_user_id
from src.api.transactions import get_authenticated_user_id
from src.main import app
from src.models.ledger import LedgerEntry
from src.models.schemas import RefundProposal
from src.models.ticket import Ticket, TransferNotice
from src.models.transaction import Account, Transaction
from src.services.approval_service import get_proposal_by_ticket, register_proposal
from src.services.db import get_db
from src.services.state_machine import ticket_repo
from src.services.transfer_notice import notify_if_verified


@pytest.fixture
def parties(engine_database, monkeypatch):
    factory = sessionmaker(bind=engine_database)
    monkeypatch.setattr("src.services.db.SessionLocal", factory)
    monkeypatch.setattr("src.api.complaints.engine", engine_database)
    identity = ["cus_882"]
    for dependency in (authenticated_user_id, get_authenticated_user_id):
        monkeypatch.setitem(app.dependency_overrides, dependency, lambda: identity[0])
    with factory() as db:
        monkeypatch.setitem(app.dependency_overrides, get_db, lambda: db)
        yield db, identity


@pytest.mark.asyncio
@pytest.mark.parametrize("answer", ["agree", "decline", "omitted", "refused", "legacy"])
async def test_notice_only(client, parties, answer):
    db, identity = parties
    response = await client.post(
        "/api/v1/transfers", json={"recipient": "0907654321", "amount": 100000, "idempotency_key": "notice-test"}
    )
    tx = response.json()["tx_id"]

    def snapshot():
        return (
            dict(db.execute(select(Account.account_id, Account.balance)).all()),
            set(db.scalars(select(LedgerEntry.entry_id))),
        )

    before = snapshot()
    complaint = {"category": "chuyen_nham", "reason_code": "wrong_person", "tx_id": tx}
    if answer != "omitted":
        complaint["share_sender_details"] = answer != "refused"
    identity[0] = "cus_910"
    assert (await client.post("/api/v1/complaints", json=complaint)).status_code == 403
    identity[0] = "cus_882"
    created = await client.post("/api/v1/complaints", json=complaint)
    ticket_id = created.json()["ticket_id"]
    url = "/api/v1/transfer-notices"
    assert (await client.get(url)).json() == []
    result = await client.post("/api/v1/tickets", json={"ticket_id": ticket_id})
    assert result.status_code == 200, result.text
    ticket = ticket_repo.get_ticket(ticket_id)
    db.expire_all()
    stored = db.get(Ticket, ticket_id)
    consent = stored.form_data["sender_consent"]
    assert consent["recorded_at"] and consent["tx_id"] == tx and consent["sender_id"] == "cus_882"
    if answer in ("omitted", "refused"):
        assert consent["granted"] is False
        assert not db.get(TransferNotice, tx)
        assert "chưa đồng ý chia sẻ" in ticket["response_message"]
        return
    assert consent["granted"] is True
    assert ticket.get("notice_sent"), str(ticket)[:2000]
    assert get_proposal_by_ticket(ticket_id) is None
    with pytest.raises(HTTPException) as blocked:
        register_proposal(RefundProposal.model_construct(ticket_id=ticket_id))
    assert blocked.value.detail == "TRANSFER_NOTICE_ONLY"
    ticket_repo.save_ticket(ticket_id, ticket)
    reply = f"{url}/{tx}/reply"
    for who in ("cus_882", "cus_910"):
        identity[0] = who
        assert (await client.post(reply, json={"answer": "agree"})).status_code == 404
    assert (await client.get(url)).json() == []
    identity[0] = "cus_777"
    if answer == "legacy":
        stored.form_data = {"reported_transfer": tx}
        db.commit()
        assert (await client.get(url)).json() == []
        assert (await client.post(reply, json={"answer": "agree"})).status_code == 404
        return

    async def check_tracking(stage, actions):
        headers = {"X-User-Id": "cus_882"}
        detail = (await client.get(f"/api/v1/tickets/{ticket_id}", headers=headers)).json()
        assert detail["transfer_status"] == stage
        assert detail["state"] == "NO_ACTION_NEEDED"
        assert [e["action"] for e in detail["timeline"] if e["action"].startswith("notice_")] == actions
        assert detail["updated_at"] == detail["timeline"][-1]["timestamp"]
        listing = (await client.get("/api/v1/me/complaints", headers=headers)).json()
        card = next(item for item in listing["complaints"] if item["ticket_id"] == ticket_id)
        assert card["transfer_status"] == stage and card["state_label"] == detail["state_label"]
        assert card["state_group"] == ("dang_xu_ly" if stage in ("waiting", "agreed") else "da_giai_quyet")
        return detail

    await check_tracking("waiting", ["notice_sent"])
    assert (await client.get(f"/api/v1/tickets/{ticket_id}", headers={"X-User-Id": "cus_777"})).status_code == 403
    notices = (await client.get(url)).json()
    assert len(notices) == 1 and notices[0]["incoming"] and notices[0]["tx_id"] == tx
    assert notices[0]["sender"] == {"name": "Hoàng Quốc An", "account_number": "0901234567"}
    confirm = f"{url}/{tx}/return"
    details = {"amount": 100000, "account_number": "0901234567"}
    assert (await client.post(confirm, json=details)).status_code == 409
    assert (await client.post(reply, json={"answer": answer})).status_code == 200
    assert (await client.post(reply, json={"answer": answer})).status_code == 404
    identity[0] = "cus_882"
    progress = await check_tracking("agreed" if answer == "agree" else "declined", ["notice_sent", "notice_" + answer])
    assert "Đã nhận lại" not in progress["state_label"]
    outgoing = (await client.get(url)).json()[0]
    assert outgoing["answer"] == answer
    assert outgoing["sender"] is None
    db.expire_all()
    assert snapshot() == before
    assert get_proposal_by_ticket(ticket_id) is None
    assert (await client.post(confirm, json=details)).status_code == 404
    identity[0] = "cus_777"
    if answer == "decline":
        assert (await client.post(confirm, json=details)).status_code == 409
        assert snapshot() == before
        return
    for wrong in ({"amount": 1}, {"account_number": "0909999999"}):
        assert (await client.post(confirm, json={**details, **wrong})).status_code == 409
    source = db.get(Account, "acc_777")
    source.balance = 0
    db.flush()
    assert (await client.post(confirm, json=details)).status_code == 422
    assert snapshot() == before
    result = await client.post(confirm, json=details)
    assert result.status_code == 200, result.text
    returned = result.json()["return_tx_id"]
    assert returned and returned != tx
    final = await check_tracking("returned", ["notice_sent", "notice_agree", "notice_returned"])
    assert returned in final["response_message"] and "100.000đ" in final["response_message"]
    assert (await client.post(confirm, json=details)).json() == result.json()
    db.expire_all()
    amounts, entries = snapshot()
    expected = before[0].copy()
    expected["acc_777"] -= 100000
    expected["acc_882"] += 100000
    assert amounts == expected and len(entries - before[1]) == 2
    for who, incoming in (("cus_882", True), ("cus_777", False)):
        identity[0] = who
        assert (await client.get(url)).json()[0]["return_tx_id"] == returned
        history = (await client.get("/api/v1/wallet/transactions")).json()["transactions"]
        assert [t["incoming"] for t in history if t["tx_id"] == returned] == [incoming]
    assert get_proposal_by_ticket(ticket_id) is None


@pytest.mark.asyncio
async def test_invalid_notice(client, parties):
    db, _ = parties
    response = await client.post(
        "/api/v1/transfers", json={"recipient": "0907654321", "amount": 100000, "idempotency_key": "invalid-notice"}
    )
    tx = db.get(Transaction, response.json()["tx_id"])
    ticket = Ticket(
        customer_id=tx.owner_id,
        tx_id=tx.tx_id,
        category="chuyen_nham",
        reason_code="wrong_recipient_number",
        state="NO_ACTION_NEEDED",
        classification="tranh_chap_dan_su",
        form_data={
            "reported_transfer": tx.tx_id,
            "sender_consent": {
                "granted": True,
                "scope": "transfer_notice_name_phone_v1",
                "tx_id": tx.tx_id,
                "sender_id": tx.owner_id,
                "recipient_id": tx.counterparty_id,
                "recorded_at": tx.created_at.isoformat(),
            },
        },
    )
    for obj, key, wrong in [
        (ticket, "form_data", {"reported_transfer": tx.tx_id}),
        (
            ticket,
            "form_data",
            {"reported_transfer": tx.tx_id, "sender_consent": {**ticket.form_data["sender_consent"], "tx_id": "other"}},
        ),
        (ticket, "reason_code", "suspected_scam"),
        (ticket, "form_data", {"reported_transfer": "other"}),
        (ticket, "customer_id", "cus_910"),
        (ticket, "category", "hoan_tien"),
        (tx, "merchant_id", "m_772"),
        (tx, "status", "FAILED"),
        (tx, "counterparty_id", "cus_910"),
        (tx, "money_deducted", False),
        (tx, "amount", 5000000),
        (tx, "amount", 200000),
    ]:
        original = getattr(obj, key)
        setattr(obj, key, wrong)
        assert not notify_if_verified(db, ticket), key
        setattr(obj, key, original)
    db.delete(db.scalar(select(LedgerEntry).where(LedgerEntry.tx_id == tx.tx_id)))
    db.flush()
    assert not notify_if_verified(db, ticket)
    assert not db.scalar(select(TransferNotice))
