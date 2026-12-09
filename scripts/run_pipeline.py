from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

from aml_engine.core.config import get_config
from aml_engine.database.connection import session_scope
from aml_engine.database.init import init_db
from aml_engine.database.models import (
    AuditLogModel,
    CompanyModel,
    DetectionFindingModel,
    InvestigationCaseModel,
    RiskAssessmentModel,
    TransactionModel,
)
from aml_engine.analysis.mule_analysis import compute_mule_indicators
from aml_engine.analysis.structuring_analysis import detect_structuring
from aml_engine.analysis.layering_analysis import detect_layering_chains
from aml_engine.risk.combination import detect_combinations
from aml_engine.entities.transaction import Transaction as Txn

RULES = ["AML-001", "AML-002", "AML-003", "AML-004", "AML-005", "AML-006"]


def _evaluate(txn: TransactionModel, companies: dict[str, CompanyModel], recent_counts: dict[str, int]) -> list[dict]:
    findings = []
    dest = companies.get(txn.destination_account)
    src = companies.get(txn.source_account)

    # AML-001: destination suspected gambling
    if dest and dest.suspected_gambling_link:
        findings.append(("AML-001", "REVIEW_REQUIRED", {"destination": dest.company_id, "reason": "suspected gambling link"}))
    else:
        findings.append(("AML-001", "NO_FINDING", {"destination": txn.destination_account}))

    # AML-002: purpose vs declared business mismatch
    purpose = (txn.transaction_purpose or "").lower().strip()
    biz = ((dest.business_type if dest else "") or "").lower()
    mismatch = bool(purpose and biz and (
        (purpose in ("invoice", "top up") and biz in ("groceries", "supermarket"))
        or (purpose == "groceries" and biz in ("gaming",))
        or (purpose == "invoice" and biz in ("gaming",))  # gambling operator invoiced as generic
    ))
    findings.append(("AML-002", "REVIEW_REQUIRED" if mismatch else "NO_FINDING",
                     {"declared_business": biz or None, "payment_purpose": purpose or None}))

    # AML-003: shared ownership with suspected entity
    shared = False
    owner = (dest.owner_id if dest else None) or (src.owner_id if src else None)
    if owner:
        for c in companies.values():
            if c.owner_id == owner and c.suspected_gambling_link and c.company_id != (dest.company_id if dest else ""):
                shared = True
                break
    findings.append(("AML-003", "REVIEW_REQUIRED" if shared else "NO_FINDING", {"owner_id": owner, "shared_with_suspected": shared}))

    # AML-004: inconsistent purpose for source role
    inconsistent = bool(src and src.suspected_gambling_link and purpose in ("groceries", "salary"))
    findings.append(("AML-004", "REVIEW_REQUIRED" if inconsistent else "NO_FINDING", {"purpose": purpose, "source_suspected": bool(src and src.suspected_gambling_link)}))

    # AML-005: velocity (destination receive count in window)
    key = txn.destination_account
    recent_counts[key] += 1
    velocity = recent_counts[key] >= 10 or float(txn.amount) >= 5000
    findings.append(("AML-005", "REVIEW_REQUIRED" if recent_counts[key] >= 10 else "NO_FINDING",
                     {"destination_account": key, "recent_count": recent_counts[key], "amount": float(txn.amount)}))

    # AML-006: missing docs
    missing = [f for f in ("transaction_reference", "transaction_purpose") if not getattr(txn, f)]
    findings.append(("AML-006", "REVIEW_REQUIRED" if missing else "NO_FINDING", {"missing_fields": missing}))

    return [{"rule_id": r, "status": st, "evidence": ev} for r, st, ev in findings]


WEIGHTS = {
    "AML-001": 0.30, "AML-002": 0.20, "AML-003": 0.15,
    "AML-004": 0.10, "AML-005": 0.15, "AML-006": 0.10,
    "AML-007": 0.20, "AML-008": 0.15, "AML-009": 0.15, "AML-010": 0.20, "AML-011": 0.10,
}
THRESHOLDS = {"low": 0.30, "medium": 0.55, "high": 0.75}


def _classify(score: float) -> str:
    if score >= THRESHOLDS["high"]:
        return "HIGH"
    if score >= THRESHOLDS["medium"]:
        return "MEDIUM"
    if score >= THRESHOLDS["low"]:
        return "LOW"
    return "MINIMAL"


