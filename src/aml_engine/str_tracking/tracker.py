"""Closes the prosecution-bottleneck gap: from filing to outcome."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select

from aml_engine.database.models import AuditLogModel
from aml_engine.database.models_advanced import STRFilingModel


class STRTracker:
    def __init__(self, session):
        self.s = session

    def draft(self, case_id: str, filed_by: str, narrative: str) -> dict:
        row = STRFilingModel(case_id=case_id, filed_by=filed_by,
                             narrative=narrative, status="DRAFT")
        self.s.add(row)
        self.s.flush()
        self.s.add(AuditLogModel(actor=filed_by, action="STR_DRAFTED", case_id=case_id,
                                 detail={"filing_id": row.id}))
        return {"id": row.id, "status": row.status}

    def submit(self, filing_id: int, regulator_ref: str, by: str) -> dict:
        row = self.s.get(STRFilingModel, filing_id)
        if not row:
            raise ValueError("filing not found")
        row.status = "FILED"
        row.regulator_ref = regulator_ref
        self.s.add(AuditLogModel(actor=by, action="STR_FILED",
                                 case_id=row.case_id, detail={"regulator_ref": regulator_ref, "filing_id": filing_id}))
        return {"id": row.id, "status": row.status}

    def acknowledge(self, filing_id: int, by: str) -> dict:
        row = self.s.get(STRFilingModel, filing_id)
        if not row:
            raise ValueError("filing not found")
        row.status = "ACKNOWLEDGED"
        self.s.add(AuditLogModel(actor=by, action="STR_ACKNOWLEDGED",
                                 case_id=row.case_id, detail={"filing_id": filing_id}))
        return {"id": row.id, "status": row.status}

    def record_outcome(self, filing_id: int, outcome: str, notes: str, by: str) -> dict:
        """outcome: PROSECUTED | CLOSED_NO_ACTION | UNDER_INVESTIGATION"""
        row = self.s.get(STRFilingModel, filing_id)
        if not row:
            raise ValueError("filing not found")
        row.status = outcome
        row.outcome = outcome
        row.outcome_at = datetime.now(timezone.utc)
        row.outcome_notes = notes
        self.s.add(AuditLogModel(actor=by, action=f"STR_OUTCOME_{outcome}",
                                 case_id=row.case_id, detail={"filing_id": filing_id, "notes": notes[:200]}))
        return {"id": row.id, "outcome": outcome}

    def funnel(self) -> dict:
        from collections import Counter
        rows = list(self.s.scalars(select(STRFilingModel)))
        stages = Counter(r.status for r in rows)
        filed = sum(stages.get(k, 0) for k in ("FILED", "ACKNOWLEDGED", "UNDER_INVESTIGATION", "PROSECUTED", "CLOSED_NO_ACTION"))
        return {
            "total": len(rows),
            "by_status": dict(stages),
            "filed": filed,
            "prosecuted": stages.get("PROSECUTED", 0),
            "closed_no_action": stages.get("CLOSED_NO_ACTION", 0),
        }
