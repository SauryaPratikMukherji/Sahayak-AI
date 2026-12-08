"""Comprehensive pytest suite for SAHAYAK AI FastAPI backend.

Run manually from `backend/`:
    pytest -v
"""

import io
from pathlib import Path
import sys

import fitz
from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.api import routes  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.db.database import IncidentRepository  # noqa: E402
from app.main import app  # noqa: E402


def _make_client(tmp_path: Path, monkeypatch=None) -> TestClient:
    # Ensure tests stay isolated from live external APIs even when .env has credentials
    for key in ("GEMINI_API_KEY", "SUPABASE_URL", "SUPABASE_SERVICE_KEY", "OPENWEATHER_API_KEY", "GOOGLE_MAPS_API_KEY", "NEWS_API_KEY"):
        if monkeypatch is not None:
            monkeypatch.setenv(key, "")
    get_settings.cache_clear()
    repo = IncidentRepository(db_path=str(tmp_path / "test_sahayak.db"))
    app.dependency_overrides[routes.get_repo] = lambda: repo
    return TestClient(app)


def _sample_pdf_bytes(text: str) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((40, 60), text, fontsize=11)
    raw = doc.tobytes()
    doc.close()
    return raw


def test_health_and_security_headers(tmp_path: Path, monkeypatch):
    client = _make_client(tmp_path, monkeypatch)
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    assert resp.headers.get("X-Content-Type-Options") == "nosniff"
    assert resp.headers.get("X-Frame-Options") == "DENY"


def test_dashboard_stats_and_seeded_demo_incidents(tmp_path: Path, monkeypatch):
    client = _make_client(tmp_path, monkeypatch)
    resp = client.get("/api/dashboard/stats")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_incidents"] >= 4
    assert data["simulated_incidents"] >= 4
    assert "critical" in data["priority_distribution"]


def test_multimodal_analyze_bengali_and_pdf_missing_info(tmp_path: Path, monkeypatch):
    client = _make_client(tmp_path, monkeypatch)
    pdf_bytes = _sample_pdf_bytes("Patient Diagnosis: Bronchial Asthma. Allergy: Penicillin.")
    resp = client.post(
        "/api/incidents/analyze",
        data={
            "text": "দয়া করে সাহায্য করুন! বাবার শ্বাসকষ্ট হচ্ছে আর রাস্তায় জল জমেছে।",
            "language": "bn",
        },
        files=[("documents", ("medical_record.pdf", io.BytesIO(pdf_bytes), "application/pdf"))],
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["priority"] == "critical"
    assert body["requires_human_approval"] is True
    # Location was omitted -> must NOT be fabricated; must appear in missing_information
    assert body["location"]["address"] is None
    assert any("location" in item.lower() for item in body["missing_information"])
    assert body["language_response"]["detected_language"] == "bn"
    assert len(body["recommended_actions"]) >= 2


def test_upload_validation_rejects_disallowed_extension(tmp_path: Path, monkeypatch):
    client = _make_client(tmp_path, monkeypatch)
    resp = client.post(
        "/api/incidents/analyze",
        data={"text": "test upload"},
        files=[("documents", ("malware.exe", io.BytesIO(b"MZ1234"), "application/octet-stream"))],
    )
    assert resp.status_code == 400
    assert "Unsupported file extension" in resp.json()["detail"]


def test_action_approval_gate_and_pdf_export(tmp_path: Path, monkeypatch):
    client = _make_client(tmp_path, monkeypatch)
    create_resp = client.post(
        "/api/incidents",
        json={
            "description": "Severe breathing difficulty at College Street, Kolkata amid flooding.",
            "language": "en",
        },
    )
    assert create_resp.status_code == 201
    inc = create_resp.json()
    action_id = inc["recommended_actions"][0]["id"]

    # Executing BEFORE approval must fail
    premature_exec = client.post(f"/api/actions/{action_id}/execute", json={})
    assert premature_exec.status_code == 400

    # Review -> Approve -> Execute
    assert client.post(f"/api/actions/{action_id}/review", json={}).status_code == 200
    assert client.post(f"/api/actions/{action_id}/approve", json={}).status_code == 200
    exec_resp = client.post(f"/api/actions/{action_id}/execute", json={})
    assert exec_resp.status_code == 200
    assert exec_resp.json()["approval_status"] == "COMPLETED"

    # Real PDF export
    pdf_resp = client.get(f"/api/incidents/{inc['incident_id']}/report.pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content[:4] == b"%PDF"


def test_clarification_update_resolves_location(tmp_path: Path, monkeypatch):
    client = _make_client(tmp_path, monkeypatch)
    resp = client.post(
        "/api/incidents",
        json={"description": "Someone fainted and is having breathing difficulty.", "language": "en"},
    )
    inc_id = resp.json()["incident_id"]
    upd = client.post(
        f"/api/incidents/{inc_id}/update",
        json={
            "clarifications": {"location": "College Street Crossing, Kolkata"},
            "location": {"address": "College Street Crossing, Kolkata", "city": "Kolkata", "latitude": 22.5745, "longitude": 88.3627},
            "reanalyze": True,
        },
    )
    assert upd.status_code == 200
    assert upd.json()["location"]["address"] == "College Street Crossing, Kolkata"


def test_chaos_simulator_multistage_diff(tmp_path: Path, monkeypatch):
    client = _make_client(tmp_path, monkeypatch)
    s1 = client.post("/api/simulator/start", json={"scenario_id": "kolkata_flood"})
    assert s1.status_code == 200
    d1 = s1.json()
    assert d1["current_stage"] == 1
    assert d1["is_simulated"] is True

    s2 = client.post("/api/simulator/next-event", json={"session_id": d1["session_id"]})
    assert s2.status_code == 200
    assert s2.json()["current_stage"] == 2

    s3 = client.post("/api/simulator/next-event", json={"session_id": d1["session_id"]})
    assert s3.status_code == 200
    d3 = s3.json()
    assert d3["current_stage"] == 3
    assert any("Calcutta Medical College" in f for f in d3["recommendation_diff"]["newly_blocked_facilities"])

    reset = client.post("/api/simulator/reset", json={"session_id": d1["session_id"], "scenario_id": "kolkata_flood"})
    assert reset.status_code == 200
    assert reset.json()["current_stage"] == 1
