import pytest
from fastapi import HTTPException
from sqlalchemy.orm import sessionmaker

from src.models.schemas import RefundProposal
from src.models.transaction import Transaction
from src.services import approval_service as service
from src.services import supplement
from src.services.state_machine import ticket_repo


@pytest.fixture
def case(monkeypatch, engine_database):
    factory = sessionmaker(bind=engine_database)
    monkeypatch.setattr(supplement, "SessionLocal", factory)
    monkeypatch.setattr(service, "SessionLocal", factory)
    monkeypatch.setattr(supplement, "llm_available", lambda: False)
    with factory() as db:
        owner = db.get(Transaction, "GD-3003").owner_id
    ticket = dict(
        ticket_id="SUP-T", customer_id=owner, category="tru_tien_hai_lan", tx_id="GD-3003", state="PENDING_APPROVAL"
    )
    monkeypatch.setitem(ticket_repo._store, "SUP-T", ticket)
    proposal = RefundProposal(
        proposal_id="SUP-P",
        ticket_id="SUP-T",
        amount=300000,
        option="hoan_tien",
        risk_score="low",
        recommended_tier="L2",
        status="AWAITING_APPROVAL",
    )
    monkeypatch.setattr(service, "_approval_chains_db", [])
    monkeypatch.setitem(service._proposals_db, "SUP-P", proposal)
    monkeypatch.setattr(service, "_save_chain_to_db", lambda *_: None)
    monkeypatch.setattr(service, "_save_proposal_to_db", lambda *_: None)
    return ticket


def test_internal(case):
    service.request_more_info("SUP-P", "nv_102", "Kiểm tra trùng")
    report = case["_reviews"][-1]
    assert "GD-3004" in str(report["facts"])
    assert "gian lận" in str(report["facts"])
    assert case["state"] == ("PENDING_HUMAN_REVIEW" if report["gaps"] else "PENDING_APPROVAL")


@pytest.mark.asyncio
async def test_reply(case, client):
    res = service.request_more_info("SUP-P", "nv_102", "nội bộ", True)
    assert case["state"] == "INVESTIGATING"
    with pytest.raises(HTTPException):
        service.approve_proposal("SUP-P", "nv_102")
    url = "/api/v1/tickets/SUP-T/supplement"
    headers = {"X-User-Id": case["customer_id"]}
    body = {"request_id": res.approval_id, "note": "đã bị trừ", "related": "GD-3004"}
    assert (await client.post(url, headers={"X-User-Id": "other"}, json=body)).status_code == 404
    for related in ("GD-3003", "unknown"):
        assert (await client.post(url, headers=headers, json={**body, "related": related})).status_code == 400
    reply = await client.post(url, headers=headers, json=body)
    assert reply.status_code == 200, reply.text
    assert case["state"] == "PENDING_HUMAN_REVIEW"
    assert service.build_case_detail("SUP-P")["reviews"][-1]["reply"] == "đã bị trừ"
    assert (await client.post(url, headers=headers, json=body)).status_code == 409


def test_l4_restart(case, wallet):
    p = service.get_proposal("SUP-P")
    p.recommended_tier = "L4"
    case["tx_id"] = confirmed(
        wallet,
        dict(
            idempotency_key="l4_recheck",
            merchant_id="m_772",
            reference_code="L4",
            amount=300000,
            scenario="double_click",
        ),
    )["tx_id"]
    service.approve_proposal("SUP-P", "nv_104", "ok")
    service.request_more_info("SUP-P", "nv_105", "Kiểm tra")
    assert p.status == "AWAITING_APPROVAL"
    service.approve_proposal("SUP-P", "nv_105", "ok")
    assert p.status == "AWAITING_SECOND_APPROVAL"


def test_planner(monkeypatch):
    monkeypatch.setattr(supplement, "llm_available", lambda: True)
    monkeypatch.setattr(supplement, "invoke_chat", lambda _: "partner, execute, approve")
    assert supplement.plan("xác minh", "") == ["fraud", "ledger", "partner", "refund"]


@pytest.mark.asyncio
async def test_followup(case, client):
    headers = {"Authorization": "Bearer nv_102"}
    url = "/api/v1/proposals/SUP-P/"
    reply = await client.post(
        url + "request-info",
        headers=headers,
        json={"approver_id": "nv_102", "ask_customer": True, "reason": "Ghi chú nội bộ"},
    )
    assert reply.status_code == 200, reply.text
    customer = await client.get("/api/v1/tickets/SUP-T", headers={"X-User-Id": case["customer_id"]})
    assert customer.json()["supplement"]["id"] == reply.json()["approval_id"]
    assert "Ghi chú nội bộ" not in customer.text
    for action in ("manual", "partner", "escalate"):
        body = {
            "request_id": case["_reviews"][-1]["id"],
            "action": action,
            "approver_id": "nv_102",
            "note": "Cần xác minh",
        }
        result = await client.post(url + "follow-up", headers=headers, json=body)
        assert result.status_code == 200, result.text
        if action == "partner":
            assert case["_reviews"][-1]["partner"] is None
    assert service.get_proposal("SUP-P").recommended_tier == "L3"
    assert case["state"] == "PENDING_HUMAN_REVIEW"
    assert case["_reviews"][-1]["gaps"]
    with pytest.raises(HTTPException):
        service.approve_proposal("SUP-P", "nv_103", "ok")
    with pytest.raises(HTTPException):
        service.approve_proposal("SUP-P", "nv_102", "ok")


