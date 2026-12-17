import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from src.api.transfers import get_authenticated_user_id
from src.config import get_settings
from src.main import app
from src.models.transaction import Account, Transaction
from src.models.transfer_intent import TransferIntent
from src.services.db import get_db, init_db, seed_database


@pytest.fixture
def transfer_db(tmp_path, monkeypatch):
    engine = create_engine(f"sqlite:///{tmp_path / 'internal.db'}")
    init_db(engine)
    seed_database(engine)
    with Session(engine) as db:
        monkeypatch.setitem(app.dependency_overrides, get_db, lambda: db)
        monkeypatch.setitem(app.dependency_overrides, get_authenticated_user_id, lambda: "cus_882")
        yield db
    engine.dispose()


def balances(db):
    return dict(db.execute(select(Account.account_id, Account.balance)).all())


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("recipient", "scenario", "expected"),
    [
        ("linked_wallet", None, 422),
        ("0907654321", "partner_delayed", 422),
        ("0907654321", "partner_failed", 422),
        ("0907654321", "partner_on_time", 422),
        ("0900000000", None, 404),
        ("0901234567", None, 422),
        ("0907654321", None, 201),
    ],
)
async def test_internal_transfer(client, transfer_db, recipient, scenario, expected):
    before = balances(transfer_db)
    payload = {"idempotency_key": "internal-test", "recipient": recipient, "amount": 100000}
    if scenario:
        payload["scenario"] = scenario
    response = await client.post("/api/v1/transfers", json=payload)
    assert response.status_code == expected, response.text
    if expected == 201:
        assert response.json()["status"] == "SUCCESS"
        before["acc_882"] -= 100000
        before["acc_777"] += 100000
    else:
        assert transfer_db.scalar(select(TransferIntent)) is None
    assert balances(transfer_db) == before


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "scenario,status,deducted",
    [
        ("blocked_before_debit", "FAILED", False),
        ("failed_after_debit", "FAILED", True),
        ("queued", "PENDING", True),
    ],
)
async def test_internal_scenarios(client, transfer_db, monkeypatch, scenario, status, deducted):
    before = balances(transfer_db)
    payload = {"idempotency_key": "scenario-test", "recipient": "0907654321", "amount": 100000, "scenario": scenario}
    monkeypatch.setattr(get_settings(), "enable_fault_injection", False)
    assert (await client.post("/api/v1/transfers", json=payload)).status_code == 403
    assert balances(transfer_db) == before
    monkeypatch.setattr(get_settings(), "enable_fault_injection", True)
    response = await client.post("/api/v1/transfers", json=payload)
    assert response.status_code == 201, response.text
    result = response.json()
    assert result["status"] == status and result["money_deducted"] is deducted
    tx = transfer_db.get(Transaction, result["tx_id"])
    assert tx.is_simulated and tx.counterparty_id == "cus_777" and tx.partner_reference is None
    assert (await client.post("/api/v1/transfers", json=payload)).status_code == 409
    if deducted:
        before["acc_882"] -= 100000
        before["acc_suspense"] += 100000
    assert balances(transfer_db) == before


@pytest.mark.asyncio
async def test_wallet_credit_visible_once_to_recipient(client, transfer_db, monkeypatch):
    monkeypatch.setattr(get_settings(), "enable_fault_injection", True)
    transfer_db.add(Account(account_id="test_910", customer_id="cus_910", type="personal", balance=0, status="active"))
    transfer_db.commit()
    tx_ids = []
    for scenario in ("blocked_before_debit", "failed_after_debit", "queued", None):
        response = await client.post(
            "/api/v1/transfers",
            json={
                "recipient": "0907654321",
                "amount": 100000,
                "idempotency_key": f"wallet-{scenario}",
                "scenario": scenario,
            },
        )
        assert response.status_code == 201
        tx_ids.append(response.json()["tx_id"])
    tx_id = tx_ids[-1]
    after_transfer = balances(transfer_db)

    async def history(user, limit=100):
        monkeypatch.setitem(app.dependency_overrides, get_authenticated_user_id, lambda: user)
        response = await client.get("/api/v1/wallet/transactions", params={"limit": limit})
        assert response.status_code == 200
        return [item for item in response.json()["transactions"] if item["tx_id"] in tx_ids]

    sent = await history("cus_882")
    assert len(sent) == 4 and not any(item["incoming"] for item in sent)
    received = await history("cus_777")
    assert len(received) == 1
    item = received[0]
    assert item["tx_id"] == tx_id and item["amount"] == 100000 and item["incoming"]
    assert not item["money_deducted"] and item["status"] == "SUCCESS"
    assert item["reference_code"] is None and item["counterparty_id"] is None
    assert await history("cus_777") == received
    assert await history("cus_910") == []
    assert balances(transfer_db) == after_transfer
    # A successful status alone does not prove the wallet was credited.
    transfer_db.get(Transaction, tx_id).counterparty_id = "cus_910"
    transfer_db.flush()
    assert await history("cus_910") == []
