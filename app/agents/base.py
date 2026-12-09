"""Shared base agent utilities for timing, reasoning trace construction, and Gemini hooks."""

from __future__ import annotations

from datetime import UTC, datetime
from time import perf_counter
from typing import Any

from app.models.schemas import AgentReasoningStep
from app.services.google_ai import GoogleAIService


class BaseAgent:
    """Base class for LifeLine AI modular autonomous agents."""

    agent_id: str = "base_agent"
    agent_name: str = "Base Agent"
    role: str = "Autonomous Agent"
    step_number: int = 1

    def __init__(self, ai_service: GoogleAIService | None = None) -> None:
        """Initialize the agent with an optional GoogleAIService instance."""
        self.ai_service = ai_service or GoogleAIService()

    def _start_timer(self) -> tuple[datetime, float]:
        """Capture UTC start timestamp and monotonic performance counter."""
        return datetime.now(UTC), perf_counter()

    def _enrich_with_gemini(
        self,
        system_instruction: str,
        payload: dict[str, Any],
        default_summary: str,
        default_trace: list[str],
    ) -> tuple[str, list[str], str, str]:
        """Attempt Gemini structured enrichment; fall back deterministically if unavailable."""
        ai_result = self.ai_service.synthesize_agent_json(system_instruction, payload)
        if ai_result:
            summary = str(ai_result.get("summary") or default_summary).strip()
            raw_trace = ai_result.get("reasoning_trace")
            trace = (
                [str(item) for item in raw_trace if str(item).strip()][:5]
                if isinstance(raw_trace, list) and raw_trace
                else default_trace
            )
            return (
                summary,
                trace,
                f"Gemini GenAI ({self.ai_service.model_name})",
                self.ai_service.model_name,
            )
        return (
            default_summary,
            default_trace,
            "Deterministic Rules + Telemetry",
            "deterministic-rules-v2",
        )

    def _build_step(
        self,
        started_at: datetime,
        start_perf: float,
        confidence: float,
        summary: str,
        reasoning_trace: list[str],
        key_metrics: dict[str, Any],
        google_service_used: str,
        model_used: str,
    ) -> AgentReasoningStep:
        """Package execution timing, trace, and metrics into an AgentReasoningStep."""
        completed_at = datetime.now(UTC)
        duration_ms = max(1, int((perf_counter() - start_perf) * 1000))
        return AgentReasoningStep(
            agent_id=self.agent_id,
            agent_name=self.agent_name,
            role=self.role,
            step_number=self.step_number,
            status="COMPLETE",
            started_at=started_at,
            completed_at=completed_at,
            duration_ms=duration_ms,
            confidence=round(min(max(confidence, 0.0), 1.0), 2),
            summary=summary,
            reasoning_trace=reasoning_trace,
            key_metrics=key_metrics,
            google_service_used=google_service_used,
            model_used=model_used,
        )