def main(seed_if_empty: bool = True) -> None:
    init_db()
    cfg = get_config()
    out_dir = Path(cfg.reporting.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    with session_scope() as s:
        companies = {c.company_id: c for c in s.scalars(select_companies()).all()}  # type: ignore
        txns = s.scalars(select_txns()).all()  # type: ignore
        if not txns and seed_if_empty:
            from scripts.seed import main as seed_main
            seed_main()
            companies = {c.company_id: c for c in s.scalars(select_companies()).all()}
            txns = s.scalars(select_txns()).all()

        # clear derived tables
        s.query(DetectionFindingModel).delete()
        s.query(RiskAssessmentModel).delete()
        s.query(InvestigationCaseModel).delete()
        s.query(AuditLogModel).delete()

        recent_counts: dict[str, int] = defaultdict(int)
        entity_hits: dict[str, list[dict]] = defaultdict(list)

        # precompute advanced indicators
        tx_objs = [Txn(
            transaction_id=t.transaction_id, source_account=t.source_account, destination_account=t.destination_account,
            amount=t.amount, currency=t.currency, transaction_time=t.transaction_time, payment_channel=t.payment_channel,
            transaction_reference=t.transaction_reference, merchant_id=t.merchant_id, transaction_purpose=t.transaction_purpose,
        ) for t in txns]
        mule_inds = {m["account_id"]: m for m in compute_mule_indicators(tx_objs)}
        struct_hits = detect_structuring(tx_objs)
        struct_by_acct = defaultdict(list)
        for h in struct_hits:
            struct_by_acct[h["account_id"]].append(h)
        layer_chains = detect_layering_chains(tx_objs)

        for txn in txns:
            results = _evaluate(txn, companies, recent_counts)
            # AML-007 mule
            for acct in (txn.source_account, txn.destination_account):
                ind = mule_inds.get(acct)
                if ind and ind["mule_score"] >= 0.6:
                    results.append({"rule_id":"AML-007","status":"REVIEW_REQUIRED","evidence":ind})
                    break
            else:
                results.append({"rule_id":"AML-007","status":"NO_FINDING","evidence":{}})
            # AML-008 structuring
            sh = struct_by_acct.get(txn.source_account, [])
            if sh:
                ev = {k:(v.isoformat() if hasattr(v,'isoformat') else v) for k,v in sh[0].items()}
                results.append({"rule_id":"AML-008","status":"REVIEW_REQUIRED","evidence":ev})
            else:
                results.append({"rule_id":"AML-008","status":"NO_FINDING","evidence":{}})
            # AML-009 shell disguise (simple heuristic)
            dest = companies.get(txn.destination_account)
            mismatch = False
            if dest:
                purpose = (txn.transaction_purpose or "").lower().strip()
                biz = (dest.business_type or "").lower()
                mismatch = bool(purpose and biz and purpose in ("invoice","top up") and biz in ("groceries","gaming"))
            no_registry = bool(txn.merchant_id and txn.merchant_id not in {c.merchant_id for c in companies.values() if c.merchant_id})
            shell_hits = sum([mismatch, no_registry, txn.destination_account in {"C-GAMB-001"} and bool(struct_by_acct.get(txn.source_account))])
            results.append({"rule_id":"AML-009","status":"REVIEW_REQUIRED" if shell_hits>=2 else "NO_FINDING","evidence":{"mismatch":mismatch,"not_in_merchant_registry":no_registry,"hit_count":shell_hits}})
            # AML-010 layering
            involved = [c for c in layer_chains if txn.source_account in c["path"] or txn.destination_account in c["path"]]
            if involved:
                c0 = involved[0]
                results.append({"rule_id":"AML-010","status":"REVIEW_REQUIRED","evidence":{"path":c0["path"],"amount":c0["amount"],"duration_hours":c0["duration_hours"],"hops":c0["hops"]}})
            else:
                results.append({"rule_id":"AML-010","status":"NO_FINDING","evidence":{}})
            # AML-011 intermediary
            is_inter = any(txn.source_account.startswith(p) for p in ("PAY-","PSP-","AGG-"))
            if is_inter:
                vague = not txn.transaction_reference or len(txn.transaction_reference) < 6
                round_settlement = float(txn.amount) % 1000 == 0
                results.append({"rule_id":"AML-011","status":"REVIEW_REQUIRED" if (vague or round_settlement) else "NO_FINDING","evidence":{"intermediary":txn.source_account,"round_settlement":round_settlement,"reference":txn.transaction_reference}})
            else:
                results.append({"rule_id":"AML-011","status":"NO_FINDING","evidence":{}})

            for r in results:
                finding = DetectionFindingModel(
                    rule_id=r["rule_id"],
                    transaction_id=txn.transaction_id,
                    entity_id=txn.destination_account if txn.destination_account in companies else txn.source_account,
                    status=r["status"],
                    evidence=r["evidence"],
                )
                s.add(finding)
                if r["status"] == "REVIEW_REQUIRED":
                    ent = txn.destination_account if txn.destination_account in companies else txn.source_account
                    entity_hits[ent].append(r)

        # Risk scoring per entity
        case_id = None
        for entity_id, hits in entity_hits.items():
            distinct = {}
            for h in hits:
                distinct.setdefault(h["rule_id"], h)
            base = min(1.0, sum(WEIGHTS.get(r, 0.0) for r in distinct))
            combos = detect_combinations(set(distinct.keys()))
            bonus = sum(c["bonus"] for c in combos)
            score = min(1.0, base + bonus)
            classification = _classify(score)
            explanation = {
                "rule_hits": [{"rule_id": r, "weight": WEIGHTS.get(r, 0.0), "evidence": distinct[r]["evidence"]} for r in distinct],
                "combinations": combos,
                "summary": f"Score {score:.2f} from {len(hits)} finding(s) ({len(combos)} combination(s)).",
                "disclaimer": "Review priority only; not a legal determination.",
            }
            s.add(RiskAssessmentModel(entity_id=entity_id, score=score, classification=classification, explanation=explanation))

            if classification in ("HIGH", "MEDIUM"):
                case_id = f"CASE-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{entity_id[-6:]}"
                exists = s.get(InvestigationCaseModel, case_id)
                if not exists:
                    s.add(InvestigationCaseModel(case_id=case_id, entity_id=entity_id, status="OPEN", notes="Auto-created by pipeline."))
                    s.add(AuditLogModel(case_id=case_id, action="CASE_CREATED", actor="pipeline", detail={"entity_id": entity_id, "classification": classification}))

                rule_ids = sorted(distinct.keys())
                typology = "illegal_online_gambling_front / mule_pass_through" if "AML-001" in distinct or "AML-005" in distinct else "suspicious_fund_flow"
                control_gaps = []
                if "AML-001" in distinct: control_gaps.append("Counterparty exposure to suspected gambling entity was observable but requires timely escalation.")
                if "AML-002" in distinct or "AML-004" in distinct: control_gaps.append("Declared business/purpose did not match observed transaction behavior (possible front/disguise).")
                if "AML-003" in distinct: control_gaps.append("Shared ownership linkage indicates fragmented entity view risk across accounts.")
                if "AML-005" in distinct: control_gaps.append("Rapid pass-through/velocity suggests monitoring acted late relative to fund movement.")
                if "AML-006" in distinct: control_gaps.append("Documentation gaps limit confident CDD/EDD and reporting decisions.")
                report = {
                    "case_id": case_id,
                    "entity_id": entity_id,
                    "classification": classification,
                    "score": score,
                    "generated_at": datetime.now(timezone.utc).isoformat(),
                    "suspected_typology": typology,
                    "rule_ids": rule_ids,
                    "explanation": explanation,
                    "why_bank_controls_missed_or_flagged": control_gaps or ["Controls flagged the pattern; human review required."],
                    "cdd_gaps": ["Source of funds / beneficial ownership not fully evidenced in transaction record."] if "AML-006" in distinct else [],
                    "actions_taken": [],
                    "reporting_timeline": {"detected_at": datetime.now(timezone.utc).isoformat(), "triaged_at": None, "str_drafted_at": datetime.now(timezone.utc).isoformat(), "str_filed_at": None},
                    "officer_determination": None,
                    "officer_rationale": None,
                    "disclaimer": "This draft is for compliance review only. It is not a legal determination of guilt or wrongdoing.",
                }
                (out_dir / f"{case_id}.json").write_text(json.dumps(report, indent=2))

        # best-effort HIGH webhook
        try:
            from aml_engine.notifications.webhook import notify_high
            for entity_id, hits in entity_hits.items():
                distinct = {h["rule_id"] for h in hits}
                score = min(1.0, sum(WEIGHTS.get(r, 0.0) for r in distinct))
                if _classify(score) == "HIGH":
                    notify_high(entity_id, score, sorted(distinct))
        except Exception:
            pass

        print(f"Pipeline complete. Entities scored: {len(entity_hits)}. Report dir: {out_dir}")


def select_companies():
    from sqlalchemy import select
    return select(CompanyModel)


def select_txns():
    from sqlalchemy import select
    return select(TransactionModel).order_by(TransactionModel.transaction_time)


if __name__ == "__main__":
    main()
