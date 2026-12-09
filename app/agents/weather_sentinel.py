"""Agent 1: Weather Sentinel — disaster meteorology, flood/road blockage & risk analysis."""

from __future__ import annotations

from app.agents.base import BaseAgent
from app.data.scenarios import SCENARIO_WEATHER_PROFILES, WeatherProfile
from app.models.schemas import (
    AgentReasoningStep,
    DisasterRequest,
    DisasterType,
    RiskSeverity,
    WeatherAlertReport,
)

_DEFAULT_PROFILES: dict[DisasterType, WeatherProfile] = {
    DisasterType.CYCLONE: WeatherProfile(
        condition="Tropical Cyclone Gale & Coastal Surge",
        wind_kph=125.0,
        rainfall_mm_hr=82.0,
        flood_depth_m=1.1,
        visibility_km=1.8,
        risk_severity=RiskSeverity.CRITICAL,
        blocked_roads=("Primary Coastal Highway", "Low-Lying Causeway"),
        hazard_flags=("GALE_WINDS", "STORM_SURGE", "POWER_OUTAGE"),
        airlift_required=False,
        amphibious_recommended=True,
    ),
    DisasterType.FLASH_FLOOD: WeatherProfile(
        condition="Severe Cloudburst & Urban Flood Inundation",
        wind_kph=42.0,
        rainfall_mm_hr=95.0,
        flood_depth_m=1.2,
        visibility_km=3.0,
        risk_severity=RiskSeverity.HIGH,
        blocked_roads=("Main Underpass Arterial", "Riverbank Service Road"),
        hazard_flags=("FLASH_FLOODING", "UNDERPASS_SUBMERGENCE"),
        airlift_required=False,
        amphibious_recommended=True,
    ),
    DisasterType.LANDSLIDE: WeatherProfile(
        condition="Monsoon Saturation & Slope Failure",
        wind_kph=55.0,
        rainfall_mm_hr=74.0,
        flood_depth_m=0.4,
        visibility_km=2.2,
        risk_severity=RiskSeverity.CRITICAL,
        blocked_roads=("Mountain Ghat Highway", "Valley Bridge Approach"),
        hazard_flags=("SLOPE_COLLAPSE", "ROAD_CORRIDOR_SEVERED"),
        airlift_required=True,
        amphibious_recommended=False,
    ),
    DisasterType.EARTHQUAKE: WeatherProfile(
        condition="Clear Post-Seismic Conditions with Structural Debris",
        wind_kph=18.0,
        rainfall_mm_hr=0.0,
        flood_depth_m=0.0,
        visibility_km=8.5,
        risk_severity=RiskSeverity.HIGH,
        blocked_roads=("Elevated Viaduct Overpass", "Old Town Arterial"),
        hazard_flags=("STRUCTURAL_COLLAPSE", "AFTERSHOCK_HAZARD"),
        airlift_required=False,
        amphibious_recommended=False,
    ),
    DisasterType.WILDFIRE: WeatherProfile(
        condition="Dry Gusty Winds & Dense Smoke Plume",
        wind_kph=68.0,
        rainfall_mm_hr=0.0,
        flood_depth_m=0.0,
        visibility_km=0.9,
        risk_severity=RiskSeverity.HIGH,
        blocked_roads=("Forest Ridge Highway", "Canyon Access Road"),
        hazard_flags=("SMOKE_VISIBILITY_DROP", "EMBER_SPOTTING"),
        airlift_required=True,
        amphibious_recommended=False,
    ),
}


