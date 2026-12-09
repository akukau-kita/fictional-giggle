def test_four_eyes_required(tmp_path, monkeypatch):
    db = tmp_path / "edd.db"
    monkeypatch.setenv("AML_DATABASE_URL", f"sqlite:///{db}")
    from aml_engine.core.config import get_config
    from aml_engine.database.connection import reset_engine, session_scope
    get_config.cache_clear(); reset_engine()
    from aml_engine.database.init import init_db
    init_db()

    from aml_engine.edd.workflow import EDDWorkflow
    with session_scope() as s:
        wf = EDDWorkflow(s)
        r = wf.request("ACC-1", "BLOCK", "test", "officer1")
        s.flush()
        import pytest
        with pytest.raises(ValueError, match="four-eyes"):
            wf.approve(r["id"], "officer1")  # same user
        ok = wf.approve(r["id"], "officer2")
        assert ok["status"] == "APPROVED"
        s.flush()
        ex = wf.execute(r["id"], "officer2")
        assert ex["status"] == "EXECUTED"
