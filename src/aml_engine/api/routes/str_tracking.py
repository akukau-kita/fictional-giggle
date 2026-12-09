from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from aml_engine.database.connection import session_scope
from aml_engine.database.models_advanced import STRFilingModel
from aml_engine.security.auth import require_role, require_user
from aml_engine.str_tracking.tracker import STRTracker

router = APIRouter(prefix="/api/str", tags=["str-tracking"])


class DraftIn(BaseModel):
    case_id: str
    narrative: str


class SubmitIn(BaseModel):
    regulator_ref: str


class OutcomeIn(BaseModel):
    outcome: str  # PROSECUTED | CLOSED_NO_ACTION | UNDER_INVESTIGATION
    notes: str = ""


@router.post("/draft")
def create_draft(body: DraftIn, user: dict = Depends(require_user)):
    with session_scope() as s:
        return STRTracker(s).draft(body.case_id, user["sub"], body.narrative)


@router.post("/{filing_id}/submit")
def submit(filing_id: int, body: SubmitIn, user: dict = Depends(require_user)):
    with session_scope() as s:
        try:
            return STRTracker(s).submit(filing_id, body.regulator_ref, user["sub"])
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))


@router.post("/{filing_id}/acknowledge")
def acknowledge(filing_id: int, user: dict = Depends(require_user)):
    with session_scope() as s:
        try:
            return STRTracker(s).acknowledge(filing_id, user["sub"])
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))


@router.post("/{filing_id}/outcome")
def outcome(filing_id: int, body: OutcomeIn, user: dict = Depends(require_role("admin", "compliance_officer"))):
    with session_scope() as s:
        try:
            return STRTracker(s).record_outcome(filing_id, body.outcome, body.notes, user["sub"])
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))


@router.get("/funnel")
def funnel(user: dict = Depends(require_user)):
    with session_scope() as s:
        return STRTracker(s).funnel()


@router.get("")
def list_filings(user: dict = Depends(require_user)):
    with session_scope() as s:
        rows = list(s.scalars(select(STRFilingModel)))
        return [{"id": r.id, "case_id": r.case_id, "status": r.status,
                 "regulator_ref": r.regulator_ref, "outcome": r.outcome}
                for r in rows]
