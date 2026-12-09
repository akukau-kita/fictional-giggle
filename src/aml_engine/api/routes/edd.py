from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from aml_engine.database.connection import session_scope
from aml_engine.database.models_advanced import EDDActionModel
from aml_engine.edd.workflow import EDDWorkflow
from aml_engine.security.auth import require_role, require_user

router = APIRouter(prefix="/api/edd", tags=["edd"])


class RequestIn(BaseModel):
    account_id: str
    action: str  # RESTRICT | BLOCK | CLOSE | LIFT
    reason: str


class BulkBlockIn(BaseModel):
    account_ids: list[str]
    reason: str


@router.post("/request")
def request_action(body: RequestIn, user: dict = Depends(require_user)):
    with session_scope() as s:
        r = EDDWorkflow(s).request(body.account_id, body.action, body.reason, user["sub"])
        return r


@router.post("/{request_id}/approve")
def approve(request_id: int, user: dict = Depends(require_role("compliance_officer", "admin"))):
    with session_scope() as s:
        try:
            return EDDWorkflow(s).approve(request_id, user["sub"])
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))


@router.post("/{request_id}/execute")
def execute(request_id: int, user: dict = Depends(require_role("compliance_officer", "admin"))):
    with session_scope() as s:
        try:
            return EDDWorkflow(s).execute(request_id, user["sub"])
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))


@router.post("/bulk-block")
def bulk_block(body: BulkBlockIn, user: dict = Depends(require_role("admin"))):
    with session_scope() as s:
        return EDDWorkflow(s).bulk_block(body.account_ids, body.reason, user["sub"])


@router.get("")
def list_actions(user: dict = Depends(require_user)):
    with session_scope() as s:
        rows = list(s.scalars(select(EDDActionModel)))
        return [{"id": r.id, "account_id": r.account_id, "action": r.action,
                 "status": r.status, "approved_by": r.approved_by, "requested_by": r.requested_by}
                for r in rows]
