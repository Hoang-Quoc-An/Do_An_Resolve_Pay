"""One server challenge per wallet confirmation and one link per resulting transaction."""

from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from src.services.db import Base


class Confirmation(Base):
    __tablename__ = "wallet_confirmation"

    confirmation_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    owner_id: Mapped[str] = mapped_column(ForeignKey("customer.customer_id"))
    session_hash: Mapped[str] = mapped_column(String(64))
    payload_hash: Mapped[str] = mapped_column(String(64))
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    intent_id: Mapped[str | None] = mapped_column(ForeignKey("transfer_intent.intent_id"), unique=True)


class MovementEvent(Base):
    __tablename__ = "movement_event"

    tx_id: Mapped[str] = mapped_column(ForeignKey("transaction.tx_id"), primary_key=True)
    intent_id: Mapped[str] = mapped_column(ForeignKey("transfer_intent.intent_id"), index=True)
    journal_id: Mapped[str | None] = mapped_column(String(36), unique=True)
    outcome: Mapped[str] = mapped_column(String(32))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