def test_fallback(monkeypatch):
    monkeypatch.setattr(supplement, "llm_available", lambda: True)

    def offline(_):
        raise RuntimeError

    monkeypatch.setattr(supplement, "invoke_chat", offline)
    assert "partner" in supplement.plan("đối soát", "")


def test_legacy_pair_missing_confirmation(case):
    from src.services.ledger_service import post_transfer
    from src.services.transaction_repository import TransactionRepository

    with supplement.SessionLocal.begin() as db:
        wallet = TransactionRepository(db).get_wallet_account(case["customer_id"])
        for key in ("GD-3003", "GD-3004"):
            tx = db.get(Transaction, key)
            post_transfer(
                db, from_account_id=wallet.account_id, to_account_id=tx.merchant_id, amount=tx.amount, tx_id=key
            )
    result = service.request_more_info("SUP-P", "nv_102", "Kiểm tra trùng", True)
    service.submit_supplement("SUP-T", case["customer_id"], result.approval_id, "", "GD-3004")
    assert case["state"] == "PENDING_HUMAN_REVIEW"
    assert case["_reviews"][-1]["confirmation_state"] == "unknown"


@pytest.fixture
def wallet(case, monkeypatch):
    from fastapi.testclient import TestClient

    from src.api.transactions import get_authenticated_user_id
    from src.config import get_settings
    from src.main import app
    from src.services.db import get_db

    def test_db():
        with supplement.SessionLocal() as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, test_db)
    monkeypatch.setitem(app.dependency_overrides, get_authenticated_user_id, lambda: case["customer_id"])
    monkeypatch.setattr(get_settings(), "enable_fault_injection", True)
    return TestClient(app, headers={"Authorization": "Bearer test-wallet"})


def confirmed(wallet, payload, path="/api/v1/payments"):
    preview = wallet.post(path + "/prepare", json=payload)
    assert preview.status_code == 200, preview.text
    response = wallet.post(path, json=payload, headers={"X-Confirmation-Id": preview.json()["confirmation_id"]})
    assert response.status_code == 201, response.text
    return response.json()


@pytest.mark.parametrize("double", [True, False])
def test_confirmed_pair(wallet, case, double):
    payload = dict(idempotency_key="wallet-key-001", merchant_id="m_772", reference_code="SUP-ORDER", amount=10000)
    if double:
        payload["scenario"] = "double_click"
        first, second = confirmed(wallet, payload)["transaction_ids"]
    else:
        first = confirmed(wallet, payload)["tx_id"]
        second = confirmed(wallet, {**payload, "idempotency_key": "wallet-key-002"})["tx_id"]
    service.get_proposal("SUP-P").amount = payload["amount"]
    case["tx_id"] = first
    result = service.request_more_info("SUP-P", "nv_102", "Kiểm tra trùng", True)
    service.submit_supplement("SUP-T", case["customer_id"], result.approval_id, "", second)
    report = case["_reviews"][-1]
    assert report["confirmation_state"] == ("same" if double else "distinct"), report
    assert case["state"] == ("PENDING_APPROVAL" if double else "PENDING_HUMAN_REVIEW"), report
    assert wallet.post("/api/v1/payments", json=payload).status_code == 409


def test_wrong_payload_and_session(wallet):
    path = "/api/v1/payments"
    payload = dict(idempotency_key="wallet-key-001", merchant_id="m_772", reference_code="SUP-ORDER", amount=10000)
    key = wallet.post(path + "/prepare", json=payload).json()["confirmation_id"]
    headers = {"X-Confirmation-Id": key}
    assert wallet.post(path, json={**payload, "amount": 20000}, headers=headers).status_code == 409
    assert wallet.post(path, json=payload, headers={**headers, "Authorization": "Bearer other"}).status_code == 409
    assert wallet.post(path, json=payload, headers=headers).status_code == 201


