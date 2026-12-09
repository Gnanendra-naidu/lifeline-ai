"""Agent 4: Dispatch Commander — synthesizes upstream agents into autonomous dispatch."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from app.agents.base import BaseAgent
from app.models.schemas import (
    AgentReasoningStep,
    ApprovalLogEntry,
    ApprovalStatus,
    CorridorStatus,
    DisasterRequest,
    DispatchOrder,
    PriorityLevel,
    RiskSeverity,
    RouteNavigatorReport,
    SupplyAtlasReport,
    WeatherAlertReport,
)


class DispatchCommanderAgent(BaseAgent):
    """Synthesizes Weather, Supply, and Route agents into an autonomous relief order."""

    agent_id = "dispatch_commander"
    agent_name = "Dispatch Commander"
    role = "Autonomous Authorization & Action Plan"
    step_number = 4

    def issue_dispatch(
        self,
        request: DisasterRequest,
        weather: WeatherAlertReport,
        supply: SupplyAtlasReport,
        route: RouteNavigatorReport,
    ) -> tuple[DispatchOrder, AgentReasoningStep]:
        """Authorize relief dispatch, assign callsigns, and generate human action plan."""
        started_at, start_perf = self._start_timer()
        now = datetime.now(UTC)
        dispatch_id = f"DSP-{now.strftime('%H%M%S')}-{uuid4().hex[:4].upper()}"
        log_id = f"LOG-{uuid4().hex[:8].upper()}"

        if weather.risk_severity == RiskSeverity.CRITICAL or weather.airlift_required:
            priority = PriorityLevel.P0_IMMEDIATE
        elif weather.risk_severity == RiskSeverity.HIGH:
            priority = PriorityLevel.P1_URGENT
        else:
            priority = PriorityLevel.P2_STANDARD

        corridor_safe = route.selected_corridor.status != CorridorStatus.BLOCKED
        has_vehicles = len(supply.assigned_vehicles) > 0
        adequate_stock = supply.overall_fulfillment_pct >= 60.0

        if corridor_safe and has_vehicles and supply.capacity_sufficient and adequate_stock:
            approval_status = ApprovalStatus.AUTO_APPROVED
            rationale = (
                f"All autonomous safety gates passed: corridor safety {route.safety_score}/100, "
                f"{supply.overall_fulfillment_pct:.1f}% supply match, and sufficient fleet payload."
            )
        else:
            approval_status = ApprovalStatus.COMMAND_REVIEW_FLAGGED
            reasons: list[str] = []
            if not corridor_safe:
                reasons.append("selected corridor flagged BLOCKED")
            if not supply.capacity_sufficient:
                reasons.append("payload exceeds single-wave fleet capacity")
            if not adequate_stock:
                reasons.append(
                    f"supply fulfillment below 60% ({supply.overall_fulfillment_pct:.1f}%)"
                )
            if not has_vehicles:
                reasons.append("no vehicles assigned")
            rationale = "Escalated for human commander sign-off: " + "; ".join(reasons) + "."

        callsigns = [v.callsign for v in supply.assigned_vehicles]

        default_action_plan = [
            (
                f"Phase 1 (T+0 min): Authorize {dispatch_id} [{priority.value}] and activate "
                f"{', '.join(callsigns)} at {supply.primary_warehouse_name}."
            ),
            (
                f"Phase 2 (T+5 min): Load {supply.total_allocated_weight_kg:,.0f} kg across "
                f"{len(supply.allocations)} relief categories "
                f"({supply.overall_fulfillment_pct:.1f}% fulfilled)."
            ),
            (
                f"Phase 3 (T+10 min): Depart via {route.selected_corridor.corridor_name} "
                f"({route.selected_corridor.transport_mode}), bypassing "
                f"{', '.join(weather.blocked_roads) if weather.blocked_roads else 'no closures'}."
            ),
            (
                f"Phase 4 (T+{route.eta_minutes} min): Arrive at {request.zone_name} dropzone; "
                "prioritize trauma medical kits, clean water distribution, and shelter generators."
            ),
            (
                "Phase 5 (Continuous): Maintain live GPS telemetry and trigger Wave-2 "
                "replenishment if shelter demand escalates."
            ),
        ]

        default_brief = (
            f"Autonomous Dispatch {dispatch_id} ({approval_status.value}) cleared for "
            f"{request.zone_name} under {priority.value} protocol. "
            f"Fleet [{', '.join(callsigns)}] departing {supply.primary_warehouse_name} via "
            f"{route.selected_corridor.corridor_name} with ETA {route.eta_minutes} min."
        )
        default_trace = [
            (
                f"Synthesized Weather ({weather.risk_severity.value}), Supply "
                f"({supply.overall_fulfillment_pct:.1f}% matched), and Route "
                f"(Safety {route.safety_score}/100, ETA {route.eta_minutes} min)."
            ),
            f"Policy check outcome: {approval_status.value} — {rationale}",
            f"Issued 5-phase operational action plan for {len(callsigns)} assigned unit(s).",
        ]

        ai_payload = {
            "dispatch_id": dispatch_id,
            "zone": request.zone_name,
            "priority": priority.value,
            "approval_status": approval_status.value,
            "callsigns": callsigns,
            "corridor": route.selected_corridor.corridor_name,
            "eta_minutes": route.eta_minutes,
            "fulfillment_pct": supply.overall_fulfillment_pct,
            "total_weight_kg": supply.total_allocated_weight_kg,
        }
        ai_result = self.ai_service.synthesize_agent_json(
            system_instruction=(
                "You are Dispatch Commander, the final autonomous emergency dispatch AI. "
                "Return JSON with keys 'summary' (concise executive brief), "
                "'reasoning_trace' (array of 3 synthesis checks), and 'action_plan' "
                "(array of 5 phased instructions)."
            ),
            prompt_payload=ai_payload,
        )
        if ai_result:
            summary = str(ai_result.get("summary") or default_brief).strip()
            raw_trace = ai_result.get("reasoning_trace")
            trace = (
                [str(item).strip() for item in raw_trace if str(item).strip()][:5]
                if isinstance(raw_trace, list) and raw_trace
                else default_trace
            )
            raw_plan = ai_result.get("action_plan")
            cleaned_plan = (
                [str(s).strip() for s in raw_plan if str(s).strip()][:6]
                if isinstance(raw_plan, list)
                else []
            )
            action_plan = cleaned_plan if len(cleaned_plan) >= 3 else default_action_plan
            service_used = f"Gemini GenAI ({self.ai_service.model_name})"
            model_used = self.ai_service.model_name
        else:
            summary = default_brief
            trace = default_trace
            action_plan = default_action_plan
            service_used = "Deterministic Rules + Telemetry"
            model_used = "deterministic-rules-v2"

        audit_entry = ApprovalLogEntry(
            log_id=log_id,
            dispatch_id=dispatch_id,
            timestamp=now,
            zone_name=request.zone_name,
            disaster_type=request.disaster_type,
            priority_level=priority,
            approval_status=approval_status,
            selected_corridor=route.selected_corridor.corridor_name,
            eta_minutes=route.eta_minutes,
            fulfillment_pct=supply.overall_fulfillment_pct,
            assigned_callsigns=callsigns,
            rationale=rationale,
        )

        order = DispatchOrder(
            dispatch_id=dispatch_id,
            generated_at=now,
            priority_level=priority,
            approval_status=approval_status,
            approval_rationale=rationale,
            assigned_callsigns=callsigns,
            selected_corridor_name=route.selected_corridor.corridor_name,
            eta_minutes=route.eta_minutes,
            action_plan=action_plan,
            human_readable_brief=summary,
            audit_entry=audit_entry,
        )

        step = self._build_step(
            started_at=started_at,
            start_perf=start_perf,
            confidence=0.97 if approval_status == ApprovalStatus.AUTO_APPROVED else 0.86,
            summary=summary,
            reasoning_trace=trace,
            key_metrics={
                "dispatch_id": dispatch_id,
                "priority_level": priority.value,
                "approval_status": approval_status.value,
                "assigned_units": len(callsigns),
                "eta_minutes": route.eta_minutes,
            },
            google_service_used=service_used,
            model_used=model_used,
        )
        return order, step
