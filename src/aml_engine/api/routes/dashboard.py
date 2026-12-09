from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
import asyncio, json

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select, func

from aml_engine.database.connection import session_scope
from aml_engine.database.models import (
    TransactionModel, DetectionFindingModel, RiskAssessmentModel,
    InvestigationCaseModel, CompanyModel,
)
from aml_engine.security.auth import require_user

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


def _latest_risk_map(s):
    latest = {}
    for r in s.scalars(select(RiskAssessmentModel)).all():
        if r.entity_id not in latest or r.id > latest[r.entity_id].id:
            latest[r.entity_id] = r
    return latest


def _summary():
    with session_scope() as s:
        s.expire_all()
        txns = s.scalars(select(TransactionModel)).all()
        findings = s.scalars(select(DetectionFindingModel)).all()
        cases = s.scalars(select(InvestigationCaseModel)).all()
        risks = _latest_risk_map(s)

        alerts = [f for f in findings if f.status == "REVIEW_REQUIRED" and getattr(f, "triage_status", "NEW") in ("NEW", "ACKNOWLEDGED", "ESCALATED")]
        avg = (sum(float(r.score) for r in risks.values()) / len(risks)) if risks else 0.0

        now = datetime.now(timezone.utc)
        cut1 = now - timedelta(hours=24)
        cut2 = now - timedelta(hours=48)
        def _aware(dt):
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        recent_tx = [t for t in txns if _aware(t.transaction_time) >= cut1]
        prev_tx = [t for t in txns if cut2 <= _aware(t.transaction_time) < cut1]

        high_open = [r for r in risks.values() if r.classification == "HIGH"]
        untriaged = [f for f in findings if f.status == "REVIEW_REQUIRED" and getattr(f, "triage_status", "NEW") == "NEW"]
        escalated = [f for f in findings if getattr(f, "triage_status", None) == "ESCALATED"]
        cases_without_str = []
        # best-effort: case without a report file
        try:
            from aml_engine.core.config import get_config
            from pathlib import Path
            out = Path(get_config().reporting.output_dir)
            for c in cases:
                if not (out / f"{c.case_id}.json").exists():
                    cases_without_str.append(c.case_id)
        except Exception:
            pass
        return {
            "transactions_total": len(txns),
            "amount_total": float(sum(float(t.amount) for t in txns)),
            "alerts_open": len(alerts),
            "alerts_untriaged": len(untriaged),
            "alerts_escalated": len(escalated),
            "high_risk_entities": len(high_open),
            "cases_open": len([c for c in cases if c.status == "OPEN"]),
            "cases_without_str": len(cases_without_str),
            "entities_tracked": len(risks),
            "avg_risk": round(avg, 3),
            "delta_transactions": len(recent_tx) - len(prev_tx),
            "delta_alerts": 0,
            "live_at": now.isoformat(),
        }


@router.get("/summary")
def summary(user: dict = Depends(require_user)):
    return _summary()


@router.get("/trends")
def trends(days: int = Query(30, ge=7, le=90), user: dict = Depends(require_user)):
    with session_scope() as s:
        s.expire_all()
        stmt = (
            select(
                func.date(TransactionModel.transaction_time).label("day"),
                func.count(TransactionModel.transaction_id).label("count"),
                func.sum(TransactionModel.amount).label("amount"),
            )
            .group_by(func.date(TransactionModel.transaction_time))
            .order_by(func.date(TransactionModel.transaction_time))
        )
        rows = s.execute(stmt).all()
        findings = s.scalars(select(DetectionFindingModel)).all()

        day_map = {str(r.day): {"count": r.count, "amount": float(r.amount or 0)} for r in rows}
        now = datetime.now(timezone.utc).date()
        labels, counts, amounts, alerts = [], [], [], []

        finding_days = Counter()
        for f in findings:
            if f.status == "REVIEW_REQUIRED":
                finding_days[str(now)] += 1

        for i in range(days - 1, -1, -1):
            d = str(now - timedelta(days=i))
            labels.append(d)
            counts.append(day_map.get(d, {}).get("count", 0))
            amounts.append(day_map.get(d, {}).get("amount", 0.0))
            alerts.append(finding_days.get(d, 0))

        return {"labels": labels, "counts": counts, "amounts": amounts, "alerts": alerts}


