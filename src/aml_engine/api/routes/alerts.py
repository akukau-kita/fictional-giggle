from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from aml_engine.database.connection import session_scope
from aml_engine.database.models import AuditLogModel, DetectionFindingModel, InvestigationCaseModel
from aml_engine.security.auth import require_role, require_user

router = APIRouter(prefix="/alerts", tags=["alerts"])


@router.get("")
def list_alerts(user: dict = Depends(require_user)):
    with session_scope() as s:
        rows = s.scalars(
            select(DetectionFindingModel).where(DetectionFindingModel.status == "REVIEW_REQUIRED")
        ).all()
        return [
            {
                "id": f.id,
                "rule_id": f.rule_id,
                "transaction_id": f.transaction_id,
                "entity_id": f.entity_id,
                "status": f.status,
                "evidence": f.evidence,
                "triage_status": getattr(f, "triage_status", "NEW"),
            }
            for f in rows
        ]


class TriageIn(BaseModel):
    status: str  # ACKNOWLEDGED | DISMISSED | ESCALATED
    reason: str = ""


@router.post("/{finding_id}/triage")
def triage(finding_id: int, body: TriageIn, user: dict = Depends(require_role("analyst", "compliance_officer", "admin"))):
    if body.status not in ("ACKNOWLEDGED", "DISMISSED", "ESCALATED"):
        raise HTTPException(status_code=400, detail="invalid status")
    with session_scope() as s:
        f = s.get(DetectionFindingModel, finding_id)
        if not f:
            raise HTTPException(status_code=404, detail="finding not found")
        f.triage_status = body.status
        f.triage_by = user["sub"]
        f.triage_at = datetime.now(timezone.utc)
        f.triage_reason = body.reason
        s.add(AuditLogModel(case_id=None, actor=user["sub"], action=f"TRIAGE_{body.status}",
                            detail={"finding_id": finding_id, "reason": body.reason, "entity_id": f.entity_id}))
        case_id = None
        if body.status == "ESCALATED" and f.entity_id:
            case_id = f"CASE-{f.entity_id}-{finding_id}"
            existing = s.get(InvestigationCaseModel, case_id)
            if not existing:
                s.add(InvestigationCaseModel(case_id=case_id, entity_id=f.entity_id, status="OPEN",
                                             notes=f"Escalated from finding {finding_id}: {body.reason}"))
                s.add(AuditLogModel(case_id=case_id, actor=user["sub"], action="CASE_CREATED",
                                    detail={"source": "triage_escalation", "finding_id": finding_id}))
        return {"ok": True, "status": body.status, "case_id": case_id}
