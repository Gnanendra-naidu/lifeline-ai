"""Google Gemini GenAI service integration with safe deterministic fallback."""

from __future__ import annotations

import json
import os
from typing import Any

from app.models.schemas import GoogleServicesStatus

try:
    from google import genai
    from google.genai import types as genai_types

    GENAI_AVAILABLE = True
except ImportError:  # pragma: no cover - optional at runtime if uninstalled
    genai = None  # type: ignore[assignment]
    genai_types = None  # type: ignore[assignment]
    GENAI_AVAILABLE = False

DEFAULT_GEMINI_MODEL = os.getenv("LIFELINE_GEMINI_MODEL", "gemini-2.5-flash")


class GoogleAIService:
    """Wrapper around the official Google GenAI SDK (`google-genai`)."""

    def __init__(self, model_name: str = DEFAULT_GEMINI_MODEL) -> None:
        """Configure the Gemini client if SDK and API key are available."""
        self.model_name = model_name
        self._api_key = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        self._client = (
            genai.Client(api_key=self._api_key)
            if (GENAI_AVAILABLE and self._api_key)
            else None
        )

    @property
    def is_configured(self) -> bool:
        """Return True when the GenAI SDK is installed and an API key is present."""
        return self._client is not None

    def get_status(self) -> GoogleServicesStatus:
        """Return diagnostic status of all Google Services integrations."""
        maps_key_present = bool(os.getenv("GOOGLE_MAPS_API_KEY"))
        mode = "gemini_hybrid" if self.is_configured else "deterministic_fallback"
        return GoogleServicesStatus(
            gemini_sdk_installed=GENAI_AVAILABLE,
            gemini_api_configured=self.is_configured,
            gemini_model=self.model_name,
            google_maps_routes_configured=maps_key_present,
            google_maps_deep_links_enabled=True,
            active_mode=mode,
        )

    def synthesize_agent_json(
        self,
        system_instruction: str,
        prompt_payload: dict[str, Any],
    ) -> dict[str, Any] | None:
        """Request structured JSON reasoning from Gemini, or return None on fallback.

        Deterministic safety and inventory calculations remain authoritative; Gemini
        enriches tactical reasoning traces, risk synthesis, and commander briefs.
        """
        if not self._client or genai_types is None:
            return None

        try:
            prompt_text = json.dumps(prompt_payload, default=str)
            response = self._client.models.generate_content(
                model=self.model_name,
                contents=prompt_text,
                config=genai_types.GenerateContentConfig(
                    system_instruction=system_instruction,
                    response_mime_type="application/json",
                    temperature=0.2,
                    max_output_tokens=600,
                ),
            )
            raw_text = (response.text or "").strip()
            if not raw_text:
                return None
            parsed = json.loads(raw_text)
            return parsed if isinstance(parsed, dict) else None
        except Exception:
            # Graceful degradation guarantees zero interruption during live disasters.
            return None
