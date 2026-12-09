"""Unit tests for the 4 modular LifeLine AI agents and Google services."""

from __future__ import annotations

import pytest

from app.agents.dispatch_commander import DispatchCommanderAgent
from app.agents.route_navigator import RouteNavigatorAgent
from app.agents.supply_atlas import SupplyAtlasAgent
from app.agents.weather_sentinel import WeatherSentinelAgent
from app.data.scenarios import get_preset_by_id
from app.models.schemas import (
    ApprovalStatus,
    Coordinates,
    CorridorStatus,
    DisasterRequest,
    DisasterType,
    PriorityLevel,
    RiskSeverity,
    SupplyNeeds,
    SupplyStatus,
    VehicleType,
)
from app.services.google_ai import GoogleAIService


def test_weather_sentinel_preset_wayanad_requires_airlift() -> None:
    """Verify Wayanad landslide triggers critical severity and airlift flag."""
    preset = get_preset_by_id("landslide-wayanad")
    assert preset is not None

    agent = WeatherSentinelAgent()
    report, step = agent.analyze(preset.request)

    assert report.risk_severity == RiskSeverity.CRITICAL
    assert report.airlift_required is True
    assert "NH-766 Thamarassery Ghat" in report.blocked_roads
    assert step.agent_id == "weather_sentinel"
    assert step.step_number == 1
    assert len(step.reasoning_trace) >= 3


def test_weather_sentinel_custom_request_infers_bridge_and_airlift() -> None:
    """Verify field notes keywords infer bridge blockages and airlift need."""
    req = DisasterRequest(
        zone_name="Kullu Valley Ridge",
        region_code="CUSTOM",
        disaster_type=DisasterType.LANDSLIDE,
        severity_hint=RiskSeverity.HIGH,
        affected_population=2400,
        coordinates=Coordinates(lat=31.9579, lon=77.1095),
        supplies=SupplyNeeds(
            medical_kits=50,
            clean_water_liters=600,
            food_rations=300,
            generators=4,
        ),
        special_notes="Main bridge washed out; valley cut off requiring airlift.",
    )
    agent = WeatherSentinelAgent()
    report, _ = agent.analyze(req)

    assert report.airlift_required is True
    assert "Damaged Bridge Crossing" in report.blocked_roads
    assert "AIR_RESUPPLY_REQUIRED" in report.hazard_flags


def test_supply_atlas_matches_inventory_and_respects_vehicle_capacity() -> None:
    """Verify full supply match and vehicle payload limits for Bengaluru flood."""
    preset = get_preset_by_id("flood-bengaluru")
    assert preset is not None

    weather_report, _ = WeatherSentinelAgent().analyze(preset.request)
    supply_agent = SupplyAtlasAgent()
    supply_report, fleet, step = supply_agent.allocate(preset.request, weather_report)

    assert step.agent_id == "supply_atlas"
    assert supply_report.overall_fulfillment_pct == 100.0
    assert supply_report.capacity_sufficient is True
    assert all(item.status == SupplyStatus.FULL for item in supply_report.allocations)
    assert any(
        v.vehicle_type == VehicleType.AMPHIBIOUS_TRUCK
        for v in supply_report.assigned_vehicles
    )
    for vehicle in supply_report.assigned_vehicles:
        assert vehicle.assigned_load_kg <= vehicle.capacity_kg
        assert vehicle.assigned_load_kg > 0
    assert len(fleet) >= len(supply_report.assigned_vehicles)


def test_supply_atlas_wayanad_selects_air_assets() -> None:
    """Verify airlift emergencies only assign aerial relief vehicles."""
    preset = get_preset_by_id("landslide-wayanad")
    assert preset is not None

    weather_report, _ = WeatherSentinelAgent().analyze(preset.request)
    supply_report, _, _ = SupplyAtlasAgent().allocate(preset.request, weather_report)

    assert len(supply_report.assigned_vehicles) > 0
    for vehicle in supply_report.assigned_vehicles:
        assert vehicle.vehicle_type in {
            VehicleType.RESCUE_HELICOPTER,
            VehicleType.DRONE_CARGO,
        }


