from pathlib import Path
from streamlit.testing.v1 import AppTest

def test_dashboard_flow(tmp_path,monkeypatch):
    monkeypatch.setenv("DATABASE_URL",f"sqlite:///{tmp_path/'ui.db'}")
    monkeypatch.setenv("MONGODB_URI","")
    monkeypatch.setenv("LLM_MODE","offline")
    app=AppTest.from_file(Path(__file__).resolve().parents[1] / "app.py",default_timeout=30).run()
    assert not app.exception
    assert app.title[0].value=="Call simulator"
    app.button[0].click().run()
    assert not app.exception
    assert any("Confirmed" in s.value for s in app.success)
    for view in ["Technician schedule","Human review","Audit records","Test lab"]:
        app.radio[0].set_value(view).run()
        assert not app.exception
        assert app.title[0].value==view
    app.button[0].click().run()
    assert not app.exception
    assert any("8/8 assignment scenarios passed" in s.value for s in app.success)