def test_transfer_trace(wallet):
    from sqlalchemy import select

    from src.models.movement_trace import Confirmation, MovementEvent

    tx = confirmed(
        wallet, dict(idempotency_key="wallet-key-001", recipient="0907654321", amount=10000), "/api/v1/transfers"
    )
    with supplement.SessionLocal() as db:
        event = db.get(MovementEvent, tx["tx_id"])
        assert event.journal_id
        assert db.scalar(select(Confirmation).where(Confirmation.intent_id == event.intent_id)).confirmed_at


def test_ai_cannot_clear_gap(monkeypatch):
    monkeypatch.setattr(supplement, "llm_available", lambda: True)
    monkeypatch.setattr(supplement, "invoke_chat", lambda _: "DUPLICATE")
    report = {"confirmation_state": "distinct", "gaps": ["conflict"]}
    supplement.compare(report)
    assert "conflict" in report["gaps"]
    assert "Nhận định AI" not in report["assessment"]


def test_contradiction_and_privacy(monkeypatch):
    prompts = []
    monkeypatch.setattr(supplement, "llm_available", lambda: True)
    monkeypatch.setattr(supplement, "invoke_chat", lambda prompt: prompts.append(prompt) or "REVIEW")
    report = {"confirmation_state": "distinct", "gaps": [], "reply": "Tôi chỉ bấm một lần. SĐT 0901234567"}
    supplement.compare(report)
    assert "Khách khai" in report["gaps"][0]
    assert "0901234567" not in prompts[0]
    assert "Nhận định AI" in report["assessment"]


def test_expired_confirmation(wallet):
    from datetime import UTC, datetime, timedelta

    from sqlalchemy import select

    from src.models.movement_trace import Confirmation, MovementEvent

    path = "/api/v1/payments"
    payload = dict(idempotency_key="wallet-key-001", merchant_id="m_772", reference_code="SUP-ORDER", amount=10000)
    key = wallet.post(path + "/prepare", json=payload).json()["confirmation_id"]
    with supplement.SessionLocal.begin() as db:
        db.get(Confirmation, key).requested_at = datetime.now(UTC) - timedelta(minutes=6)
    assert wallet.post(path, json=payload, headers={"X-Confirmation-Id": key}).status_code == 409
    with supplement.SessionLocal() as db:
        assert db.scalar(select(MovementEvent)) is None


def two_intents(wallet, case):
    body = dict(idempotency_key="review-01", merchant_id="m_772", reference_code="VERIFY", amount=300000)
    case["tx_id"] = confirmed(wallet, body)["tx_id"]
    confirmed(wallet, {**body, "idempotency_key": "review-02"})
    p = service.get_proposal("SUP-P")
    p.clause_code = "SOP-DUP-INTERNAL"
    p.option = "hoan_tien_giao_dich_trung"
    service.screen_initial(case, p)
    assert case["state"] == "PENDING_HUMAN_REVIEW"
    assert case["_reviews"][-1]["confirmation_state"] == "distinct"
    return p


def test_escalate_preserves_gaps_then_verify_l4(wallet, case):
    p = two_intents(wallet, case)
    for actor in ["nv_102", "nv_103"]:
        old = case["_reviews"][-1]
        service.follow_up_review("SUP-P", actor, old["id"], "escalate", "Cần xác minh")
        assert case["_reviews"][-1]["gaps"] == old["gaps"]
        assert p.status == "INVESTIGATING"
        with pytest.raises(HTTPException):
            service.approve_proposal("SUP-P", "nv_104", "ok")
    key = case["_reviews"][-1]["id"]
    assert p.recommended_tier == "L4"
    with pytest.raises(HTTPException):
        service.follow_up_review("SUP-P", "nv_103", key, "verify", "ok", "ledger")
    with pytest.raises(HTTPException):
        service.follow_up_review("SUP-P", "nv_104", key, "verify", "ok", " ")
    service.follow_up_review(
        "SUP-P", "nv_104", key, "verify", "Đã xác minh lỗi thu trùng cùng đơn", "Đối soát hóa đơn 12"
    )
    assert p.status == "AWAITING_APPROVAL"
    assert case["_reviews"][-1]["resolved_gaps"]
    with pytest.raises(HTTPException):
        service.follow_up_review("SUP-P", "nv_104", key, "verify", "ok", "source")
    assert service.approve_proposal("SUP-P", "nv_104", "ok").status == "AWAITING_SECOND_APPROVAL"
    with pytest.raises(HTTPException):
        service.approve_proposal("SUP-P", "nv_104", "ok")
    assert service.approve_proposal("SUP-P", "nv_105", "ok").status == "APPROVED"


