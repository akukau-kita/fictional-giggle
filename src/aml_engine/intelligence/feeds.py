"""External intelligence ingestion: regulator alerts, adverse media, industry lists."""
from __future__ import annotations

from aml_engine.database.connection import session_scope
from aml_engine.database.models import AuditLogModel, CompanyModel
from aml_engine.database.models_advanced import IntelligenceEntryModel


class IntelligenceFeed:
    def __init__(self, source: str):
        self.source = source

    def ingest(self, entries: list[dict]) -> dict:
        """entries: [{entity_id, category, title, detail, severity, external_ref}]"""
        added = 0
        matched_entities = set()
        with session_scope() as s:
            for e in entries:
                row = IntelligenceEntryModel(
                    entity_id=e["entity_id"], source=self.source,
                    category=e.get("category", "INDUSTRY"),
                    title=e["title"], detail=e.get("detail", ""),
                    severity=e.get("severity", "MEDIUM"),
                    external_ref=e.get("external_ref"),
                )
                s.add(row)
                added += 1
                company = s.get(CompanyModel, e["entity_id"])
                if company:
                    matched_entities.add(e["entity_id"])
                    if self.source == "REGULATOR" and e.get("category") in ("ADVERSE_MEDIA", "REGULATOR"):
                        company.risk_status = "UNDER_REVIEW"
                s.add(AuditLogModel(actor="system", action="INTEL_INGESTED",
                                    case_id=None, detail={"entity_id": e["entity_id"], "source": self.source, "title": e["title"][:80]}))
        return {"added": added, "matched_entities": sorted(matched_entities)}


def ingest_regulator_bulletin(entries):
    return IntelligenceFeed("REGULATOR").ingest(entries)


def ingest_industry_list(entries):
    return IntelligenceFeed("INDUSTRY").ingest(entries)
