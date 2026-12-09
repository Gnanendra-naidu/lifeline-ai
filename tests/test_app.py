"""Edge-case, input validation, security, and accessibility tests for LifeLine AI."""

from __future__ import annotations

import json
import re
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from fastapi.testclient import TestClient

from app.agents.dispatch_commander import DispatchCommanderAgent
from app.agents.route_navigator import RouteNavigatorAgent
from app.agents.supply_atlas import SupplyAtlasAgent
from app.agents.weather_sentinel import WeatherSentinelAgent
from app.data.scenarios import get_preset_by_id
from app.db.supabase_client import ReliefDispatchRepository, dispatch_repository
from app.main import app
from app.models.schemas import SwarmRunResponse
from app.services.google_ai import GoogleAIService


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
    assert "Recent Autonomous Dispatches (Live Database)" in html


def test_dispatches_endpoint_persists_and_orders_most_recent() -> None:
    """Verify dispatches persist to fallback store and GET /api/dispatches returns newest."""
    dispatch_repository.clear_fallback()
    client = TestClient(app)

    r1 = client.post("/api/dispatch/preset/cyclone-vizag")
    assert r1.status_code == 200
    r2 = client.post("/api/dispatch/preset/flood-bengaluru")
    assert r2.status_code == 200

    res = client.get("/api/dispatches")
    assert res.status_code == 200
    body = res.json()
    assert body["storage_mode"] == "in_memory_fallback"
    assert body["count"] >= 2
    dispatches = body["dispatches"]
    assert dispatches[0]["scenario_name"] == "Urban Flash Flood - Bengaluru"
    assert dispatches[1]["scenario_name"] == "Coastal Cyclone Relief - Visakhapatnam"
    for row in dispatches[:2]:
        for key in (
            "scenario_name",
            "location",
            "severity",
            "weather_report",
            "supply_allocation",
            "safe_route",
            "dispatch_order",
        ):
            assert key in row


def test_supabase_client_insert_and_query_with_mock_client() -> None:
    """Verify ReliefDispatchRepository writes to and queries relief_dispatches table."""
    stored_rows: list[dict[str, Any]] = []

    class FakeTableQuery:
        """Minimal mock of Supabase PostgREST table query builder."""

        def __init__(self, table_name: str) -> None:
            """Capture target table name."""
            self.table_name = table_name
            self._limit = 10

        def insert(self, payload: dict[str, Any]) -> FakeTableQuery:
            """Store inserted row and return self for chaining."""
            stored_rows.append(payload)
            self._inserted = [payload]
            return self

        def select(self, _columns: str) -> FakeTableQuery:
            """Accept column projection."""
            return self

        def order(self, _col: str, desc: bool = False) -> FakeTableQuery:
            """Accept sort order."""
            self._desc = desc
            return self

        def limit(self, count: int) -> FakeTableQuery:
            """Store row limit."""
            self._limit = count
            return self

        def execute(self) -> SimpleNamespace:
            """Return stored rows in reverse chronological order."""
            if hasattr(self, "_inserted"):
                return SimpleNamespace(data=self._inserted)
            ordered = sorted(
                stored_rows,
                key=lambda item: str(item.get("created_at", "")),
                reverse=getattr(self, "_desc", True),
            )
            return SimpleNamespace(data=ordered[: self._limit])

    class FakeSupabaseClient:
        """Mock Supabase client exposing `.table(name)`."""

        def table(self, name: str) -> FakeTableQuery:
            """Return FakeTableQuery for the requested table."""
            assert name == "relief_dispatches"
            return FakeTableQuery(name)

    preset = get_preset_by_id("landslide-wayanad")
    assert preset is not None
    weather, w_step = WeatherSentinelAgent().analyze(preset.request)
    supply, fleet, s_step = SupplyAtlasAgent().allocate(preset.request, weather)
    route, r_step = RouteNavigatorAgent().evaluate_routes(preset.request, weather, supply)
    order, d_step = DispatchCommanderAgent().issue_dispatch(
        preset.request, weather, supply, route
    )

    run_resp = SwarmRunResponse(
        run_id="RUN-MOCK-01",
        executed_at=order.generated_at,
        execution_mode="deterministic_fallback",
        request=preset.request,
        weather_report=weather,
        supply_report=supply,
        route_report=route,
        dispatch_order=order,
        reasoning_steps=[w_step, s_step, r_step, d_step],
        fleet_telemetry=fleet,
        approval_log=[order.audit_entry],
        google_services=GoogleAIService().get_status(),
    )

    repo = ReliefDispatchRepository(client=FakeSupabaseClient())
    assert repo.is_supabase_active is True
    assert repo.storage_mode == "supabase"

    saved = repo.save_dispatch(run_resp)
    assert saved["scenario_name"] == "Landslide Medical Airlift - Wayanad"
    fetched = repo.list_recent_dispatches(limit=10)
    assert len(fetched) == 1
    assert fetched[0]["dispatch_order"]["dispatch_id"] == order.dispatch_id