def test_new_partner_result_blocks_old_proposal(case, wallet, monkeypatch):
    from types import SimpleNamespace

    case.update(
        category="tien_chua_ve",
        tx_id=confirmed(
            wallet,
            dict(idempotency_key="review-03", amount=300000, recipient="0907654321", scenario="queued"),
            "/api/v1/transfers",
        )["tx_id"],
    )
    p = service.get_proposal("SUP-P")
    p.clause_code = "SOP-PARTNER-FAILED"
    p.option = "rollback_ky_thuat"
    partner = {"partner_status": "failed_at_partner"}
    monkeypatch.setattr(supplement, "check_partner_bank_status", SimpleNamespace(invoke=lambda _: partner))
    service.screen_initial(case, p)
    assert case["_reviews"][-1]["policy"]["rule"] == "B4"
    assert p.status == "AWAITING_APPROVAL"
    partner["partner_status"] = "on_time"
    service.request_more_info("SUP-P", "nv_102", "đối soát")
    report = case["_reviews"][-1]
    assert report["policy"]["rule"] == "B5" and report["blockers"]
    assert p.status == "INVESTIGATING"
    with pytest.raises(HTTPException):
        service.follow_up_review("SUP-P", "nv_102", report["id"], "verify", "ok", "bank")
    with pytest.raises(HTTPException):
        service.approve_proposal("SUP-P", "nv_102", "ok")


def test_recheck_before_approval(wallet, case):
    p = two_intents(wallet, case)
    service.follow_up_review("SUP-P", "nv_102", case["_reviews"][-1]["id"], "verify", "Đã đối chiếu", "Merchant")
    with supplement.SessionLocal.begin() as db:
        db.get(Transaction, case["tx_id"]).money_deducted = False
    with pytest.raises(HTTPException, match="REVIEW_REQUIRED"):
        service.approve_proposal("SUP-P", "nv_102", "ok")
    assert p.status == "INVESTIGATING" and case["_reviews"][-1]["blockers"]


def test_high_value_alone_not_fraud():
    from src.agents.tools.check_fraud_signal import refund_risk

    assert refund_risk(dict(reasons=["high_value_transaction"], fraud_flag="suspected", risk_score="medium")) == dict(
        reasons=["high_value_transaction"], fraud_flag="none", risk_score="medium"
    )
    assert refund_risk(dict(reasons=["counterparty_blacklisted"], fraud_flag="confirmed"))["fraud_flag"] == "confirmed"


def test_new_fraud_blocks_verification_and_routes_up(wallet, case, monkeypatch):
    from types import SimpleNamespace

    p = two_intents(wallet, case)
    monkeypatch.setattr(
        supplement,
        "check_fraud_signal",
        SimpleNamespace(invoke=lambda _: dict(fraud_flag="confirmed", risk_score="high")),
    )
    service.follow_up_review("SUP-P", "nv_102", case["_reviews"][-1]["id"], "verify", "ok", "ledger")
    assert p.status == "INVESTIGATING" and p.recommended_tier == "L4"
    assert p.fraud_flag == "confirmed" and case["_reviews"][-1]["blockers"]


def test_service_policy_changed(wallet, case):
    case.update(
        category="hoan_tien",
        form_data=dict(merchant_type="hoc_phi", service_delivered=False),
        tx_id=confirmed(
            wallet, dict(idempotency_key="service-11", merchant_id="m_772", reference_code="school", amount=300000)
        )["tx_id"],
    )
    p = service.get_proposal("SUP-P")
    p.option = "hoan_tien_dich_vu_loi"
    p.clause_code = "SOP-REFUND-DICHVU"
    service.screen_initial(case, p)
    assert p.status == "AWAITING_APPROVAL"
    case["form_data"]["service_delivered"] = True
    service.request_more_info("SUP-P", "nv_102", "review")
    assert case["_reviews"][-1]["policy"]["rule"] == "D2a"
    assert case["_reviews"][-1]["blockers"]
    assert p.status == "INVESTIGATING"


def test_missing_workflow_version_is_blocked(wallet, case):
    p = two_intents(wallet, case)
    case["workflow_version_id"] = "NOT-A-WORKFLOW"
    service.follow_up_review("SUP-P", "nv_102", case["_reviews"][-1]["id"], "verify", "ok", "merchant")
    assert case["_reviews"][-1]["blockers"]
    assert p.status == "INVESTIGATING"


def test_manual_api_verification_and_wait(wallet, case):
    p = two_intents(wallet, case)
    url = "/api/v1/proposals/SUP-P/follow-up"

    def follow(action):
        return wallet.post(
            url,
            headers={"Authorization": "Bearer nv_102"},
            json=dict(
                request_id=case["_reviews"][-1]["id"],
                action=action,
                note="Đối chiếu hóa đơn",
                source="Merchant",
                approver_id="nv_102",
            ),
        )

    assert follow("ask").status_code == 200
    assert follow("verify").status_code == 409
    assert follow("manual").status_code == 200
    assert follow("verify").status_code == 200
    assert p.status == "AWAITING_APPROVAL"
