"""Account restriction / blocking / relationship closure — the 'act' step."""
from __future__ import annotations

from datetime import datetime, timezone

from aml_engine.database.models import AuditLogModel
from aml_engine.database.models_advanced import EDDActionModel


class EDDWorkflow:
    def __init__(self, session):
        self.s = session

    def request(self, account_id: str, action: str, reason: str, requested_by: str) -> dict:
        if action not in ("RESTRICT", "BLOCK", "CLOSE", "LIFT"):
            raise ValueError(f"unknown action {action}")
        row = EDDActionModel(account_id=account_id, action=action, reason=reason,
                             requested_by=requested_by, status="PENDING")
        self.s.add(row)
        self.s.flush()
        self.s.add(AuditLogModel(actor=requested_by, action=f"EDD_REQUEST_{action}",
                                 case_id=None, detail={"account_id": account_id, "reason": reason[:200]}))
        return {"id": row.id, "status": row.status}

    def approve(self, request_id: int, approver: str) -> dict:
        row = self.s.get(EDDActionModel, request_id)
        if not row:
            raise ValueError("request not found")
        if row.requested_by == approver:
            raise ValueError("four-eyes: approver must differ from requester")
        row.approved_by = approver
        row.status = "APPROVED"
        self.s.add(AuditLogModel(actor=approver, action="EDD_APPROVED",
                                 case_id=None, detail={"request_id": request_id, "account_id": row.account_id, "action": row.action}))
        return {"id": row.id, "status": row.status}

    def execute(self, request_id: int, actor: str) -> dict:
        row = self.s.get(EDDActionModel, request_id)
        if not row or row.status != "APPROVED":
            raise ValueError("not approved")
        row.status = "EXECUTED"
        row.effective_at = datetime.now(timezone.utc)
        self.s.add(AuditLogModel(actor=actor, action=f"EDD_EXECUTED_{row.action}",
                                 case_id=None, detail={"request_id": request_id, "account_id": row.account_id, "reason": row.reason[:100]}))
        return {"id": row.id, "status": row.status, "effective_at": row.effective_at.isoformat()}

    def bulk_block(self, account_ids: list[str], reason: str, by: str) -> dict:
        """Mass-disruption: block many accounts (mirrors OJK-style EDD sweeps)."""
        results = [self.request(a, "BLOCK", reason, by) for a in account_ids]
        # system auto-approve/execute for bulk (admin-only route guards this)
        for r in results:
            row = self.s.get(EDDActionModel, r["id"])
            row.approved_by = "system-approver"
            row.status = "APPROVED"
            self.s.flush()
            self.execute(r["id"], "system")
        return {"blocked": len(results), "account_ids": account_ids}
