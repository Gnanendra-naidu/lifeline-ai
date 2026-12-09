"""Integration tests for FastAPI endpoints, SSE streaming, and dashboard HTML."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_dashboard_html_renders_and_contains_required_sections() -> None:
    """Verify dashboard HTML and favicon endpoint render with expected UI sections."""
    client = TestClient(app)
    resp = client.get("/")
    assert resp.status_code == 200
    html = resp.text
    assert "LifeLine AI" in html
    assert "Choose an Emergency" in html
    assert "AI Action Plan" in html
    assert "Show Technical AI Agent Logs (4-Agent Pipeline)" in html
    assert "Vehicle Telemetry Status" in html
    assert "Supply Allocation" in html
    assert "Autonomous Dispatch Approval Log" in html
    assert "Recent Autonomous Dispatches (Live Database)" in html

    favicon_resp = client.get("/favicon.ico")
    assert favicon_resp.status_code == 204


def test_health_and_presets_endpoints() -> None:
    """Verify /api/health and /api/presets return expected status and 3 preset titles."""
    client = TestClient(app)

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert "google_services" in health.json()

    presets = client.get("/api/presets")
    assert presets.status_code == 200
    titles = [item["title"] for item in presets.json()]
    assert titles == [
        "Coastal Cyclone Relief - Visakhapatnam",
        "Urban Flash Flood - Bengaluru",
        "Landslide Medical Airlift - Wayanad",
    ]


def test_preset_dispatch_and_telemetry_approval_log() -> None:
    """Verify all 3 presets execute end-to-end and populate the approval log."""
    client = TestClient(app)
    for preset_id in ("cyclone-vizag", "flood-bengaluru", "landslide-wayanad"):
        resp = client.post(f"/api/dispatch/preset/{preset_id}")
        assert resp.status_code == 200
        body = resp.json()
        assert len(body["reasoning_steps"]) == 4
        assert body["dispatch_order"]["dispatch_id"].startswith("DSP-")
        assert len(body["supply_report"]["allocations"]) == 4
        assert body["route_report"]["selected_corridor"]["status"] != "BLOCKED"

    telemetry = client.get("/api/telemetry")
    assert telemetry.status_code == 200
    assert len(telemetry.json()["approval_log"]) >= 3


def test_custom_dispatch_validation_and_sse_stream() -> None:
    """Verify zero-supply rejection and SSE streaming across all 4 agents."""
    client = TestClient(app)

    invalid_payload = {
        "zone_name": "Test Zone",
        "region_code": "CUSTOM",
        "disaster_type": "FLASH_FLOOD",
        "severity_hint": "HIGH",
        "affected_population": 1000,
        "coordinates": {"lat": 13.0, "lon": 77.6},
        "supplies": {
            "medical_kits": 0,
            "clean_water_liters": 0,
            "food_rations": 0,
            "generators": 0,
        },
    }
    bad_resp = client.post("/api/dispatch", json=invalid_payload)
    assert bad_resp.status_code == 422

    valid_payload = {
        "zone_name": "Chennai Adyar Flood Pocket",
        "region_code": "CUSTOM",
        "disaster_type": "FLASH_FLOOD",
        "severity_hint": "HIGH",
        "affected_population": 6500,
        "coordinates": {"lat": 13.0012, "lon": 80.2565},
        "supplies": {
            "medical_kits": 80,
            "clean_water_liters": 4000,
            "food_rations": 1500,
            "generators": 6,
        },
        "special_notes": "Adyar bridge submerged; prioritize amphibious delivery.",
    }
    with client.stream("POST", "/api/dispatch/stream", json=valid_payload) as stream_resp:
        assert stream_resp.status_code == 200
        text = "".join(stream_resp.iter_text())

    assert "event: agent_started" in text
    assert "event: agent_completed" in text
    assert "event: swarm_completed" in text
    assert text.count("event: agent_completed") == 4
