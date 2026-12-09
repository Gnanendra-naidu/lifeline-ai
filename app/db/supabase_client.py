"""Supabase persistence client with automatic in-memory fallback for offline/test runs."""

from __future__ import annotations

import os
from datetime import UTC, datetime
from threading import Lock
from typing import Any

from app.data.scenarios import get_preset_by_id
from app.models.schemas import SwarmRunResponse

try:
    from supabase import Client, create_client

    SUPABASE_SDK_AVAILABLE = True
except ImportError:  # pragma: no cover - optional if package unavailable
    Client = Any  # type: ignore[misc, assignment]
    create_client = None  # type: ignore[assignment]
    SUPABASE_SDK_AVAILABLE = False

TABLE_NAME = "relief_dispatches"


def init_supabase_client() -> Client | None:
    """Initialize a Supabase client from SUPABASE_URL and SUPABASE_KEY env vars."""
    url = (os.environ.get("SUPABASE_URL") or "").strip()
    key = (os.environ.get("SUPABASE_KEY") or "").strip()
    if not (SUPABASE_SDK_AVAILABLE and create_client and url and key):
        return None
    try:
        return create_client(url, key)
    except Exception:
        return None


def build_dispatch_record(run_response: SwarmRunResponse) -> dict[str, Any]:
    """Serialize a SwarmRunResponse into the relief_dispatches table schema."""
    req = run_response.request
    preset = get_preset_by_id(req.scenario_id) if req.scenario_id else None
    scenario_name = (
        preset.title
        if preset is not None
        else f"Custom {req.disaster_type.value.replace('_', ' ').title()} - {req.zone_name}"
    )
    created_at = run_response.dispatch_order.generated_at or datetime.now(UTC)
    return {
        "dispatch_id": run_response.dispatch_order.dispatch_id,
        "scenario_name": scenario_name,
        "location": req.zone_name,
        "severity": run_response.weather_report.risk_severity.value,
        "weather_report": run_response.weather_report.model_dump(mode="json"),
        "supply_allocation": run_response.supply_report.model_dump(mode="json"),
        "safe_route": run_response.route_report.model_dump(mode="json"),
        "dispatch_order": run_response.dispatch_order.model_dump(mode="json"),
        "created_at": created_at.isoformat(),
    }


class ReliefDispatchRepository:
    """Persists autonomous relief dispatches to Supabase or an in-memory fallback."""

    def __init__(self, client: Client | None = None) -> None:
        """Create repository with an explicit or env-configured Supabase client."""
        self._client = client if client is not None else init_supabase_client()
        self._fallback_records: list[dict[str, Any]] = []
        self._lock = Lock()

    @property
    def is_supabase_active(self) -> bool:
        """Return True when backed by a live Supabase client."""
        return self._client is not None

    @property
    def storage_mode(self) -> str:
        """Return active storage backend identifier."""
        return "supabase" if self.is_supabase_active else "in_memory_fallback"

    def save_dispatch(self, run_response: SwarmRunResponse) -> dict[str, Any]:
        """Insert a generated relief dispatch into relief_dispatches (or fallback)."""
        record = build_dispatch_record(run_response)
        if self._client is not None:
            try:
                result = self._client.table(TABLE_NAME).insert(record).execute()
                rows = getattr(result, "data", None)
                if isinstance(rows, list) and rows:
                    return dict(rows[0])
                return record
            except Exception:
                # Fall back to in-memory storage if Supabase network/table fails.
                pass

        with self._lock:
            self._fallback_records.insert(0, record)
            self._fallback_records = self._fallback_records[:100]
        return record

    def list_recent_dispatches(self, limit: int = 10) -> list[dict[str, Any]]:
        """Fetch up to `limit` most recent dispatches ordered by created_at descending."""
        bounded_limit = max(1, min(limit, 50))
        if self._client is not None:
            try:
                result = (
                    self._client.table(TABLE_NAME)
                    .select("*")
                    .order("created_at", desc=True)
                    .limit(bounded_limit)
                    .execute()
                )
                rows = getattr(result, "data", None)
                if isinstance(rows, list):
                    return [dict(row) for row in rows]
            except Exception:
                pass

        with self._lock:
            sorted_rows = sorted(
                self._fallback_records,
                key=lambda item: str(item.get("created_at", "")),
                reverse=True,
            )
            return [dict(row) for row in sorted_rows[:bounded_limit]]

    def clear_fallback(self) -> None:
        """Clear in-memory fallback records (primarily for deterministic testing)."""
        with self._lock:
            self._fallback_records.clear()


supabase_client = init_supabase_client()
dispatch_repository = ReliefDispatchRepository(client=supabase_client)
