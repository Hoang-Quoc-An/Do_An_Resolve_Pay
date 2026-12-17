"""Bind a confirmation to the exact authenticated request. Never store bearer tokens."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import update

from src.models.movement_trace import Confirmation, MovementEvent


def digest(value):
    return sha256(value.encode()).hexdigest()


def fingerprint(payload):
    return digest(type(payload).__name__ + payload.model_dump_json())


def prepare(db, owner, authorization, payload):
    challenge = Confirmation(
        confirmation_id=str(uuid4()),
        owner_id=owner,
        session_hash=digest(authorization),
        payload_hash=fingerprint(payload),
        requested_at=datetime.now(UTC),
    )
    db.add(challenge)
    db.commit()
    return {"confirmation_id": challenge.confirmation_id}


def bind_confirmation(db, intent, payload, authorization, confirmation_id):
    # Older API clients have no challenge. Keep their events explicitly unverified.
    if confirmation_id is None:
        return
    now = datetime.now(UTC)
    result = db.execute(
        update(Confirmation)
        .where(
            Confirmation.confirmation_id == confirmation_id,
            Confirmation.owner_id == intent.owner_id,
            Confirmation.session_hash == digest(authorization),
            Confirmation.payload_hash == fingerprint(payload),
            Confirmation.requested_at >= now - timedelta(minutes=5),
            Confirmation.intent_id.is_(None),
        )
        .values(confirmed_at=now, intent_id=intent.intent_id)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "INVALID_OR_EXPIRED_CONFIRMATION")


def record_event(db, intent, tx, journal):
    db.add(
        MovementEvent(
            tx_id=tx.tx_id,
            intent_id=intent.intent_id,
            journal_id=journal,
            outcome=tx.status.value,
            recorded_at=datetime.now(UTC),
        )
    )
