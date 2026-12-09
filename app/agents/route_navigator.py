"""Agent 3: Route Navigator — hazard-aware corridor evaluation & ETA calculation."""

from __future__ import annotations

from app.agents.base import BaseAgent
from app.data.logistics_catalog import CORRIDOR_TEMPLATES, WAREHOUSE_MAP, CorridorTemplate
from app.models.schemas import (
    AgentReasoningStep,
    CorridorEvaluation,
    CorridorStatus,
    DisasterRequest,
    RouteHazardBadge,
    RouteNavigatorReport,
    SupplyAtlasReport,
    WeatherAlertReport,
)
from app.services.google_maps import (
    build_google_maps_directions_url,
    compute_google_route_metrics,
    haversine_km,
)


class RouteNavigatorAgent(BaseAgent):
    """Evaluates safe delivery corridors avoiding blocked roads and calculates ETA."""

    agent_id = "route_navigator"
    agent_name = "Route Navigator"
    role = "Corridor Safety & ETA Optimization"
    step_number = 3

    def _build_dynamic_templates(
        self,
        request: DisasterRequest,
        supply: SupplyAtlasReport,
    ) -> list[CorridorTemplate]:
        """Generate candidate road, amphibious, and air corridors for custom zones."""
        origin_wh = WAREHOUSE_MAP[supply.primary_warehouse_id]
        straight_km = max(8.0, haversine_km(origin_wh.coordinates, request.coordinates))
        road_km = round(straight_km * 1.28, 1)
        bypass_km = round(straight_km * 1.42, 1)
        air_km = round(straight_km * 1.05, 1)

        return [
            CorridorTemplate(
                corridor_id=f"COR-{request.region_code}-DIRECT",
                region_code=request.region_code,
                corridor_name=f"{origin_wh.city} - {request.zone_name} Direct Highway",
                origin_warehouse_id=origin_wh.warehouse_id,
                transport_mode="ROAD",
                distance_km=road_km,
                base_speed_kph=48.0,
                waypoints=(origin_wh.name, "Primary Arterial", request.zone_name),
                exposed_roads=tuple(
                    weather_road
                    for weather_road in ["Primary Highway", "Main Underpass Arterial"]
                ),
                flood_vulnerable=True,
                landslide_vulnerable=True,
            ),
            CorridorTemplate(
                corridor_id=f"COR-{request.region_code}-BYPASS",
                region_code=request.region_code,
                corridor_name=f"{origin_wh.city} Elevated Bypass & Amphibious Corridor",
                origin_warehouse_id=origin_wh.warehouse_id,
                transport_mode="AMPHIBIOUS",
                distance_km=bypass_km,
                base_speed_kph=40.0,
                waypoints=(origin_wh.name, "Elevated Ridge Bypass", request.zone_name),
                exposed_roads=(),
                flood_vulnerable=False,
                landslide_vulnerable=False,
            ),
            CorridorTemplate(
                corridor_id=f"COR-{request.region_code}-AIR",
                region_code=request.region_code,
                corridor_name=f"{origin_wh.city} - {request.zone_name} Aerial Relief Vector",
                origin_warehouse_id=origin_wh.warehouse_id,
                transport_mode="AIR",
                distance_km=air_km,
                base_speed_kph=210.0,
                waypoints=(f"{origin_wh.city} Helipad", f"{request.zone_name} LZ"),
                exposed_roads=(),
                flood_vulnerable=False,
                landslide_vulnerable=False,
            ),
        ]

    def _evaluate_corridor(
        self,
        template: CorridorTemplate,
        request: DisasterRequest,
        weather: WeatherAlertReport,
    ) -> CorridorEvaluation:
        """Score a candidate corridor against active weather hazards and road closures."""
        origin_wh = WAREHOUSE_MAP[template.origin_warehouse_id]
        blocked_set = {road.lower() for road in weather.blocked_roads}

        intersecting_closures = [
            road
            for road in template.exposed_roads
            if road.lower() in blocked_set
            or any(b in road.lower() or road.lower() in b for b in blocked_set)
        ]

        badges: list[RouteHazardBadge] = []
        avoided_hazards: list[str] = []
        safety_score = 96

        is_blocked = False
        if intersecting_closures:
            is_blocked = True
            safety_score -= 62
            badges.append(
                RouteHazardBadge(
                    severity="BLOCKED",
                    label="ROAD CLOSURE",
                    detail=f"Blocked segments: {', '.join(intersecting_closures)}",
                )
            )
        if template.flood_vulnerable and weather.flood_depth_m >= 0.9:
            is_blocked = True
            safety_score -= 28
            badges.append(
                RouteHazardBadge(
                    severity="BLOCKED",
                    label="FLOOD SUBMERGENCE",
                    detail=f"Flood depth {weather.flood_depth_m:.2f}m exceeds ground clearance",
                )
            )
        if template.landslide_vulnerable and weather.airlift_required:
            is_blocked = True
            safety_score -= 30
            badges.append(
                RouteHazardBadge(
                    severity="BLOCKED",
                    label="LANDSLIDE HAZARD",
                    detail="Slope failure and debris render surface ghat impassable",
                )
            )

        if not is_blocked:
            if template.transport_mode == "AIR":
                if weather.wind_kph >= 120.0:
                    safety_score -= 20
                    badges.append(
                        RouteHazardBadge(
                            severity="CAUTION",
                            label="HIGH CROSSWINDS",
                            detail=f"Gusts at {weather.wind_kph:.0f} km/h along approach vector",
                        )
                    )
                else:
                    badges.append(
                        RouteHazardBadge(
                            severity="SAFE",
                            label="AIR CORRIDOR CLEAR",
                            detail="Bypasses all surface road closures and debris zones",
                        )
                    )
                avoided_hazards.extend(weather.blocked_roads)
            elif template.transport_mode == "AMPHIBIOUS":
                safety_score -= 6 if weather.flood_depth_m > 1.0 else 2
                badges.append(
                    RouteHazardBadge(
                        severity="SAFE",
                        label="FLOOD-RATED BYPASS",
                        detail="High-ground & amphibious transit avoids submerged arterials",
                    )
                )
                avoided_hazards.extend(weather.blocked_roads)
            else:
                if weather.rainfall_mm_hr >= 70.0 or weather.visibility_km < 3.0:
                    safety_score -= 18
                    badges.append(
                        RouteHazardBadge(
                            severity="CAUTION",
                            label="HEAVY RAIN DETOUR",
                            detail="Reduced visibility & wet braking; longer inland detour",
                        )
                    )
                else:
                    badges.append(
                        RouteHazardBadge(
                            severity="SAFE",
                            label="CORRIDOR CLEAR",
                            detail="No active blockages detected on route segments",
                        )
                    )
                avoided_hazards.extend(weather.blocked_roads)

        if weather.wind_kph >= 100.0 and template.transport_mode != "AIR":
            safety_score -= 5
        if weather.visibility_km < 2.0:
            safety_score -= 4

        safety_score = max(5, min(99, safety_score))
        if is_blocked:
            status = CorridorStatus.BLOCKED
        elif safety_score >= 85:
            status = CorridorStatus.CLEAR
        else:
            status = CorridorStatus.CAUTION

        distance_km = template.distance_km
        route_source = "regional_corridor_graph"
        speed_factor = 1.0
        if weather.rainfall_mm_hr > 80.0 and template.transport_mode != "AIR":
            speed_factor = 0.78
        elif weather.wind_kph > 110.0:
            speed_factor = 0.82

        eta_minutes = max(8, round((distance_km / (template.base_speed_kph * speed_factor)) * 60))

        if template.transport_mode == "ROAD" and not is_blocked:
            google_metrics = compute_google_route_metrics(
                origin_wh.coordinates, request.coordinates
            )
            if google_metrics is not None:
                distance_km, eta_minutes = google_metrics
                route_source = "google_routes_api_v2"

        maps_url = build_google_maps_directions_url(
            origin=origin_wh.coordinates,
            destination=request.coordinates,
            transport_mode=template.transport_mode,
        )

        return CorridorEvaluation(
            corridor_id=template.corridor_id,
            corridor_name=template.corridor_name,
            origin_warehouse_id=origin_wh.warehouse_id,
            origin_name=origin_wh.name,
            origin_coordinates=origin_wh.coordinates,
            transport_mode=template.transport_mode,
            distance_km=distance_km,
            eta_minutes=eta_minutes,
            safety_score=safety_score,
            status=status,
            avoided_hazards=list(dict.fromkeys(avoided_hazards)),
            hazard_badges=badges,
            waypoints=list(template.waypoints),
            google_maps_url=maps_url,
            route_source=route_source,
        )

    def evaluate_routes(
        self,
        request: DisasterRequest,
        weather: WeatherAlertReport,
        supply: SupplyAtlasReport,
    ) -> tuple[RouteNavigatorReport, AgentReasoningStep]:
        """Evaluate all candidate corridors and pick the safest rapid delivery path."""
        started_at, start_perf = self._start_timer()

        regional_templates = [
            tpl
            for tpl in CORRIDOR_TEMPLATES
            if tpl.region_code.upper() == request.region_code.upper()
        ]
        if not regional_templates:
            regional_templates = self._build_dynamic_templates(request, supply)

        evaluations = [
            self._evaluate_corridor(tpl, request, weather) for tpl in regional_templates
        ]

        # Prioritize non-blocked routes, mode alignment, high safety score, and fast ETA.
        def sort_key(c: CorridorEvaluation) -> tuple[int, int, int, int]:
            """Rank corridors by clearance, terrain match, safety score, and ETA."""
            blocked_penalty = 1 if c.status == CorridorStatus.BLOCKED else 0
            is_air_match = weather.airlift_required and c.transport_mode == "AIR"
            is_amphib_match = (
                weather.amphibious_recommended and c.transport_mode == "AMPHIBIOUS"
            )
            mode_bonus = -2 if (is_air_match or is_amphib_match) else 0
            return (blocked_penalty, mode_bonus, -c.safety_score, c.eta_minutes)

        ranked = sorted(evaluations, key=sort_key)
        selected = ranked[0]
        alternatives = ranked[1:]

        blocked_names = [
            c.corridor_name for c in evaluations if c.status == CorridorStatus.BLOCKED
        ]
        avoided = list(dict.fromkeys(weather.blocked_roads + blocked_names))

        default_summary = (
            f"Selected {selected.corridor_name} ({selected.transport_mode}) — "
            f"Safety {selected.safety_score}/100, ETA {selected.eta_minutes} min, "
            f"avoiding {len(weather.blocked_roads)} blocked road(s)."
        )
        default_trace = [
            (
                f"Evaluated {len(evaluations)} regional delivery corridor(s) toward "
                f"{request.zone_name}."
            ),
            (
                f"Rejected {len(blocked_names)} unsafe corridor(s): "
                + (", ".join(blocked_names) if blocked_names else "none")
                + "."
            ),
            (
                f"Locked {selected.corridor_name} ({selected.distance_km} km, "
                f"ETA {selected.eta_minutes} min, safety {selected.safety_score}/100)."
            ),
        ]

        summary, trace, service_used, model_used = self._enrich_with_gemini(
            system_instruction=(
                "You are Route Navigator, an emergency routing AI agent. "
                "Return JSON with keys 'summary' (1-2 concise sentences) and "
                "'reasoning_trace' (array of 3 concise routing decisions)."
            ),
            payload={
                "selected_corridor": selected.corridor_name,
                "transport_mode": selected.transport_mode,
                "eta_minutes": selected.eta_minutes,
                "safety_score": selected.safety_score,
                "avoided_blockages": avoided,
                "alternatives_count": len(alternatives),
            },
            default_summary=default_summary,
            default_trace=default_trace,
        )

        if selected.route_source == "google_routes_api_v2":
            service_used = f"Google Routes API v2 + {service_used}"
        else:
            service_used = f"Google Maps Directions + {service_used}"

        report = RouteNavigatorReport(
            selected_corridor=selected,
            alternative_corridors=alternatives,
            avoided_blockages=avoided,
            eta_minutes=selected.eta_minutes,
            safety_score=selected.safety_score,
            summary=summary,
        )

        step = self._build_step(
            started_at=started_at,
            start_perf=start_perf,
            confidence=0.95 if selected.status != CorridorStatus.BLOCKED else 0.72,
            summary=summary,
            reasoning_trace=trace,
            key_metrics={
                "selected_corridor": selected.corridor_id,
                "transport_mode": selected.transport_mode,
                "eta_minutes": selected.eta_minutes,
                "safety_score": selected.safety_score,
                "corridors_evaluated": len(evaluations),
                "blocked_corridors": len(blocked_names),
            },
            google_service_used=service_used,
            model_used=model_used,
        )
        return report, step