@router.get("/risk-distribution")
def risk_distribution(user: dict = Depends(require_user)):
    with session_scope() as s:
        s.expire_all()
        risks = _latest_risk_map(s)
        dist = Counter(r.classification for r in risks.values())
        return [
            {"name": k, "value": dist.get(k, 0)}
            for k in ("HIGH", "MEDIUM", "LOW", "MINIMAL")
        ]


@router.get("/top-entities")
def top_entities(limit: int = 10, user: dict = Depends(require_user)):
    with session_scope() as s:
        s.expire_all()
        risks = _latest_risk_map(s)
        companies = {c.company_id: c for c in s.scalars(select(CompanyModel)).all()}
        ranked = sorted(risks.values(), key=lambda r: float(r.score), reverse=True)[:limit]
        return [
            {
                "entity_id": r.entity_id,
                "name": companies.get(r.entity_id).company_name
                        if r.entity_id in companies else r.entity_id,
                "score": float(r.score),
                "classification": r.classification,
                "suspected": bool(
                    companies.get(r.entity_id).suspected_gambling_link
                ) if r.entity_id in companies else False,
            }
            for r in ranked
        ]


@router.get("/recent-alerts")
def recent_alerts(limit: int = 20, user: dict = Depends(require_user)):
    with session_scope() as s:
        s.expire_all()
        findings = [f for f in s.scalars(select(DetectionFindingModel)).all()
                    if f.status == "REVIEW_REQUIRED"]
        findings.sort(key=lambda f: f.id, reverse=True)
        return [
            {
                "id": f.id,
                "rule_id": f.rule_id,
                "transaction_id": f.transaction_id,
                "entity_id": f.entity_id,
                "evidence": f.evidence,
                "triage_status": getattr(f, "triage_status", "NEW"),
            }
            for f in findings[:limit]
        ]


@router.get("/flow-graph")
def flow_graph(user: dict = Depends(require_user)):
    with session_scope() as s:
        s.expire_all()
        txns = s.scalars(select(TransactionModel)).all()
        companies = {c.company_id: c for c in s.scalars(select(CompanyModel)).all()}
        risks = _latest_risk_map(s)

        nodes, edges = {}, defaultdict(lambda: {"amount": 0.0, "count": 0})

        def add_node(acc):
            if acc in nodes:
                return
            c = companies.get(acc)
            r = risks.get(acc)
            nodes[acc] = {
                "id": acc,
                "label": c.company_name if c else acc,
                "type": "company" if c else "account",
                "suspected": bool(c.suspected_gambling_link) if c else False,
                "risk": float(r.score) if r else 0.0,
            }

        for t in txns:
            add_node(t.source_account)
            add_node(t.destination_account)
            edges[(t.source_account, t.destination_account)]["amount"] += float(t.amount)
            edges[(t.source_account, t.destination_account)]["count"] += 1

        return {
            "nodes": list(nodes.values()),
            "edges": [{"source": s, "target": d, **v} for (s, d), v in edges.items()],
        }


