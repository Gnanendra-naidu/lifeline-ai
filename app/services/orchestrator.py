"""Swarm orchestrator coordinating the 4 modular LifeLine AI agents."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from uuid import uuid4

from app.agents.dispatch_commander import DispatchCommanderAgent
from app.agents.route_navigator import RouteNavigatorAgent
from app.agents.supply_atlas import SupplyAtlasAgent
from app.agents.weather_sentinel import WeatherSentinelAgent
from app.data.logistics_catalog import get_initial_fleet
from app.db.supabase_client import ReliefDispatchRepository, dispatch_repository
from app.models.schemas import (
    ApprovalLogEntry,
    DisasterRequest,
    SwarmRunResponse,
    VehicleTelemetry,
)
from app.services.google_ai import GoogleAIService


class SwarmOrchestrator:
    """Coordinates Weather Sentinel -> Supply Atlas -> Route Navigator -> Dispatch Commander."""

    def __init__(
        self,
        ai_service: GoogleAIService | None = None,
        repository: ReliefDispatchRepository | None = None,
    ) -> None:
        """Initialize the four disaster relief agents, repository, and session state."""
        self.ai_service = ai_service or GoogleAIService()
        self.repository = repository or dispatch_repository
        self.weather_agent = WeatherSentinelAgent(self.ai_service)
        self.supply_agent = SupplyAtlasAgent(self.ai_service)
        self.route_agent = RouteNavigatorAgent(self.ai_service)
        self.commander_agent = DispatchCommanderAgent(self.ai_service)
        self._approval_log: list[ApprovalLogEntry] = []
        self._latest_fleet: list[VehicleTelemetry] = get_initial_fleet()

    @property
    def approval_log(self) -> list[ApprovalLogEntry]:
        """Return recent autonomous dispatch approval audit entries (newest first)."""
        return list(self._approval_log)

    @property
    def latest_fleet(self) -> list[VehicleTelemetry]:
        """Return current snapshot of fleet telemetry."""
        return list(self._latest_fleet)

    def run_swarm(self, request: DisasterRequest) -> SwarmRunResponse:
        """Execute all 4 agents sequentially and return the synthesized dispatch response."""
        weather_report, weather_step = self.weather_agent.analyze(request)
        supply_report, fleet, supply_step = self.supply_agent.allocate(
            request, weather_report
        )
        route_report, route_step = self.route_agent.evaluate_routes(
            request, weather_report, supply_report
        )
        dispatch_order, commander_step = self.commander_agent.issue_dispatch(
            request, weather_report, supply_report, route_report
        )

        self._latest_fleet = fleet
        self._approval_log.insert(0, dispatch_order.audit_entry)
        self._approval_log = self._approval_log[:25]

        google_status = self.ai_service.get_status()
        response = SwarmRunResponse(
            run_id=f"RUN-{uuid4().hex[:8].upper()}",
            executed_at=datetime.now(UTC),
            execution_mode=google_status.active_mode,
            request=request,
            weather_report=weather_report,
            supply_report=supply_report,
            route_report=route_report,
            dispatch_order=dispatch_order,
            reasoning_steps=[weather_step, supply_step, route_step, commander_step],
            fleet_telemetry=fleet,
            approval_log=self.approval_log,
            google_services=google_status,
        )
        self.repository.save_dispatch(response)
        return response

    async def stream_swarm(self, request: DisasterRequest) -> AsyncIterator[str]:
        """Yield Server-Sent Events (SSE) as each agent completes in real time."""

        def format_sse(event_name: str, payload: dict[str, object]) -> str:
            """Serialize an event name and JSON payload into SSE wire format."""
            return f"event: {event_name}\ndata: {json.dumps(payload, default=str)}\n\n"

        yield format_sse(
            "agent_started",
            {"agent_id": "weather_sentinel", "step_number": 1, "agent_name": "Weather Sentinel"},
        )
        await asyncio.sleep(0.05)
        weather_report, weather_step = self.weather_agent.analyze(request)
        yield format_sse(
            "agent_completed",
            {
                "agent_id": "weather_sentinel",
                "step": weather_step.model_dump(mode="json"),
                "weather_report": weather_report.model_dump(mode="json"),
            },
        )

        yield format_sse(
            "agent_started",
            {"agent_id": "supply_atlas", "step_number": 2, "agent_name": "Supply Atlas"},
        )
        await asyncio.sleep(0.05)
        supply_report, fleet, supply_step = self.supply_agent.allocate(
            request, weather_report
        )
        yield format_sse(
            "agent_completed",
            {
                "agent_id": "supply_atlas",
                "step": supply_step.model_dump(mode="json"),
                "supply_report": supply_report.model_dump(mode="json"),
                "fleet_telemetry": [v.model_dump(mode="json") for v in fleet],
            },
        )

        yield format_sse(
            "agent_started",
            {"agent_id": "route_navigator", "step_number": 3, "agent_name": "Route Navigator"},
        )
        await asyncio.sleep(0.05)
        route_report, route_step = self.route_agent.evaluate_routes(
            request, weather_report, supply_report
        )
        yield format_sse(
            "agent_completed",
            {
                "agent_id": "route_navigator",
                "step": route_step.model_dump(mode="json"),
                "route_report": route_report.model_dump(mode="json"),
            },
        )

        yield format_sse(
            "agent_started",
            {
                "agent_id": "dispatch_commander",
                "step_number": 4,
                "agent_name": "Dispatch Commander",
            },
        )
        await asyncio.sleep(0.05)
        dispatch_order, commander_step = self.commander_agent.issue_dispatch(
            request, weather_report, supply_report, route_report
        )

        self._latest_fleet = fleet
        self._approval_log.insert(0, dispatch_order.audit_entry)
        self._approval_log = self._approval_log[:25]
        google_status = self.ai_service.get_status()

        final_response = SwarmRunResponse(
            run_id=f"RUN-{uuid4().hex[:8].upper()}",
            executed_at=datetime.now(UTC),
            execution_mode=google_status.active_mode,
            request=request,
            weather_report=weather_report,
            supply_report=supply_report,
            route_report=route_report,
            dispatch_order=dispatch_order,
            reasoning_steps=[weather_step, supply_step, route_step, commander_step],
            fleet_telemetry=fleet,
            approval_log=self.approval_log,
            google_services=google_status,
        )
        self.repository.save_dispatch(final_response)
        yield format_sse(
            "agent_completed",
            {
                "agent_id": "dispatch_commander",
                "step": commander_step.model_dump(mode="json"),
                "dispatch_order": dispatch_order.model_dump(mode="json"),
            },
        )
        yield format_sse("swarm_completed", final_response.model_dump(mode="json"))