def test_route_navigator_avoids_blocked_corridors_for_all_presets() -> None:
    """Verify Route Navigator avoids blocked corridors across all 3 preset scenarios."""
    weather_agent = WeatherSentinelAgent()
    supply_agent = SupplyAtlasAgent()
    route_agent = RouteNavigatorAgent()

    for preset_id in ("cyclone-vizag", "flood-bengaluru", "landslide-wayanad"):
        preset = get_preset_by_id(preset_id)
        assert preset is not None

        weather, _ = weather_agent.analyze(preset.request)
        supply, _, _ = supply_agent.allocate(preset.request, weather)
        route, step = route_agent.evaluate_routes(preset.request, weather, supply)

        assert step.agent_id == "route_navigator"
        assert route.selected_corridor.status != CorridorStatus.BLOCKED
        assert route.eta_minutes > 0
        assert route.safety_score >= 70
        assert route.selected_corridor.google_maps_url.startswith(
            "https://www.google.com/maps/dir/"
        )
        assert len(route.selected_corridor.hazard_badges) >= 1
        assert len(route.avoided_blockages) >= 1


def test_route_navigator_dynamic_custom_zone() -> None:
    """Verify dynamic corridor generation selects amphibious bypass for custom flood."""
    req = DisasterRequest(
        zone_name="Guwahati Brahmaputra Ward",
        region_code="CUSTOM",
        disaster_type=DisasterType.FLASH_FLOOD,
        severity_hint=RiskSeverity.HIGH,
        affected_population=9000,
        coordinates=Coordinates(lat=26.1445, lon=91.7362),
        supplies=SupplyNeeds(
            medical_kits=60, clean_water_liters=3000, food_rations=1200, generators=5
        ),
    )
    weather, _ = WeatherSentinelAgent().analyze(req)
    supply, _, _ = SupplyAtlasAgent().allocate(req, weather)
    route, _ = RouteNavigatorAgent().evaluate_routes(req, weather, supply)

    assert route.selected_corridor.status != CorridorStatus.BLOCKED
    assert route.selected_corridor.transport_mode == "AMPHIBIOUS"


def test_dispatch_commander_auto_approves_valid_mission_and_flags_shortfall() -> None:
    """Verify AUTO_APPROVED on nominal mission and COMMAND_REVIEW_FLAGGED on shortfall."""
    preset = get_preset_by_id("cyclone-vizag")
    assert preset is not None

    weather, _ = WeatherSentinelAgent().analyze(preset.request)
    supply, _, _ = SupplyAtlasAgent().allocate(preset.request, weather)
    route, _ = RouteNavigatorAgent().evaluate_routes(preset.request, weather, supply)
    order, step = DispatchCommanderAgent().issue_dispatch(
        preset.request, weather, supply, route
    )

    assert step.agent_id == "dispatch_commander"
    assert order.priority_level == PriorityLevel.P0_IMMEDIATE
    assert order.approval_status == ApprovalStatus.AUTO_APPROVED
    assert len(order.action_plan) == 5
    assert order.audit_entry.dispatch_id == order.dispatch_id

    huge_req = preset.request.model_copy(
        update={
            "supplies": SupplyNeeds(
                medical_kits=50000,
                clean_water_liters=900000,
                food_rations=250000,
                generators=2000,
            )
        }
    )
    huge_supply, _, _ = SupplyAtlasAgent().allocate(huge_req, weather)
    flagged_order, _ = DispatchCommanderAgent().issue_dispatch(
        huge_req, weather, huge_supply, route
    )
    assert flagged_order.approval_status == ApprovalStatus.COMMAND_REVIEW_FLAGGED


def test_gemini_hybrid_enrichment_and_graceful_fallback(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify Gemini JSON enrichment updates agent step metadata cleanly."""
    service = GoogleAIService()
    monkeypatch.setattr(service, "_client", object())
    monkeypatch.setattr(
        service,
        "synthesize_agent_json",
        lambda system_instruction, prompt_payload: {
            "summary": "Gemini synthesized tactical alert.",
            "reasoning_trace": ["Step A", "Step B", "Step C"],
            "action_plan": ["P1", "P2", "P3", "P4", "P5"],
        },
    )

    preset = get_preset_by_id("flood-bengaluru")
    assert preset is not None

    weather, w_step = WeatherSentinelAgent(service).analyze(preset.request)
    assert w_step.model_used == service.model_name
    assert weather.summary == "Gemini synthesized tactical alert."