@router.get("/insights")
def insights(user: dict = Depends(require_user)):
    with session_scope() as s:
        s.expire_all()
        findings = [f for f in s.scalars(select(DetectionFindingModel)).all()
                    if f.status == "REVIEW_REQUIRED"]
        risks = _latest_risk_map(s)
        out = []

        if findings:
            top = Counter(f.rule_id for f in findings).most_common(1)[0]
            out.append({
                "severity": "warning",
                "title": f"Top signal: {top[0]}",
                "detail": f"{top[1]} finding(s) attributed to this rule — highest frequency.",
            })

        high = [r for r in risks.values() if r.classification == "HIGH"]
        if high:
            out.append({
                "severity": "critical",
                "title": f"{len(high)} entities at HIGH risk",
                "detail": "Requires compliance officer review. Score reflects aggregated rule hits only.",
            })

        suspected = s.scalars(select(CompanyModel)
                              .where(CompanyModel.suspected_gambling_link == True)).all()
        if suspected:
            shared = [c for c in suspected if c.owner_id]
            if shared:
                out.append({
                    "severity": "info",
                    "title": f"{len(shared)} suspected entit(y/ies) share ownership",
                    "detail": "Shared owner link may explain cross-entity fund flows.",
                })

        # control-effectiveness / report themes
        untriaged = [f for f in findings if f.status == "REVIEW_REQUIRED" and getattr(f, "triage_status", "NEW") == "NEW"]
        if untriaged:
            out.append({
                "severity": "warning",
                "title": f"{len(untriaged)} alert(s) untriaged",
                "detail": "Detection without timely triage is a control gap (missed/delayed STR risk). Review and record action.",
            })
        if any(f.rule_id in ("AML-001", "AML-005") for f in findings):
            out.append({
                "severity": "critical",
                "title": "Pass-through / gambling-exposure pattern present",
                "detail": "Rapid inflow-to-outflow or suspected gambling counterparty. Indicators require EDD and officer determination; not proof of guilt.",
            })
        if any(f.rule_id == "AML-006" for f in findings):
            out.append({
                "severity": "info",
                "title": "Documentation gaps detected",
                "detail": "Missing reference/purpose weakens CDD and defensible reporting decisions.",
            })

        if not out:
            out.append({"severity": "info", "title": "No active indicators",
                        "detail": "All findings resolved or below threshold."})

        return out


from fastapi.responses import Response
import csv, io

