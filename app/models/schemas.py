"""Pydantic v2 domain models for LifeLine AI multi-agent disaster relief."""

from __future__ import annotations

import math
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, field_validator, model_validator


class DisasterType(StrEnum):
    """Supported disaster classifications."""

    CYCLONE = "CYCLONE"
    FLASH_FLOOD = "FLASH_FLOOD"
    LANDSLIDE = "LANDSLIDE"
    EARTHQUAKE = "EARTHQUAKE"
    WILDFIRE = "WILDFIRE"


class RiskSeverity(StrEnum):
    """Weather and terrain risk severity tiers."""

    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class SupplyStatus(StrEnum):
    """Fulfillment status for an allocated relief supply line."""

    FULL = "FULL"
    PARTIAL = "PARTIAL"
    SHORTFALL = "SHORTFALL"


class VehicleType(StrEnum):
    """Specialized disaster relief vehicle classifications."""

    AMPHIBIOUS_TRUCK = "AMPHIBIOUS_TRUCK"
    HEAVY_CARGO_4X4 = "HEAVY_CARGO_4X4"
    RESCUE_HELICOPTER = "RESCUE_HELICOPTER"
    DRONE_CARGO = "DRONE_CARGO"


class VehicleStatus(StrEnum):
    """Operational telemetry state for a relief vehicle."""

    STANDBY = "STANDBY"
    DISPATCHED = "DISPATCHED"
    EN_ROUTE = "EN_ROUTE"
    AIRBORNE = "AIRBORNE"


class CorridorStatus(StrEnum):
    """Safety classification for an evaluated delivery corridor."""

    CLEAR = "CLEAR"
    CAUTION = "CAUTION"
    BLOCKED = "BLOCKED"


class ApprovalStatus(StrEnum):
    """Autonomous dispatch commander authorization state."""

    AUTO_APPROVED = "AUTO_APPROVED"
    COMMAND_REVIEW_FLAGGED = "COMMAND_REVIEW_FLAGGED"


class PriorityLevel(StrEnum):
    """Dispatch priority classification."""

    P0_IMMEDIATE = "P0_IMMEDIATE"
    P1_URGENT = "P1_URGENT"
    P2_STANDARD = "P2_STANDARD"


class Coordinates(BaseModel):
    """WGS84 geographic coordinates."""

    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)

    @field_validator("lat", "lon")
    @classmethod
    def ensure_finite_coordinate(cls, value: float) -> float:
        """Reject NaN or infinite coordinate values."""
        if not math.isfinite(value):
            raise ValueError("Coordinate values must be finite numbers.")
        return value


class SupplyNeeds(BaseModel):
    """Requested emergency relief quantities."""

    medical_kits: int = Field(default=0, ge=0)
    clean_water_liters: int = Field(default=0, ge=0)
    food_rations: int = Field(default=0, ge=0)
    generators: int = Field(default=0, ge=0)

    @model_validator(mode="after")
    def ensure_nonzero_request(self) -> SupplyNeeds:
        """Ensure at least one relief supply quantity is greater than zero."""
        total = (
            self.medical_kits
            + self.clean_water_liters
            + self.food_rations
            + self.generators
        )
        if total <= 0:
            raise ValueError("At least one emergency supply item must be requested.")
        return self


class DisasterRequest(BaseModel):
    """Incoming emergency request submitted via preset or custom form."""

    scenario_id: str | None = Field(default=None)
    zone_name: str = Field(..., min_length=2, max_length=120)
    region_code: str = Field(default="CUSTOM", min_length=2, max_length=32)
    disaster_type: DisasterType
    severity_hint: RiskSeverity = RiskSeverity.HIGH
    affected_population: int = Field(default=1000, ge=1, le=5_000_000)
    coordinates: Coordinates
    supplies: SupplyNeeds
    special_notes: str = Field(default="", max_length=500)

    @field_validator("zone_name", "region_code")
    @classmethod
    def strip_nonempty_text(cls, value: str) -> str:
        """Trim surrounding whitespace and reject blank names or region codes."""
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Field must contain at least 2 non-whitespace characters.")
        return cleaned


class PresetScenario(BaseModel):
    """One-click realistic disaster preset scenario."""

    id: str
    title: str
    subtitle: str
    badge: str
    zone_summary: str
    request: DisasterRequest


class WeatherAlertReport(BaseModel):
    """Output of Agent 1: Weather Sentinel."""

    zone_name: str
    condition: str
    wind_kph: float = Field(..., ge=0.0)
    rainfall_mm_hr: float = Field(..., ge=0.0)
    flood_depth_m: float = Field(..., ge=0.0)
    visibility_km: float = Field(..., ge=0.0)
    risk_severity: RiskSeverity
    blocked_roads: list[str] = Field(default_factory=list)
    hazard_flags: list[str] = Field(default_factory=list)
    airlift_required: bool = False
    amphibious_recommended: bool = False
    data_source: str = "regional_telemetry"
    summary: str