def test_cors_and_vercel_render_frontend_config() -> None:
    """Verify CORS allows Vercel origin and frontend defines API_BASE_URL & wake notice."""
    client = TestClient(app)

    preflight = client.options(
        "/api/dispatches",
        headers={
            "Origin": "https://lifeline-ai-eta-five.vercel.app",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Content-Type",
        },
    )
    assert preflight.status_code == 200
    allow_origin = preflight.headers.get("access-control-allow-origin")
    assert allow_origin in {"https://lifeline-ai-eta-five.vercel.app", "*"}

    html = client.get("/").text
    assert "const API_BASE_URL" in html
    assert "https://lifeline-ai-api.onrender.com" in html
    assert "Connecting to AI Server — waking up free instance, ~50s..." in html

    js = client.get("/static/app.js").text
    assert 'fetch("/api/' not in js
    assert "apiFetch(" in js
    assert "Visakhapatnam Cyclone" in js
    assert "Bengaluru Flash Flood" in js
    assert "Wayanad Landslide" in js
    assert "APPROVED & DISPATCHED" in js

    for box_heading in (
        "Weather &amp; Danger",
        "Relief Supplies Sent",
        "Safest Route &amp; ETA",
        "Dispatch Status",
    ):
        assert box_heading in html


def test_leaflet_map_assets_legend_and_depot_coordinates() -> None:
    """Verify Leaflet CDN, map container, legend, and backend depot coordinates."""
    client = TestClient(app)

    html = client.get("/").text
    assert "https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" in html
    assert "https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" in html
    assert 'id="disasterMap"' in html
    assert "Red = Disaster Zone" in html
    assert "Blue = Relief Depot" in html
    assert "Green = Safe Delivery Route" in html

    js = client.get("/static/app.js").text
    assert "initDisasterMap" in js
    assert "renderDisasterMap" in js
    assert "17.6868, 83.2185" in js
    assert "12.9716, 77.5946" in js
    assert "11.6854, 76.132" in js

    run = client.post("/api/dispatch/preset/cyclone-vizag")
    assert run.status_code == 200
    body = run.json()
    assert body["supply_report"]["primary_warehouse_coordinates"]["lat"] > 0
    assert body["route_report"]["selected_corridor"]["origin_coordinates"]["lon"] > 0


def test_sidebar_navigation_and_safety_instructions_card() -> None:
    """Verify two-column sidebar navigation items, quick switcher, and safety checklist."""
    client = TestClient(app)
    html = client.get("/").text

    for label in (
        "Disaster Relief Helper",
        "MENU",
        "Area Map",
        "Safety Guide",
        "Supplies",
        "Deliveries",
        "AI Assistant",
        "History",
        "ACCOUNT",
        "Settings",
        "SAFETY INSTRUCTIONS",
        "Select Disaster in Your Area",
        "Quick Scenario",
    ):
        assert label in html

    js = client.get("/static/app.js").text
    assert "SAFETY_PLAYBOOKS" in js
    assert "switchView" in js
    assert "invalidateSize" in js


def test_vercel_rewrites_satellite_layers_and_day_night_mode() -> None:
    """Verify vercel.json static/API routes, 3 Leaflet tile layers, and Day/Night mode."""
    vercel_cfg = json.loads(Path("vercel.json").read_text(encoding="utf-8"))
    builds = vercel_cfg.get("builds", [])
    assert {"src": "app/static/**", "use": "@vercel/static"} in builds
    routes = vercel_cfg.get("routes", [])
    assert {"src": "/api/(.*)", "dest": "/app/main.py"} in routes
    assert {"src": "/static/(.*)", "dest": "/app/static/$1"} in routes
    assert {"src": "/(.*)", "dest": "/app/static/index.html"} in routes

    client = TestClient(app)
    html = client.get("/").text
    assert 'id="themeToggleHeader"' in html
    assert 'id="themeToggleSidebar"' in html
    assert 'data-map-layer="street"' in html
    assert 'data-map-layer="satellite"' in html
    assert 'data-map-layer="night"' not in html
    assert "https://lifeline-ai-api.onrender.com" in html

    js = client.get("/static/app.js").text
    assert "World_Imagery/MapServer/tile" in js
    assert "World_Boundaries_and_Places/MapServer/tile" in js
    assert "basemaps.cartocdn.com/dark_all" not in js
    assert "lifeline_theme" in js
    assert "DEFAULT_PRESETS" in js
    assert "Promise.allSettled" in js


def test_welcome_splash_and_replay_intro_controls() -> None:
    """Verify full-screen Canvas intro overlay, map search bar, GPS button, and replay control."""
    client = TestClient(app)
    html = client.get("/").text
    css = client.get("/static/styles.css").text
    js = client.get("/static/app.js").text

    # 1. Full-screen animated HTML5 Canvas intro video overlay
    assert 'id="intro-video-overlay"' in html
    assert 'id="introCanvas"' in html
    assert 'id="splashGetStartedBtn"' in html
    assert 'id="replayIntroBtn"' in html
    assert "Autonomous Multi-Agent Disaster Relief &amp; Logistics Swarm" in html
    assert "Get Started" in html
    assert "Replay Intro" in html
    assert "svg-shield-path" in html
    assert "svg-heartbeat-line" in html

    assert "#0b1120" in css
    assert "z-index: 9999" in css
    assert "0.6s ease" in css
    assert "drawStroke" in css

    assert "startIntroCanvas" in js
    assert "stopIntroCanvas" in js
    assert "dismissWelcomeSplash" in js
    assert "replayWelcomeSplash" in js
    assert "sessionStorage" not in js
    assert 'triggerPreset("cyclone-vizag")' in js

    # 2. Map Location Search Bar & GPS Current Location button
    assert 'id="mapSearchInput"' in html
    assert 'id="mapSearchBtn"' in html
    assert 'id="myLocationBtn"' in html
    assert "My Current Location" in html
    assert "nominatim.openstreetmap.org/search?format=json" in js
    assert "nominatim.openstreetmap.org/reverse?format=json" in js
    assert "navigator.geolocation.getCurrentPosition" in js
    assert "Your Current Location" in js
    assert "prefillCustomLocation" in js