@router.get("/entity/{entity_id}/export.csv")
def export_entity_csv(entity_id: str, user: dict = Depends(require_user)):
    with session_scope() as s:
        txns = [t for t in s.scalars(select(TransactionModel)).all()
                if entity_id in (t.source_account, t.destination_account)]
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["transaction_id", "from", "to", "amount", "currency", "time", "purpose"])
        for t in txns:
            w.writerow([t.transaction_id, t.source_account, t.destination_account,
                        float(t.amount), t.currency, t.transaction_time.isoformat(), t.transaction_purpose or ""])
        return Response(buf.getvalue(), media_type="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{entity_id}-transactions.csv"'})

@router.get("/entity/{entity_id}")
def entity_detail(entity_id: str, user: dict = Depends(require_user)):
    with session_scope() as s:
        s.expire_all()
        c = s.get(CompanyModel, entity_id)
        risks = [r for r in s.scalars(select(RiskAssessmentModel)).all()
                 if r.entity_id == entity_id]
        risks.sort(key=lambda r: r.id)
        latest = risks[-1] if risks else None
        findings = [f for f in s.scalars(select(DetectionFindingModel)).all()
                    if f.entity_id == entity_id or f.transaction_id == entity_id]
        txns = [t for t in s.scalars(select(TransactionModel)).all()
                if entity_id in (t.source_account, t.destination_account)]
        case = next((k for k in s.scalars(select(InvestigationCaseModel)).all() if k.entity_id == entity_id), None)

        return {
            "entity_id": entity_id,
            "case_id": case.case_id if case else None,
            "company": {
                "company_name": c.company_name, "business_type": c.business_type,
                "registration_number": c.registration_number,
                "suspected_gambling_link": c.suspected_gambling_link,
                "owner_id": c.owner_id, "merchant_id": c.merchant_id,
            } if c else None,
            "risk": {
                "score": float(latest.score), "classification": latest.classification,
                "explanation": latest.explanation,
            } if latest else None,
            "findings": [
                {"id": f.id, "rule_id": f.rule_id, "status": f.status, "evidence": f.evidence,
                 "triage_status": getattr(f, "triage_status", "NEW")}
                for f in findings
            ],
            "transaction_count": len(txns),
            "transaction_total": float(sum(float(t.amount) for t in txns)),
            "recent_transactions": [
                {"id": t.transaction_id, "amount": float(t.amount),
                 "from": t.source_account, "to": t.destination_account,
                 "time": t.transaction_time.isoformat()}
                for t in sorted(txns, key=lambda x: x.transaction_time, reverse=True)[:10]
            ],
        }


@router.get("/mule-map")
def mule_map(user: dict = Depends(require_user), limit: int = 30):
    from aml_engine.analysis.mule_analysis import compute_mule_indicators
    from aml_engine.entities.transaction import Transaction
    with session_scope() as s:
        rows = s.scalars(select(TransactionModel)).all()
        txns = [Transaction(
            transaction_id=r.transaction_id, source_account=r.source_account,
            destination_account=r.destination_account, amount=r.amount,
            currency=r.currency, transaction_time=r.transaction_time,
            payment_channel=r.payment_channel,
            transaction_reference=r.transaction_reference,
            merchant_id=r.merchant_id, transaction_purpose=r.transaction_purpose,
        ) for r in rows]
    return compute_mule_indicators(txns)[:limit]


@router.get("/structuring-timeline")
def structuring_timeline(user: dict = Depends(require_user)):
    from aml_engine.analysis.structuring_analysis import detect_structuring
    from aml_engine.entities.transaction import Transaction
    with session_scope() as s:
        rows = s.scalars(select(TransactionModel)).all()
        txns = [Transaction(
            transaction_id=r.transaction_id, source_account=r.source_account,
            destination_account=r.destination_account, amount=r.amount,
            currency=r.currency, transaction_time=r.transaction_time,
            payment_channel=r.payment_channel,
            transaction_reference=r.transaction_reference,
            merchant_id=r.merchant_id, transaction_purpose=r.transaction_purpose,
        ) for r in rows]
    out = detect_structuring(txns)
    # make datetimes JSON-safe
    for e in out:
        e["window_start"] = e["window_start"].isoformat()
        e["window_end"] = e["window_end"].isoformat()
    return out


@router.get("/str-funnel")
def str_funnel(user: dict = Depends(require_user)):
    from aml_engine.str_tracking.tracker import STRTracker
    with session_scope() as s:
        return STRTracker(s).funnel()


@router.get("/edd-summary")
def edd_summary(user: dict = Depends(require_user)):
    from collections import Counter
    from aml_engine.database.models_advanced import EDDActionModel
    with session_scope() as s:
        rows = s.scalars(select(EDDActionModel)).all()
        return {
            "total": len(rows),
            "by_status": dict(Counter(r.status for r in rows)),
            "by_action": dict(Counter(r.action for r in rows)),
        }


@router.get("/stream")
async def stream(_user: dict = Depends(require_user)):
    async def gen():
        yield f"event: init\ndata: {json.dumps(_summary())}\n\n"
        seen = 0
        try:
            with session_scope() as s:
                seen = max((f.id for f in s.scalars(select(DetectionFindingModel)).all()),
                          default=0)
        except Exception:
            pass

        while True:
            await asyncio.sleep(3)
            try:
                def _fetch():
                    with session_scope() as s:
                        s.expire_all()
                        return [f for f in s.scalars(select(DetectionFindingModel)).all()
                                if f.id > seen], _summary()

                new_findings, snap = await asyncio.to_thread(_fetch)
                for f in new_findings:
                    seen = max(seen, f.id)
                    if f.status == "REVIEW_REQUIRED":
                        payload = {
                            "id": f.id, "rule_id": f.rule_id,
                            "transaction_id": f.transaction_id,
                            "entity_id": f.entity_id, "evidence": f.evidence,
                        }
                        yield f"event: finding\ndata: {json.dumps(payload)}\n\n"
                yield f"event: tick\ndata: {json.dumps(snap)}\n\n"
            except Exception as e:
                yield f"event: error\ndata: {json.dumps({'error': str(e)})}\n\n"
    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache",
                                      "X-Accel-Buffering": "no"})
