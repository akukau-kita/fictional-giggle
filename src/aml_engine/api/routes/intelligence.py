from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select

from aml_engine.database.connection import session_scope
from aml_engine.database.models_advanced import IntelligenceEntryModel
from aml_engine.intelligence.feeds import ingest_industry_list, ingest_regulator_bulletin
from aml_engine.security.auth import require_user

router = APIRouter(prefix="/api/intelligence", tags=["intelligence"])


class EntryIn(BaseModel):
    entity_id: str
    category: str = "INDUSTRY"
    title: str
    detail: str = ""
    severity: str = "MEDIUM"
    external_ref: str | None = None


@router.post("/regulator")
def regulator(body: list[EntryIn], user: dict = Depends(require_user)):
    return ingest_regulator_bulletin([b.model_dump() for b in body])


@router.post("/industry")
def industry(body: list[EntryIn], user: dict = Depends(require_user)):
    return ingest_industry_list([b.model_dump() for b in body])


@router.get("/{entity_id}")
def for_entity(entity_id: str, user: dict = Depends(require_user)):
    with session_scope() as s:
        rows = list(s.scalars(select(IntelligenceEntryModel)
                              .where(IntelligenceEntryModel.entity_id == entity_id)))
        return [{"source": r.source, "category": r.category, "title": r.title,
                 "severity": r.severity, "received_at": r.received_at.isoformat() if r.received_at else None}
                for r in rows]
