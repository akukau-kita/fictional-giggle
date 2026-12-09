from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Float, Integer, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from aml_engine.database.models import Base


class MuleIndicatorModel(Base):
    __tablename__ = "mule_indicators"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[str] = mapped_column(String(64), index=True)
    fan_in: Mapped[int] = mapped_column(Integer, default=0)
    fan_out: Mapped[int] = mapped_column(Integer, default=0)
    avg_hold_hours: Mapped[float] = mapped_column(Float, default=0.0)
    txn_count_24h: Mapped[int] = mapped_column(Integer, default=0)
    round_amount_ratio: Mapped[float] = mapped_column(Float, default=0.0)
    mule_score: Mapped[float] = mapped_column(Float, default=0.0)
    computed_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class StructuringEventModel(Base):
    __tablename__ = "structuring_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[str] = mapped_column(String(64), index=True)
    threshold: Mapped[float] = mapped_column(Numeric(18, 2))
    txn_count: Mapped[int] = mapped_column(Integer)
    aggregate: Mapped[float] = mapped_column(Numeric(18, 2))
    window_start: Mapped[datetime] = mapped_column(DateTime)
    window_end: Mapped[datetime] = mapped_column(DateTime)
    evidence: Mapped[str] = mapped_column(Text, default="{}")


class STRFilingModel(Base):
    __tablename__ = "str_filings"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[str] = mapped_column(String(64), index=True)
    filed_by: Mapped[str] = mapped_column(String(128))
    filed_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    regulator_ref: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    narrative: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(32), default="DRAFT")   # DRAFT|FILED|ACKNOWLEDGED|UNDER_INVESTIGATION|PROSECUTED|CLOSED_NO_ACTION
    outcome: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    outcome_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    outcome_notes: Mapped[str] = mapped_column(Text, default="")


class EDDActionModel(Base):
    __tablename__ = "edd_actions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    account_id: Mapped[str] = mapped_column(String(64), index=True)
    action: Mapped[str] = mapped_column(String(32))  # RESTRICT|BLOCK|CLOSE|LIFT
    reason: Mapped[str] = mapped_column(Text)
    requested_by: Mapped[str] = mapped_column(String(128))
    approved_by: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="PENDING")  # PENDING|APPROVED|REJECTED|EXECUTED
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    effective_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)


class IntelligenceEntryModel(Base):
    __tablename__ = "intelligence_entries"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_id: Mapped[str] = mapped_column(String(64), index=True)
    source: Mapped[str] = mapped_column(String(64))
    category: Mapped[str] = mapped_column(String(64))  # ADVERSE_MEDIA|REGULATOR|INDUSTRY|SANCTIONS
    title: Mapped[str] = mapped_column(String(255))
    detail: Mapped[str] = mapped_column(Text, default="")
    severity: Mapped[str] = mapped_column(String(16), default="MEDIUM")
    external_ref: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    received_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
