"""Tests for SightLine enhancements: synthetic dashcam demo, safety score, CSV export, and session deletion."""
from fastapi.testclient import TestClient
from app.main import app
from app.services.analysis import runner


def test_synthetic_demo_pipeline_and_exports():
    with TestClient(app) as c:
        demos = c.get("/api/analysis/demos")
        assert demos.status_code == 200
        assert any(d["id"] == "highway_cut_in" for d in demos.json())

        started = c.post("/api/analysis/demo", json={"scenario": "highway_cut_in"})
        assert started.status_code == 200
        runner._thread.join(timeout=30)

        st = runner.state()
        assert st["status"] == "ended", st["error"]
        assert st["filename"] == "demo:highway_cut_in"
        sm = st["summary"]
        assert 0.0 <= sm["safety_score"] <= 100.0
        assert sm["frames_analyzed"] >= 40
        assert sm["unique_objects"] >= 1

        sid = st["session_id"]
        assert sid is not None

        # Verify CSV telemetry stream
        csv_res = c.get(f"/api/sessions/{sid}/export.csv")
        assert csv_res.status_code == 200
        assert "risk_score" in csv_res.text
        assert "car" in csv_res.text

        # Delete finished session cleanly
        del_res = c.delete(f"/api/sessions/{sid}")
        assert del_res.status_code == 200
        assert del_res.json()["deleted"] is True
        assert all(s["id"] != sid for s in c.get("/api/sessions").json())
        assert c.delete(f"/api/sessions/{sid}").status_code == 404
