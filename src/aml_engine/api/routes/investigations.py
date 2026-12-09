import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select

from aml_engine.core.config import get_config
from aml_engine.database.connection import session_scope
from aml_engine.database.models import AuditLogModel, InvestigationCaseModel
from aml_engine.security.auth import require_role, require_user

router = APIRouter(prefix="/investigations", tags=["investigations"])


@router.get("")
def list_cases(user: dict = Depends(require_user)):
    with session_scope() as s:
        rows = s.scalars(select(InvestigationCaseModel).order_by(InvestigationCaseModel.created_at.desc())).all()
        return [
            {
                "case_id": c.case_id,
                "entity_id": c.entity_id,
                "status": c.status,
                "notes": c.notes,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in rows
        ]


@router.get("/{cid}")
def get_case(cid: str, user: dict = Depends(require_user)):
    with session_scope() as s:
        c = s.get(InvestigationCaseModel, cid)
        if not c:
            raise HTTPException(status_code=404, detail="case not found")
        return {"case_id": c.case_id, "entity_id": c.entity_id, "status": c.status, "notes": c.notes}


@router.post("/{cid}/close")
def close_case(cid: str, user: dict = Depends(require_role("compliance_officer", "admin"))):
    with session_scope() as s:
        c = s.get(InvestigationCaseModel, cid)
        if not c:
            raise HTTPException(status_code=404, detail="case not found")
        c.status = "CLOSED"
        c.updated_at = datetime.now(timezone.utc)
        s.add(AuditLogModel(case_id=cid, actor=user["sub"], action="CASE_CLOSED", detail={"status": "CLOSED"}))
        return {"ok": True, "case_id": cid, "status": c.status}


@router.get("/{cid}/str")
def get_str_draft(cid: str, user: dict = Depends(require_user)):
    cfg = get_config()
    p = Path(cfg.reporting.output_dir) / f"{cid}.json"
    if not p.exists():
        # fallback: find any report for same entity
        with session_scope() as s:
            c = s.get(InvestigationCaseModel, cid)
            if c:
                # look for a report matching entity
                for cand in sorted(Path(cfg.reporting.output_dir).glob("*.json")):
                    try:
                        data = json.loads(cand.read_text())
                        if data.get("entity_id") == c.entity_id:
                            return data
                    except Exception:
                        continue
        raise HTTPException(status_code=404, detail="STR draft not generated yet")
    return json.loads(p.read_text())


class STRPatch(BaseModel):
    section: str
    text: str
    actor_comment: str = ""
    action_taken: str | None = None  # e.g. MONITOR|EDD|RESTRICT|EXIT|STR_FILED
    officer_determination: str | None = None  # e.g. ESCALATE|NO_ACTION|FILE_STR


@router.patch("/{cid}/str")
def edit_str(cid: str, patch: STRPatch, user: dict = Depends(require_role("compliance_officer", "admin"))):
    cfg = get_config()
    p = Path(cfg.reporting.output_dir) / f"{cid}.json"
    report = None
    if p.exists():
        report = json.loads(p.read_text())
    else:
        # find by entity
        with session_scope() as s:
            c = s.get(InvestigationCaseModel, cid)
            if c:
                for cand in sorted(Path(cfg.reporting.output_dir).glob("*.json")):
                    try:
                        data = json.loads(cand.read_text())
                        if data.get("entity_id") == c.entity_id:
                            p = cand
                            report = data
                            break
                    except Exception:
                        continue
    if report is None:
        raise HTTPException(status_code=404, detail="STR draft not generated yet")
    report.setdefault("officer_edits", []).append({
        "section": patch.section,
        "text": patch.text,
        "by": user["sub"],
        "at": datetime.now(timezone.utc).isoformat(),
        "comment": patch.actor_comment,
    })
    if patch.action_taken:
        report.setdefault("actions_taken", []).append({
            "action": patch.action_taken, "by": user["sub"], "at": datetime.now(timezone.utc).isoformat(), "comment": patch.actor_comment
        })
    if patch.officer_determination:
        report["officer_determination"] = patch.officer_determination
        report["officer_rationale"] = patch.text
    p.write_text(json.dumps(report, indent=2))
    with session_scope() as s:
        s.add(AuditLogModel(case_id=cid, actor=user["sub"], action="STR_EDIT",
                            detail={"section": patch.section, "comment": patch.actor_comment,
                                    "action_taken": patch.action_taken, "officer_determination": patch.officer_determination}))
    return {"ok": True, "edits": len(report["officer_edits"])}


@router.get("/{cid}/export.json")
def export_case_json(cid: str, user: dict = Depends(require_user)):
    return get_str_draft(cid, user)
