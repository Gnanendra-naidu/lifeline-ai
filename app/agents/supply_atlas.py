"""Agent 2: Supply Atlas — warehouse inventory matching & vehicle capacity allocation."""

from __future__ import annotations

from copy import deepcopy

from app.agents.base import BaseAgent
from app.data.logistics_catalog import (
    SUPPLY_SPECS,
    WAREHOUSES,
    WarehouseRecord,
    get_initial_fleet,
)
from app.models.schemas import (
    AgentReasoningStep,
    DisasterRequest,
    SupplyAllocationItem,
    SupplyAtlasReport,
    SupplyStatus,
    VehicleStatus,
    VehicleTelemetry,
    VehicleType,
    WeatherAlertReport,
)
from app.services.google_maps import haversine_km


class SupplyAtlasAgent(BaseAgent):
    """Matches emergency requests against regional warehouse stock and fleet capacity."""

    agent_id = "supply_atlas"
    agent_name = "Supply Atlas"
    role = "Inventory & Fleet Allocation"
    step_number = 2

    def _rank_warehouses(
        self,
        request: DisasterRequest,
        weather: WeatherAlertReport,
        fleet: list[VehicleTelemetry],
    ) -> list[tuple[float, WarehouseRecord]]:
        """Sort regional warehouses by operational suitability and distance."""
        air_capable_hubs = {
            v.warehouse_id
            for v in fleet
            if v.vehicle_type in {VehicleType.RESCUE_HELICOPTER, VehicleType.DRONE_CARGO}
        }
        amphib_hubs = {
            v.warehouse_id
            for v in fleet
            if v.vehicle_type == VehicleType.AMPHIBIOUS_TRUCK
        }

        ranked: list[tuple[float, float, WarehouseRecord]] = []
        for wh in WAREHOUSES:
            dist = haversine_km(wh.coordinates, request.coordinates)
            score = dist
            if weather.airlift_required and wh.warehouse_id not in air_capable_hubs:
                score += 250.0
            elif weather.amphibious_recommended and wh.warehouse_id in amphib_hubs:
                score -= 25.0
            ranked.append((score, dist, wh))

        ranked.sort(key=lambda item: item[0])
        return [(dist, wh) for _, dist, wh in ranked]

    def _select_vehicles(
        self,
        fleet: list[VehicleTelemetry],
        preferred_hub_ids: list[str],
        total_weight_kg: float,
        weather: WeatherAlertReport,
        zone_name: str,
    ) -> list[VehicleTelemetry]:
        """Assign vehicles matching weather constraints and total cargo payload."""
        if weather.airlift_required:
            type_priority = {
                VehicleType.RESCUE_HELICOPTER: 0,
                VehicleType.DRONE_CARGO: 1,
                VehicleType.HEAVY_CARGO_4X4: 2,
                VehicleType.AMPHIBIOUS_TRUCK: 3,
            }
        elif weather.amphibious_recommended:
            type_priority = {
                VehicleType.AMPHIBIOUS_TRUCK: 0,
                VehicleType.RESCUE_HELICOPTER: 1,
                VehicleType.DRONE_CARGO: 2,
                VehicleType.HEAVY_CARGO_4X4: 3,
            }
        else:
            type_priority = {
                VehicleType.HEAVY_CARGO_4X4: 0,
                VehicleType.AMPHIBIOUS_TRUCK: 1,
                VehicleType.RESCUE_HELICOPTER: 2,
                VehicleType.DRONE_CARGO: 3,
            }

        hub_rank = {hub_id: idx for idx, hub_id in enumerate(preferred_hub_ids)}
        candidates = sorted(
            fleet,
            key=lambda v: (
                hub_rank.get(v.warehouse_id, 99),
                type_priority[v.vehicle_type],
                -v.capacity_kg,
            ),
        )

        # In airlift emergencies, avoid sending ground-only trucks through severed roads
        # unless no aerial assets remain.
        if weather.airlift_required:
            air_assets = [
                v
                for v in candidates
                if v.vehicle_type in {VehicleType.RESCUE_HELICOPTER, VehicleType.DRONE_CARGO}
            ]
            if air_assets:
                candidates = air_assets

        assigned: list[VehicleTelemetry] = []
        remaining_kg = total_weight_kg
        for vehicle in candidates:
            if remaining_kg <= 0 and assigned:
                break
            load = min(vehicle.capacity_kg, max(remaining_kg, 0.0))
            if load <= 0 and assigned:
                continue
            vehicle.assigned_load_kg = round(load, 1)
            vehicle.utilization_pct = round((load / vehicle.capacity_kg) * 100.0, 1)
            vehicle.status = (
                VehicleStatus.AIRBORNE
                if vehicle.vehicle_type
                in {VehicleType.RESCUE_HELICOPTER, VehicleType.DRONE_CARGO}
                else VehicleStatus.DISPATCHED
            )
            vehicle.assigned_mission = f"Relief Wave -> {zone_name}"
            assigned.append(vehicle)
            remaining_kg = round(max(0.0, remaining_kg - load), 1)

        return assigned

    def allocate(
        self,
        request: DisasterRequest,
        weather: WeatherAlertReport,
    ) -> tuple[SupplyAtlasReport, list[VehicleTelemetry], AgentReasoningStep]:
        """Match supply demand against regional stock and assign capable vehicles."""
        started_at, start_perf = self._start_timer()

        fleet = get_initial_fleet()
        ranked_warehouses = self._rank_warehouses(request, weather, fleet)
        primary_dist, primary_wh = ranked_warehouses[0]
        warehouse_pool = [deepcopy(wh.inventory) for _, wh in ranked_warehouses]

        demand_map = {
            "medical_kits": request.supplies.medical_kits,
            "clean_water_liters": request.supplies.clean_water_liters,
            "food_rations": request.supplies.food_rations,
            "generators": request.supplies.generators,
        }

        allocations: list[SupplyAllocationItem] = []
        selected_hub_ids: list[str] = []
        total_requested_weight = 0.0
        total_allocated_weight = 0.0
        total_requested_units = 0
        total_allocated_units = 0

        for item_type, requested_qty in demand_map.items():
            if requested_qty <= 0:
                continue
            spec = SUPPLY_SPECS[item_type]
            total_requested_units += requested_qty
            total_requested_weight += requested_qty * spec.unit_weight_kg

            allocated_qty = 0
            source_wh = primary_wh
            # First try primary hub; spill over to secondary hub if needed
            for idx, (_, wh) in enumerate(ranked_warehouses):
                available = warehouse_pool[idx].get(item_type, 0)
                if available <= 0:
                    continue
                take = min(requested_qty - allocated_qty, available)
                if take > 0:
                    if allocated_qty == 0:
                        source_wh = wh
                    warehouse_pool[idx][item_type] -= take
                    allocated_qty += take
                    if wh.warehouse_id not in selected_hub_ids:
                        selected_hub_ids.append(wh.warehouse_id)
                if allocated_qty >= requested_qty:
                    break

            shortfall = max(0, requested_qty - allocated_qty)
            fulfillment_pct = round((allocated_qty / requested_qty) * 100.0, 1)
            item_weight = round(allocated_qty * spec.unit_weight_kg, 1)
            total_allocated_units += allocated_qty
            total_allocated_weight += item_weight

            if allocated_qty >= requested_qty:
                status = SupplyStatus.FULL
            elif allocated_qty > 0:
                status = SupplyStatus.PARTIAL
            else:
                status = SupplyStatus.SHORTFALL

            allocations.append(
                SupplyAllocationItem(
                    item_type=item_type,
                    label=spec.label,
                    unit=spec.unit,
                    requested_qty=requested_qty,
                    allocated_qty=allocated_qty,
                    shortfall_qty=shortfall,
                    fulfillment_pct=fulfillment_pct,
                    warehouse_id=source_wh.warehouse_id,
                    warehouse_name=source_wh.name,
                    unit_weight_kg=spec.unit_weight_kg,
                    total_weight_kg=item_weight,
                    status=status,
                )
            )

        if not selected_hub_ids:
            selected_hub_ids = [primary_wh.warehouse_id]

        assigned_vehicles = self._select_vehicles(
            fleet=fleet,
            preferred_hub_ids=selected_hub_ids,
            total_weight_kg=total_allocated_weight,
            weather=weather,
            zone_name=request.zone_name,
        )

        total_assigned_capacity = sum(v.capacity_kg for v in assigned_vehicles)
        capacity_sufficient = total_assigned_capacity >= total_allocated_weight
        overall_fulfillment = (
            round((total_allocated_units / total_requested_units) * 100.0, 1)
            if total_requested_units > 0
            else 100.0
        )

        default_summary = (
            f"Matched {overall_fulfillment}% of requested relief payload "
            f"({total_allocated_weight:,.0f} kg) from {primary_wh.name} "
            f"({primary_dist:.1f} km away) across {len(assigned_vehicles)} vehicle(s)."
        )
        default_trace = [
            (
                f"Ranked {len(ranked_warehouses)} regional hubs; selected primary hub "
                f"{primary_wh.name} ({primary_dist:.1f} km from disaster epicenter)."
            ),
            (
                f"Allocated {len(allocations)} supply lines totaling "
                f"{total_allocated_weight:,.1f} kg ({overall_fulfillment}% unit fulfillment)."
            ),
            (
                "Assigned fleet: "
                + ", ".join(
                    f"{v.callsign} ({v.vehicle_type.value}, "
                    f"{v.assigned_load_kg:,.0f}/{v.capacity_kg:,.0f} kg)"
                    for v in assigned_vehicles
                )
                + "."
            ),
        ]

        summary, trace, service_used, model_used = self._enrich_with_gemini(
            system_instruction=(
                "You are Supply Atlas, a humanitarian logistics AI agent. "
                "Return JSON with keys 'summary' (1-2 concise sentences) and "
                "'reasoning_trace' (array of 3 concise allocation insights)."
            ),
            payload={
                "primary_warehouse": primary_wh.name,
                "overall_fulfillment_pct": overall_fulfillment,
                "total_weight_kg": round(total_allocated_weight, 1),
                "capacity_sufficient": capacity_sufficient,
                "vehicles": [
                    {
                        "callsign": v.callsign,
                        "type": v.vehicle_type.value,
                        "load_kg": v.assigned_load_kg,
                        "capacity_kg": v.capacity_kg,
                    }
                    for v in assigned_vehicles
                ],
            },
            default_summary=default_summary,
            default_trace=default_trace,
        )

        report = SupplyAtlasReport(
            selected_hub_ids=selected_hub_ids,
            primary_warehouse_id=primary_wh.warehouse_id,
            primary_warehouse_name=primary_wh.name,
            primary_warehouse_coordinates=primary_wh.coordinates,
            allocations=allocations,
            assigned_vehicles=assigned_vehicles,
            total_requested_weight_kg=round(total_requested_weight, 1),
            total_allocated_weight_kg=round(total_allocated_weight, 1),
            overall_fulfillment_pct=overall_fulfillment,
            capacity_sufficient=capacity_sufficient,
            summary=summary,
        )

        step = self._build_step(
            started_at=started_at,
            start_perf=start_perf,
            confidence=0.95 if capacity_sufficient else 0.84,
            summary=summary,
            reasoning_trace=trace,
            key_metrics={
                "primary_warehouse": primary_wh.warehouse_id,
                "allocated_weight_kg": report.total_allocated_weight_kg,
                "overall_fulfillment_pct": overall_fulfillment,
                "vehicles_assigned": len(assigned_vehicles),
                "capacity_sufficient": capacity_sufficient,
            },
            google_service_used=service_used,
            model_used=model_used,
        )
        return report, fleet, step