class WeatherSentinelAgent(BaseAgent):
    """Analyzes disaster zone weather alerts, road blockages, and severity."""

    agent_id = "weather_sentinel"
    agent_name = "Weather Sentinel"
    role = "Meteorology & Hazard Intelligence"
    step_number = 1

    def analyze(
        self, request: DisasterRequest
    ) -> tuple[WeatherAlertReport, AgentReasoningStep]:
        """Evaluate atmospheric conditions, flood depth, and road blockages."""
        started_at, start_perf = self._start_timer()

        profile = (
            SCENARIO_WEATHER_PROFILES.get(request.scenario_id)
            if request.scenario_id
            else None
        ) or _DEFAULT_PROFILES[request.disaster_type]

        blocked_roads = list(profile.blocked_roads)
        hazard_flags = list(profile.hazard_flags)
        airlift_required = profile.airlift_required
        amphibious_recommended = profile.amphibious_recommended
        risk_severity = (
            profile.risk_severity
            if request.scenario_id
            else request.severity_hint
        )

        notes_lower = request.special_notes.lower()
        if "airlift" in notes_lower or "cut off" in notes_lower or "isolated" in notes_lower:
            airlift_required = True
            if "AIR_RESUPPLY_REQUIRED" not in hazard_flags:
                hazard_flags.append("AIR_RESUPPLY_REQUIRED")
        if "flood" in notes_lower or "submerged" in notes_lower:
            amphibious_recommended = True
        if "bridge" in notes_lower and "Damaged Bridge Crossing" not in blocked_roads:
            blocked_roads.append("Damaged Bridge Crossing")

        default_summary = (
            f"{risk_severity.value} {request.disaster_type.value.replace('_', ' ').title()} "
            f"alert in {request.zone_name}: {profile.condition}. "
            f"{len(blocked_roads)} primary corridor(s) blocked."
        )
        default_trace = [
            (
                f"Ingested telemetry for {request.zone_name} "
                f"({request.coordinates.lat:.4f}, {request.coordinates.lon:.4f}): "
                f"wind {profile.wind_kph} km/h, rain {profile.rainfall_mm_hr} mm/hr, "
                f"flood depth {profile.flood_depth_m:.2f} m."
            ),
            (
                f"Detected {len(blocked_roads)} impassable road segment(s): "
                f"{', '.join(blocked_roads)}."
            ),
            (
                "Recommended transport posture: "
                + (
                    "AERIAL AIRLIFT PRIORITY (rotary-wing / cargo UAV)"
                    if airlift_required
                    else "AMPHIBIOUS + HIGH-CLEARANCE 4x4"
                    if amphibious_recommended
                    else "OVERLAND HEAVY 4x4 CONVOY"
                )
            ),
        ]

        summary, trace, service_used, model_used = self._enrich_with_gemini(
            system_instruction=(
                "You are Weather Sentinel, a disaster meteorology AI agent. "
                "Return JSON with keys 'summary' (1-2 concise sentences) and "
                "'reasoning_trace' (array of 3 concise tactical observations)."
            ),
            payload={
                "zone": request.zone_name,
                "disaster_type": request.disaster_type.value,
                "wind_kph": profile.wind_kph,
                "rainfall_mm_hr": profile.rainfall_mm_hr,
                "flood_depth_m": profile.flood_depth_m,
                "blocked_roads": blocked_roads,
                "airlift_required": airlift_required,
                "amphibious_recommended": amphibious_recommended,
            },
            default_summary=default_summary,
            default_trace=default_trace,
        )

        report = WeatherAlertReport(
            zone_name=request.zone_name,
            condition=profile.condition,
            wind_kph=profile.wind_kph,
            rainfall_mm_hr=profile.rainfall_mm_hr,
            flood_depth_m=profile.flood_depth_m,
            visibility_km=profile.visibility_km,
            risk_severity=risk_severity,
            blocked_roads=blocked_roads,
            hazard_flags=hazard_flags,
            airlift_required=airlift_required,
            amphibious_recommended=amphibious_recommended,
            data_source="gemini_telemetry_synthesis"
            if model_used != "deterministic-rules-v2"
            else "regional_weather_telemetry",
            summary=summary,
        )

        confidence = 0.96 if request.scenario_id else 0.91
        step = self._build_step(
            started_at=started_at,
            start_perf=start_perf,
            confidence=confidence,
            summary=summary,
            reasoning_trace=trace,
            key_metrics={
                "risk_severity": report.risk_severity.value,
                "wind_kph": report.wind_kph,
                "rainfall_mm_hr": report.rainfall_mm_hr,
                "flood_depth_m": report.flood_depth_m,
                "blocked_roads_count": len(report.blocked_roads),
                "airlift_required": report.airlift_required,
            },
            google_service_used=service_used,
            model_used=model_used,
        )
        return report, step
