from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import ORJSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from aml_engine.core.logging import configure_logging
from aml_engine.observability.metrics import MetricsMiddleware, metrics_endpoint
from aml_engine.database.init import init_db
from aml_engine.api.routes import (
    health, transactions, alerts, investigations, auth, evidence, jobs, dashboard,
    scans, edd, str_tracking, intelligence,
)

configure_logging()
app = FastAPI(title="AML Transaction Intelligence", version="0.3.0",
              default_response_class=ORJSONResponse)
app.add_middleware(MetricsMiddleware)

@app.on_event("startup")
def _startup():
    init_db()

app.add_route("/metrics", metrics_endpoint)
for r in (health, auth, transactions, alerts, investigations, evidence, jobs,
          dashboard, scans, edd, str_tracking, intelligence):
    app.include_router(r.router)

STATIC = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")

@app.get("/", include_in_schema=False)
def index():
    return FileResponse(STATIC / "index.html")
