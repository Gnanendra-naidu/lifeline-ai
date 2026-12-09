"""Edge-case, input validation, security, and accessibility tests for LifeLine AI."""

from __future__ import annotations

import re

from fastapi.testclient import TestClient

from app.main import app


def test_invalid_inputs_rejected_with_422() -> None:
    """Reject whitespace zone names, out-of-bounds coordinates, and negative supplies."""
    client = TestClient(app)

    base_payload = {
        "zone_name": "Valid Zone",
        "region_code": "CUSTOM",
        "disaster_type": "CYCLONE",
        "severity_hint": "HIGH",
        "affected_population": 500,
        "coordinates": {"lat": 17.5, "lon": 83.2},
        "supplies": {
            "medical_kits": 10,
            "clean_water_liters": 100,
            "food_rations": 50,
            "generators": 1,
        },
    }

    # Whitespace-only zone name
    bad_zone = {**base_payload, "zone_name": "   "}
    assert client.post("/api/dispatch", json=bad_zone).status_code == 422

    # Latitude out of WGS84 bounds
    bad_lat = {**base_payload, "coordinates": {"lat": 120.0, "lon": 83.2}}
    assert client.post("/api/dispatch", json=bad_lat).status_code == 422

    # Negative supply quantity
    bad_supply = {
        **base_payload,
        "supplies": {
            "medical_kits": -5,
            "clean_water_liters": 100,
            "food_rations": 50,
            "generators": 1,
        },
    }
    assert client.post("/api/dispatch", json=bad_supply).status_code == 422

    # Zero affected population
    bad_pop = {**base_payload, "affected_population": 0}
    assert client.post("/api/dispatch", json=bad_pop).status_code == 422


def test_unknown_preset_returns_404() -> None:
    """Return HTTP 404 when requesting an unrecognized preset scenario ID."""
    client = TestClient(app)
    resp = client.post("/api/dispatch/preset/unknown-crisis-999")
    assert resp.status_code == 404
    assert "Unknown preset" in resp.json()["detail"]


def test_multi_warehouse_spillover_and_shortfall_escalation() -> None:
    """Verify multi-hub spillover and COMMAND_REVIEW_FLAGGED on extreme demand."""
    client = TestClient(app)
    extreme_payload = {
        "zone_name": "Mega-Storm Coastal Corridor",
        "region_code": "VIZAG",
        "disaster_type": "CYCLONE",
        "severity_hint": "CRITICAL",
        "affected_population": 250000,
        "coordinates": {"lat": 17.8861, "lon": 83.4454},
        "supplies": {
            "medical_kits": 10000,
            "clean_water_liters": 300000,
            "food_rations": 100000,
            "generators": 500,
        },
        "special_notes": "Extreme coastal surge exceeding single depot reserves.",
    }
    resp = client.post("/api/dispatch", json=extreme_payload)
    assert resp.status_code == 200
    data = resp.json()

    # Spillover pulls from multiple warehouses across the regional network
    assert len(data["supply_report"]["selected_hub_ids"]) > 1
    assert data["dispatch_order"]["approval_status"] == "COMMAND_REVIEW_FLAGGED"
    assert "human commander sign-off" in data["dispatch_order"]["approval_rationale"]


def test_security_headers_and_accessibility_attributes() -> None:
    """Verify defensive HTTP headers and aria-labels on all static controls."""
    client = TestClient(app)
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "SAMEORIGIN"
    assert resp.headers.get("referrer-policy") == "strict-origin-when-cross-origin"

    html = resp.text
    controls = re.findall(r"<(?:input|select|textarea|button)\b[^>]*>", html)
    assert len(controls) >= 12
    for tag in controls:
        assert "aria-label=" in tag, f"Missing aria-label on control: {tag}"
