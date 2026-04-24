"""
Ciel — Model Router (Phase 10) — REMEDIATED

LAW-04 + LAW-06 ENFORCED: Fail closed. Never assume model availability.
Discovers real installed models via Ollama API. No blind routing.
"""

from __future__ import annotations

import json
import urllib.request
import urllib.error

from runtime.runtime_models import ModelCapability, ModelRoute

# Default model configuration (local-first)
_MODEL_CONFIG: dict[ModelCapability, dict[str, str]] = {
    ModelCapability.CODING: {"model": "codellama:13b", "fallback": "llama3:8b"},
    ModelCapability.REASONING: {"model": "llama3:70b", "fallback": "llama3:8b"},
    ModelCapability.PLANNING: {"model": "llama3:70b", "fallback": "llama3:8b"},
    ModelCapability.REVIEWING: {"model": "llama3:8b", "fallback": "codellama:7b"},
    ModelCapability.SECURITY: {"model": "llama3:70b", "fallback": "llama3:8b"},
    ModelCapability.CREATIVITY: {"model": "llama3:8b", "fallback": "llama3:8b"},
    ModelCapability.FALLBACK: {"model": "llama3:8b", "fallback": "llama3:8b"},
}

OLLAMA_API = "http://localhost:11434"


class ModelRouter:
    """Deterministic model routing. Fail closed. Real discovery."""

    @staticmethod
    def discover_models() -> list[str]:
        """Discover actually installed models via Ollama API."""
        try:
            req = urllib.request.Request(f"{OLLAMA_API}/api/tags")
            resp = urllib.request.urlopen(req, timeout=3)
            data = json.loads(resp.read())
            models = [m["name"] for m in data.get("models", [])]
            return models
        except (urllib.error.URLError, OSError, json.JSONDecodeError, KeyError):
            return []

    @staticmethod
    def route(capability: ModelCapability) -> ModelRoute:
        """Route capability to an ACTUALLY AVAILABLE model. Fail closed."""
        config = _MODEL_CONFIG.get(capability, _MODEL_CONFIG[ModelCapability.FALLBACK])
        primary = config["model"]
        fallback = config.get("fallback")

        # LAW-06: Discover real models. Never assume.
        available = ModelRouter.discover_models()

        if not available:
            # Ollama not running or no models installed
            return ModelRoute(
                capability=capability, model_name=primary, selected=False,
                fallback=fallback,
                rationale=f"FAIL CLOSED: Ollama unavailable or no models installed. "
                           f"Cannot route {capability.value}. No model selected.",
                audit_reason=f"LAW-06: No available models. Ollama API unreachable.",
            )

        # Check primary
        if primary in available:
            return ModelRoute(
                capability=capability, model_name=primary, selected=True,
                fallback=fallback,
                rationale=f"REAL: Model '{primary}' verified installed via Ollama API.",
                audit_reason=f"Deterministic: {capability.value} → {primary}. Verified.",
            )

        # Check fallback
        if fallback and fallback in available:
            return ModelRoute(
                capability=capability, model_name=fallback, selected=True,
                fallback=None,
                rationale=f"REAL: Primary '{primary}' not installed. "
                           f"Fallback '{fallback}' verified available.",
                audit_reason=f"Fallback: {capability.value} → {fallback}. Primary unavailable.",
            )

        # Nothing available for this capability
        return ModelRoute(
            capability=capability, model_name=primary, selected=False,
            fallback=fallback,
            rationale=f"FAIL CLOSED: Neither '{primary}' nor '{fallback}' installed. "
                       f"Cannot route {capability.value}.",
            audit_reason=f"LAW-06: No suitable model for {capability.value}.",
        )

    @staticmethod
    def get_config() -> dict[str, dict[str, str]]:
        return {k.value: v for k, v in _MODEL_CONFIG.items()}

    @staticmethod
    def is_local(model_name: str) -> bool:
        remote_indicators = ("gpt-", "claude-", "gemini-", "api.")
        return not any(r in model_name.lower() for r in remote_indicators)

    @staticmethod
    def validate_route(route: ModelRoute) -> tuple[bool, str]:
        if not route.selected:
            return False, f"Model not selected: {route.rationale}"
        if not ModelRouter.is_local(route.model_name):
            return False, f"Model '{route.model_name}' is remote. LAW-04: Local-first."
        if not route.audit_reason:
            return False, "Route missing audit reason. LAW-06."
        return True, "Route valid."
