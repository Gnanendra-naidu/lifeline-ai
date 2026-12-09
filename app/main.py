"""FastAPI entrypoint for LifeLine AI autonomous disaster relief swarm."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from app.data.logistics_catalog import WAREHOUSES
from app.data.scenarios import PRESET_SCENARIOS, get_preset_by_id
from app.db.supabase_client import dispatch_repository
from app.models.schemas import DisasterRequest, PresetScenario, SwarmRunResponse
from app.services.orchestrator import SwarmOrchestrator

STATIC_DIR = Path(__file__).resolve().parent / "static"

app = FastAPI(
    title="LifeLine AI — Autonomous Disaster Relief Swarm",
    version="0.2.0",
    description=(
        "Multi-agent emergency response orchestration powered by Weather Sentinel, "
        "Supply Atlas, Route Navigator, and Dispatch Commander."
    ),
)

orchestrator = SwarmOrchestrator(repository=dispatch_repository)


@app.middleware("http")
async def add_security_headers(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Attach standard defensive HTTP headers to every response."""
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://lifeline-ai-eta-five.vercel.app",
        "http://localhost:8000",
        "*",
    ],
    allow_methods=["*"],
    allow_headers=["*"],
)


if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def serve_dashboard() -> FileResponse:
    """Serve the LifeLine AI Emergency Operations Center dashboard."""
    index_path = Path(__file__).resolve().parent / "static" / "index.html"
    if not index_path.exists():
        fallback_path = Path("app/static/index.html")
        if fallback_path.exists():
            return FileResponse(str(fallback_path))
        raise HTTPException(status_code=404, detail="Dashboard UI not found.")
    return FileResponse(str(index_path))


@app.get("/favicon.ico", include_in_schema=False)
def favicon() -> Response:
    """Serve empty 204 favicon response to avoid browser 404 console errors."""
    return Response(status_code=204)


@app.get("/api/health")
def health_check() -> dict[str, Any]:
    """Return service health, Google Services diagnostics, and database storage mode."""
    return {
        "status": "ok",
        "service": "lifeline-ai",
        "database_mode": dispatch_repository.storage_mode,
        "google_services": orchestrator.ai_service.get_status().model_dump(mode="json"),
    }


@app.get("/api/presets", response_model=list[PresetScenario])
def list_presets() -> list[PresetScenario]:
    """Return realistic one-click disaster preset scenarios."""
    return PRESET_SCENARIOS


@app.get("/api/telemetry")
def get_telemetry() -> dict[str, Any]:
    """Return live fleet telemetry, regional warehouse stocks, and dispatch log."""
    return {
        "fleet_telemetry": [v.model_dump(mode="json") for v in orchestrator.latest_fleet],
        "warehouses": [
            {
                "warehouse_id": wh.warehouse_id,
                "name": wh.name,
                "city": wh.city,
                "coordinates": wh.coordinates.model_dump(mode="json"),
                "inventory": wh.inventory,
            }
            for wh in WAREHOUSES
        ],
        "approval_log": [e.model_dump(mode="json") for e in orchestrator.approval_log],
        "google_services": orchestrator.ai_service.get_status().model_dump(mode="json"),
    }


@app.get("/api/dispatches")
def list_recent_dispatches(limit: int = 10) -> dict[str, Any]:
    """Fetch the 10 most recent autonomous dispatches ordered by created_at descending."""
    dispatches = dispatch_repository.list_recent_dispatches(limit=limit)
    return {
        "storage_mode": dispatch_repository.storage_mode,
        "count": len(dispatches),
        "dispatches": dispatches,
    }


@app.post("/api/dispatch", response_model=SwarmRunResponse)
def run_dispatch(request: DisasterRequest) -> SwarmRunResponse:
    """Execute the 4-agent autonomous disaster relief swarm synchronously."""
    return orchestrator.run_swarm(request)


@app.post("/api/dispatch/preset/{scenario_id}", response_model=SwarmRunResponse)
def run_preset_dispatch(scenario_id: str) -> SwarmRunResponse:
    """Execute the full swarm for one of the realistic preset scenarios."""
    preset = get_preset_by_id(scenario_id)
    if preset is None:
        raise HTTPException(status_code=404, detail=f"Unknown preset '{scenario_id}'.")
    return orchestrator.run_swarm(preset.request)


@app.post("/api/dispatch/stream")
async def stream_dispatch(request: DisasterRequest) -> StreamingResponse:
    """Stream step-by-step agent reasoning events over Server-Sent Events (SSE)."""
    return StreamingResponse(
        orchestrator.stream_swarm(request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
