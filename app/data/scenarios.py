"""Realistic one-click disaster preset scenarios and weather telemetry baselines."""

from __future__ import annotations

from dataclasses import dataclass

from app.models.schemas import (
    Coordinates,
    DisasterRequest,
    DisasterType,
    PresetScenario,
    RiskSeverity,
    SupplyNeeds,
)


@dataclass(frozen=True)
class WeatherProfile:
    """Simulated environmental & road closure profile for a disaster zone."""

    condition: str
    wind_kph: float
    rainfall_mm_hr: float
    flood_depth_m: float
    visibility_km: float
    risk_severity: RiskSeverity
    blocked_roads: tuple[str, ...]
    hazard_flags: tuple[str, ...]
    airlift_required: bool
    amphibious_recommended: bool


PRESET_SCENARIOS: list[PresetScenario] = [
    PresetScenario(
        id="cyclone-vizag",
        title="Coastal Cyclone Relief - Visakhapatnam",
        subtitle="Cat-4 Cyclonic Storm Surge • NH-16 Coastal Washout",
        badge="CYCLONE • CRITICAL",
        zone_summary="Visakhapatnam Coastal Belt (Bheemunipatnam – RK Beach Shelters)",
        request=DisasterRequest(
            scenario_id="cyclone-vizag",
            zone_name="Visakhapatnam Coastal Shelters",
            region_code="VIZAG",
            disaster_type=DisasterType.CYCLONE,
            severity_hint=RiskSeverity.CRITICAL,
            affected_population=18500,
            coordinates=Coordinates(lat=17.8861, lon=83.4454),
            supplies=SupplyNeeds(
                medical_kits=140,
                clean_water_liters=9500,
                food_rations=4200,
                generators=16,
            ),
            special_notes=(
                "Storm surge flooding along Beach Road and NH-16 coastal stretch; "
                "3 coastal relief shelters without grid power."
            ),
        ),
    ),
    PresetScenario(
        id="flood-bengaluru",
        title="Urban Flash Flood - Bengaluru",
        subtitle="Extreme Cloudburst (118 mm/hr) • ORR & Bellandur Submerged",
        badge="FLASH FLOOD • HIGH",
        zone_summary="Bengaluru East-South Basin (Bellandur – Koramangala – Silk Board)",
        request=DisasterRequest(
            scenario_id="flood-bengaluru",
            zone_name="Bengaluru Bellandur-Koramangala Basin",
            region_code="BLR",
            disaster_type=DisasterType.FLASH_FLOOD,
            severity_hint=RiskSeverity.HIGH,
            affected_population=12400,
            coordinates=Coordinates(lat=12.9279, lon=77.6762),
            supplies=SupplyNeeds(
                medical_kits=95,
                clean_water_liters=11000,
                food_rations=3600,
                generators=14,
            ),
            special_notes=(
                "ORR Bellandur underpass and Silk Board junction submerged up to 1.3m; "
                "require high-ground amphibious routing and emergency dewatering power."
            ),
        ),
    ),
    PresetScenario(
        id="landslide-wayanad",
        title="Landslide Medical Airlift - Wayanad",
        subtitle="Ghat Corridor Severed • Urgent Trauma Airlift to Meppadi",
        badge="LANDSLIDE • CRITICAL",
        zone_summary="Wayanad High-Range Zone (Meppadi – Chooralmala Cut-off Pocket)",
        request=DisasterRequest(
            scenario_id="landslide-wayanad",
            zone_name="Wayanad Meppadi-Chooralmala Zone",
            region_code="WAYANAD",
            disaster_type=DisasterType.LANDSLIDE,
            severity_hint=RiskSeverity.CRITICAL,
            affected_population=4200,
            coordinates=Coordinates(lat=11.5553, lon=76.1355),
            supplies=SupplyNeeds(
                medical_kits=180,
                clean_water_liters=1800,
                food_rations=950,
                generators=8,
            ),
            special_notes=(
                "NH-766 Thamarassery Ghat blocked by major mudslides and debris; "
                "immediate trauma medical airlift required via Kozhikode helipad vector."
            ),
        ),
    ),
]


SCENARIO_WEATHER_PROFILES: dict[str, WeatherProfile] = {
    "cyclone-vizag": WeatherProfile(
        condition="Severe Cyclonic Storm (Landfall Gusts & Coastal Surge)",
        wind_kph=142.0,
        rainfall_mm_hr=96.0,
        flood_depth_m=1.45,
        visibility_km=1.4,
        risk_severity=RiskSeverity.CRITICAL,
        blocked_roads=("NH-16 Coastal Stretch", "Beach Road Surge Zone"),
        hazard_flags=(
            "STORM_SURGE_1.5M",
            "GALE_FORCE_WINDS_142KPH",
            "DOWNED_POWER_LINES",
            "COASTAL_ROAD_WASHOUT",
        ),
        airlift_required=False,
        amphibious_recommended=True,
    ),
    "flood-bengaluru": WeatherProfile(
        condition="Extreme Urban Cloudburst & Lake Overflow",
        wind_kph=48.0,
        rainfall_mm_hr=118.0,
        flood_depth_m=1.25,
        visibility_km=2.8,
        risk_severity=RiskSeverity.HIGH,
        blocked_roads=(
            "ORR Bellandur Underpass",
            "Silk Board Junction",
            "Ecospace Drain Crossing",
        ),
        hazard_flags=(
            "URBAN_UNDERPASS_SUBMERGENCE",
            "STORMWATER_SURCHARGE",
            "GRID_SUBSTATION_ISOLATION",
        ),
        airlift_required=False,
        amphibious_recommended=True,
    ),
    "landslide-wayanad": WeatherProfile(
        condition="Heavy Monsoon & Active Slope Instability",
        wind_kph=64.0,
        rainfall_mm_hr=84.0,
        flood_depth_m=0.55,
        visibility_km=2.1,
        risk_severity=RiskSeverity.CRITICAL,
        blocked_roads=(
            "NH-766 Thamarassery Ghat",
            "Chooralmala Bailey Bridge Approach",
        ),
        hazard_flags=(
            "PRIMARY_GHAT_SEVERED",
            "ACTIVE_MUDFLOW_RISK",
            "ISOLATED_MEDICAL_POCKET",
        ),
        airlift_required=True,
        amphibious_recommended=False,
    ),
}


def get_preset_by_id(scenario_id: str) -> PresetScenario | None:
    """Return a preset scenario matching the given ID."""
    for preset in PRESET_SCENARIOS:
        if preset.id == scenario_id:
            return preset
    return None
