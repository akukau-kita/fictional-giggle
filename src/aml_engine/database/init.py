from sqlalchemy import inspect, text

from aml_engine.database.connection import get_engine
from aml_engine.database.models import Base
from aml_engine.security import models as _security_models  # noqa: F401 ensure table registration
from aml_engine.database import models_advanced as _advanced_models  # noqa: F401



def _ensure_sqlite_columns(engine) -> None:
    """Lightweight forward-compat for dev SQLite DBs (no Alembic required)."""
    if engine.dialect.name != "sqlite":
        return
    insp = inspect(engine)
    if "detection_findings" not in insp.get_table_names():
        return
    cols = {c["name"] for c in insp.get_columns("detection_findings")}
    stmts = []
    if "triage_status" not in cols:
        stmts.append("ALTER TABLE detection_findings ADD COLUMN triage_status VARCHAR(32) DEFAULT 'NEW'")
    if "triage_by" not in cols:
        stmts.append("ALTER TABLE detection_findings ADD COLUMN triage_by VARCHAR(128)")
    if "triage_at" not in cols:
        stmts.append("ALTER TABLE detection_findings ADD COLUMN triage_at DATETIME")
    if "triage_reason" not in cols:
        stmts.append("ALTER TABLE detection_findings ADD COLUMN triage_reason TEXT")
    if not stmts:
        return
    with engine.begin() as conn:
        for stmt in stmts:
            conn.execute(text(stmt))


def init_db() -> None:
    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    _ensure_sqlite_columns(engine)
