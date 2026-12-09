def test_str_lifecycle(tmp_path, monkeypatch):
    db = tmp_path / "str.db"
    monkeypatch.setenv("AML_DATABASE_URL", f"sqlite:///{db}")
    from aml_engine.core.config import get_config
    from aml_engine.database.connection import reset_engine, session_scope
    get_config.cache_clear(); reset_engine()
    from aml_engine.database.init import init_db
    init_db()

    from aml_engine.str_tracking.tracker import STRTracker
    with session_scope() as s:
        t = STRTracker(s)
        d = t.draft("CASE-1", "officer", "narrative")
        s.flush()
        t.submit(d["id"], "BNM-REF-001", "officer")
        s.flush()
        t.acknowledge(d["id"], "officer")
        s.flush()
        t.record_outcome(d["id"], "UNDER_INVESTIGATION", "forwarded to AG", "admin")
        s.flush()
        funnel = t.funnel()
        assert funnel["total"] == 1
        assert funnel["by_status"].get("UNDER_INVESTIGATION") == 1