class SupplyAllocationItem(BaseModel):
    """Line-item supply match from regional warehouse inventory."""

    item_type: str
    label: str
    unit: str
    requested_qty: int = Field(..., ge=0)
    allocated_qty: int = Field(..., ge=0)
    shortfall_qty: int = Field(..., ge=0)
    fulfillment_pct: float = Field(..., ge=0.0, le=100.0)
    warehouse_id: str
    warehouse_name: str
    unit_weight_kg: float = Field(..., ge=0.0)
    total_weight_kg: float = Field(..., ge=0.0)
    status: SupplyStatus


class VehicleTelemetry(BaseModel):
    """Live vehicle telemetry and load state."""

    vehicle_id: str
    callsign: str
    vehicle_type: VehicleType
    home_hub: str
    warehouse_id: str
    capacity_kg: float = Field(..., gt=0.0)
    assigned_load_kg: float = Field(default=0.0, ge=0.0)
    utilization_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    fuel_or_battery_pct: float = Field(..., ge=0.0, le=100.0)
    max_speed_kph: float = Field(..., gt=0.0)
    status: VehicleStatus
    coordinates: Coordinates
    telemetry_health: str = "NOMINAL"
    assigned_mission: str | None = None


class SupplyAtlasReport(BaseModel):
    """Output of Agent 2: Supply Atlas."""

    selected_hub_ids: list[str]
    primary_warehouse_id: str
    primary_warehouse_name: str
    primary_warehouse_coordinates: Coordinates | None = None
    allocations: list[SupplyAllocationItem]
    assigned_vehicles: list[VehicleTelemetry]
    total_requested_weight_kg: float
    total_allocated_weight_kg: float
    overall_fulfillment_pct: float
    capacity_sufficient: bool
    summary: str


class RouteHazardBadge(BaseModel):
    """UI badge summarizing a specific corridor hazard or clearance."""

    severity: str  # "SAFE" | "CAUTION" | "BLOCKED"
    label: str
    detail: str


class CorridorEvaluation(BaseModel):
    """Candidate delivery route evaluated by Route Navigator."""

    corridor_id: str
    corridor_name: str
    origin_warehouse_id: str
    origin_name: str
    origin_coordinates: Coordinates | None = None
    transport_mode: str  # "ROAD" | "AMPHIBIOUS" | "AIR"
    distance_km: float = Field(..., gt=0.0)
    eta_minutes: int = Field(..., gt=0)
    safety_score: int = Field(..., ge=0, le=100)
    status: CorridorStatus
    avoided_hazards: list[str] = Field(default_factory=list)
    hazard_badges: list[RouteHazardBadge] = Field(default_factory=list)
    waypoints: list[str] = Field(default_factory=list)
    google_maps_url: str
    route_source: str = "corridor_graph"


class RouteNavigatorReport(BaseModel):
    """Output of Agent 3: Route Navigator."""

    selected_corridor: CorridorEvaluation
    alternative_corridors: list[CorridorEvaluation] = Field(default_factory=list)
    avoided_blockages: list[str] = Field(default_factory=list)
    eta_minutes: int
    safety_score: int
    summary: str


class AgentReasoningStep(BaseModel):
    """Structured reasoning trace emitted by each modular AI agent."""

    agent_id: str
    agent_name: str
    role: str
    step_number: int = Field(..., ge=1, le=4)
    status: str = "COMPLETE"
    started_at: datetime
    completed_at: datetime
    duration_ms: int = Field(..., ge=0)
    confidence: float = Field(..., ge=0.0, le=1.0)
    summary: str
    reasoning_trace: list[str] = Field(default_factory=list)
    key_metrics: dict[str, Any] = Field(default_factory=dict)
    google_service_used: str = "Deterministic Engine"
    model_used: str = "deterministic-rules-v2"


class ApprovalLogEntry(BaseModel):
    """Immutable audit log entry for autonomous dispatch authorization."""

    log_id: str
    dispatch_id: str
    timestamp: datetime
    zone_name: str
    disaster_type: DisasterType
    priority_level: PriorityLevel
    approval_status: ApprovalStatus
    selected_corridor: str
    eta_minutes: int
    fulfillment_pct: float
    assigned_callsigns: list[str]
    rationale: str


class DispatchOrder(BaseModel):
    """Output of Agent 4: Dispatch Commander."""

    dispatch_id: str
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    priority_level: PriorityLevel
    approval_status: ApprovalStatus
    approval_rationale: str
    assigned_callsigns: list[str]
    selected_corridor_name: str
    eta_minutes: int
    action_plan: list[str]
    human_readable_brief: str
    audit_entry: ApprovalLogEntry


class GoogleServicesStatus(BaseModel):
    """Live diagnostic status of Google Services integrations."""

    gemini_sdk_installed: bool
    gemini_api_configured: bool
    gemini_model: str
    google_maps_routes_configured: bool
    google_maps_deep_links_enabled: bool
    active_mode: str


class SwarmRunResponse(BaseModel):
    """Complete end-to-end payload returned to the LifeLine AI UI."""

    run_id: str
    executed_at: datetime
    execution_mode: str
    request: DisasterRequest
    weather_report: WeatherAlertReport
    supply_report: SupplyAtlasReport
    route_report: RouteNavigatorReport
    dispatch_order: DispatchOrder
    reasoning_steps: list[AgentReasoningStep]
    fleet_telemetry: list[VehicleTelemetry]
    approval_log: list[ApprovalLogEntry]
    google_services: GoogleServicesStatus
