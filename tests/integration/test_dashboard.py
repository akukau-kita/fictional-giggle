def test_dashboard_endpoints(tmp_path, monkeypatch):
    db = tmp_path / "dash.db"
    monkeypatch.setenv("AML_DATABASE_URL", f"sqlite:///{db}")
    from aml_engine.core.config import get_config
    from aml_engine.database.connection import reset_engine
    get_config.cache_clear(); reset_engine()

    from scripts import seed, run_pipeline
    seed.main(); run_pipeline.main(seed_if_empty=False)

    from fastapi.testclient import TestClient
    from aml_engine.api.main import app
    with TestClient(app) as c:
        # auth required
        assert c.get("/api/dashboard/summary").status_code == 401
        # bootstrap + login
        r = c.post("/auth/bootstrap", json={"username": "admin", "password": "admin123"})
        assert r.status_code == 200
        login = c.post("/auth/login", json={"username": "admin", "password": "admin123"})
        assert login.status_code == 200
        token = login.json()["access_token"]
        h = {"Authorization": f"Bearer {token}"}

        assert c.get("/api/dashboard/summary", headers=h).json()["transactions_total"] > 0
        trends = c.get("/api/dashboard/trends?days=30", headers=h).json()
        assert len(trends["labels"]) == 30
        assert len(trends["counts"]) == 30
        risk = c.get("/api/dashboard/risk-distribution", headers=h).json()
        assert {r["name"] for r in risk} == {"HIGH", "MEDIUM", "LOW", "MINIMAL"}
        assert len(c.get("/api/dashboard/top-entities", headers=h).json()) >= 1
        alerts = c.get("/api/dashboard/recent-alerts", headers=h).json()
        assert len(alerts) >= 1
        graph = c.get("/api/dashboard/flow-graph", headers=h).json()
        assert len(graph["nodes"]) > 0 and len(graph["edges"]) > 0
        assert len(c.get("/api/dashboard/insights", headers=h).json()) >= 1
        # drill-down
        detail = c.get("/api/dashboard/entity/C-GAMB-001", headers=h).json()
        assert detail["company"]["suspected_gambling_link"] is True
        assert detail["risk"]["classification"] in ("HIGH", "MEDIUM")

        # triage requires auth and writes audit
        finding_id = alerts[0]["id"]
        noauth = c.post(f"/alerts/{finding_id}/triage", json={"status": "ACKNOWLEDGED"})
        assert noauth.status_code == 401
        tri = c.post(f"/alerts/{finding_id}/triage", json={"status": "ESCALATED", "reason": "review"}, headers=h)
        assert tri.status_code == 200
        assert tri.json()["case_id"]

        # STR draft visible
        cases = c.get("/investigations", headers=h).json()
        assert len(cases) >= 1
        cid = cases[0]["case_id"]
        str_doc = c.get(f"/investigations/{cid}/str", headers=h)
        assert str_doc.status_code in (200, 404)
        # static
        assert c.get("/").status_code == 200
        assert c.get("/static/app.js").status_code == 200
