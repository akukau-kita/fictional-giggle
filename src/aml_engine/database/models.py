from __future__ import annotations

from datetime import datetime, timezone

def _utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)
from decimal import Decimal
from typing import Optional

from sqlalchemy import JSON, Boolean, DateTime, Integer, Numeric, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class CompanyModel(Base):
    __tablename__ = "companies"

    company_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    company_name: Mapped[str] = mapped_column(String(255))
    registration_number: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    business_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    merchant_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    risk_status: Mapped[str] = mapped_column(String(32), default="UNASSESSED")
    suspected_gambling_link: Mapped[bool] = mapped_column(Boolean, default=False)
    owner_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)


class TransactionModel(Base):
    __tablename__ = "transactions"

    transaction_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_account: Mapped[str] = mapped_column(String(64), index=True)
    destination_account: Mapped[str] = mapped_column(String(64), index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    currency: Mapped[str] = mapped_column(String(8), default="MYR")
    transaction_time: Mapped[datetime] = mapped_column(DateTime, index=True)
    payment_channel: Mapped[str] = mapped_column(String(64))
    transaction_reference: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    merchant_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    transaction_purpose: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)


class DetectionFindingModel(Base):
    __tablename__ = "detection_findings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_id: Mapped[str] = mapped_column(String(32), index=True)
    transaction_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    entity_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(32), index=True)
    evidence: Mapped[dict] = mapped_column(JSON, default=dict)
    triage_status: Mapped[str] = mapped_column(String(32), default="NEW", index=True)
    triage_by: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    triage_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    triage_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class RiskAssessmentModel(Base):
    __tablename__ = "risk_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_id: Mapped[str] = mapped_column(String(64), index=True)
    score: Mapped[Decimal] = mapped_column(Numeric(6, 4))
    classification: Mapped[str] = mapped_column(String(32))
    explanation: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)


class InvestigationCaseModel(Base):
    __tablename__ = "investigation_cases"

    case_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    entity_id: Mapped[str] = mapped_column(String(64), index=True)
    status: Mapped[str] = mapped_column(String(32), default="OPEN")
    notes: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow, onupdate=_utcnow)


class AuditLogModel(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(64))
    actor: Mapped[str] = mapped_column(String(128), default="system")
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)
