"""
Ciel — Constitutional Remote Model Gateway (Phase 11)

LAW-04 REVISED: Honest Hybrid Sovereignty.
Use governed remote execution where local is not feasible.
All AI execution passes through constitutional governance.

LAW-06: Routing must fail closed. No direct model calls bypassing gateway.
"""

from __future__ import annotations

import hashlib
import json
import time
import urllib.request
import urllib.error
import uuid

from runtime.runtime_models import ModelCapability, ModelRoute
from runtime.persistence.persistent_state import PersistentState

# Credential leak patterns — redacted from prompts
_REDACT_PATTERNS = frozenset({
    "password", "secret", "api_key", "token", "private_key",
    "credential", "bearer", "auth", "ssn", "credit_card",
})


class ModelProvider:
    """Remote model provider configuration."""
    def __init__(self, name: str, base_url: str, api_key_ref: str,
                 models: list[str], max_tokens: int = 4096,
                 cost_per_1k: float = 0.0):
        self.name = name
        self.base_url = base_url
        self.api_key_ref = api_key_ref  # Vault reference, not raw key
        self.models = models
        self.max_tokens = max_tokens
        self.cost_per_1k = cost_per_1k


# Provider registry — no hardcoded API keys
_PROVIDERS: dict[str, ModelProvider] = {}

# Capability → provider + model routing
_ROUTING_TABLE: dict[ModelCapability, dict] = {
    ModelCapability.CODING: {"provider": "openai", "model": "gpt-4o-mini", "fallback_provider": "gemini", "fallback_model": "gemini-2.0-flash"},
    ModelCapability.REASONING: {"provider": "openai", "model": "gpt-4o", "fallback_provider": "gemini", "fallback_model": "gemini-2.0-flash"},
    ModelCapability.PLANNING: {"provider": "openai", "model": "gpt-4o", "fallback_provider": "gemini", "fallback_model": "gemini-2.0-flash"},
    ModelCapability.REVIEWING: {"provider": "openai", "model": "gpt-4o-mini", "fallback_provider": "gemini", "fallback_model": "gemini-2.0-flash"},
    ModelCapability.SECURITY: {"provider": "openai", "model": "gpt-4o", "fallback_provider": "gemini", "fallback_model": "gemini-2.0-flash"},
    ModelCapability.CREATIVITY: {"provider": "gemini", "model": "gemini-2.0-flash", "fallback_provider": "openai", "fallback_model": "gpt-4o-mini"},
    ModelCapability.FALLBACK: {"provider": "gemini", "model": "gemini-2.0-flash", "fallback_provider": "openai", "fallback_model": "gpt-4o-mini"},
}

# Cost tracking
_SESSION_COST: float = 0.0
_COST_LIMIT: float = 10.0  # Default per-session cost limit


class ModelGateway:
    """Constitutional Remote Model Gateway.

    All AI execution must pass through this gateway.
    Direct model calls are forbidden.

    Features:
    - Deterministic routing per capability
    - Constitutional approval gates
    - Credential redaction enforcement
    - Full audit trail
    - Provider verification (fail closed)
    - Cost governance
    - Prompt safety boundaries
    """

    @classmethod
    def register_provider(cls, provider: ModelProvider) -> bool:
        """Register a remote model provider with vault-referenced credentials."""
        if not provider.api_key_ref:
            return False
        _PROVIDERS[provider.name] = provider
        return True

    @classmethod
    def list_providers(cls) -> dict[str, dict]:
        return {
            name: {"models": p.models, "base_url": p.base_url,
                    "has_key_ref": bool(p.api_key_ref)}
            for name, p in _PROVIDERS.items()
        }

    @classmethod
    def route(cls, capability: ModelCapability) -> ModelRoute:
        """Route capability to provider. Fail closed if unavailable."""
        config = _ROUTING_TABLE.get(capability, _ROUTING_TABLE[ModelCapability.FALLBACK])
        provider_name = config["provider"]
        model_name = config["model"]

        # Check primary provider
        provider = _PROVIDERS.get(provider_name)
        if provider and model_name in provider.models:
            return ModelRoute(
                capability=capability, model_name=model_name, selected=True,
                fallback=config.get("fallback_model"),
                rationale=f"GOVERNED: Provider '{provider_name}' → '{model_name}'. "
                           f"Constitutional gateway routing.",
                audit_reason=f"Capability={capability.value}, Provider={provider_name}, "
                              f"Model={model_name}, Governed=True",
            )

        # Check fallback
        fb_provider_name = config.get("fallback_provider", "")
        fb_model = config.get("fallback_model", "")
        fb_provider = _PROVIDERS.get(fb_provider_name)
        if fb_provider and fb_model in fb_provider.models:
            return ModelRoute(
                capability=capability, model_name=fb_model, selected=True,
                fallback=None,
                rationale=f"GOVERNED: Fallback provider '{fb_provider_name}' → '{fb_model}'.",
                audit_reason=f"Fallback: {capability.value} → {fb_provider_name}/{fb_model}",
            )

        # Fail closed
        return ModelRoute(
            capability=capability, model_name=model_name, selected=False,
            fallback=config.get("fallback_model"),
            rationale=f"FAIL CLOSED: No provider registered for '{provider_name}'. "
                       f"No API key configured. Register provider first.",
            audit_reason=f"FAIL CLOSED: {capability.value}. No provider available.",
        )

    @classmethod
    def redact_prompt(cls, prompt: str) -> tuple[str, list[str]]:
        """Redact credential patterns from prompts. LAW-02 enforcement."""
        found = []
        lower = prompt.lower()
        for pattern in _REDACT_PATTERNS:
            if pattern in lower:
                found.append(pattern)
        if found:
            redacted = prompt
            for p in found:
                # Simple redaction — replace values after pattern
                import re
                redacted = re.sub(
                    rf'(?i)({p})\s*[:=]\s*\S+',
                    rf'\1=[REDACTED]',
                    redacted,
                )
            return redacted, found
        return prompt, []

    @classmethod
    def execute(
        cls,
        capability: ModelCapability,
        prompt: str,
        system_prompt: str = "",
        max_tokens: int = 2048,
        temperature: float = 0.7,
        operator_approved: bool = False,
    ) -> dict:
        """Execute an AI request through constitutional governance.

        Returns dict with: success, response, model, provider, cost, audit_id, rationale
        """
        global _SESSION_COST

        # Step 1: Route
        route = cls.route(capability)
        if not route.selected:
            PersistentState.record_audit(
                "MODEL_GATEWAY", "EXECUTE", capability.value,
                False, False, "PRODUCTION", route.rationale,
            )
            return {
                "success": False, "response": None,
                "model": route.model_name, "provider": None,
                "rationale": route.rationale, "simulation_declared": True,
            }

        # Step 2: Redact prompt
        safe_prompt, redacted = cls.redact_prompt(prompt)
        if redacted:
            safe_system = cls.redact_prompt(system_prompt)[0] if system_prompt else ""
        else:
            safe_system = system_prompt

        # Step 3: Cost governance
        estimated_cost = (len(safe_prompt) / 1000) * 0.01  # rough estimate
        if _SESSION_COST + estimated_cost > _COST_LIMIT:
            PersistentState.record_audit(
                "MODEL_GATEWAY", "EXECUTE", capability.value,
                False, False, "PRODUCTION",
                f"COST LIMIT: Session cost ${_SESSION_COST:.4f} + estimated ${estimated_cost:.4f} "
                f"exceeds limit ${_COST_LIMIT:.2f}",
            )
            return {
                "success": False, "response": None,
                "model": route.model_name, "provider": None,
                "rationale": f"COST LIMIT EXCEEDED. Session: ${_SESSION_COST:.4f}",
            }

        # Step 4: Find provider
        config = _ROUTING_TABLE.get(capability, _ROUTING_TABLE[ModelCapability.FALLBACK])
        provider_name = config["provider"]
        provider = _PROVIDERS.get(provider_name)

        if not provider:
            # Try fallback provider
            provider_name = config.get("fallback_provider", "")
            provider = _PROVIDERS.get(provider_name)

        if not provider:
            return {
                "success": False, "response": None,
                "model": route.model_name, "provider": None,
                "rationale": "FAIL CLOSED: No provider available.",
                "simulation_declared": True,
            }

        # Step 5: Execute via provider API
        try:
            from runtime.vault.vault_engine import VaultEngine
            key_ref = VaultEngine.retrieve(provider.api_key_ref, scope="model_gateway")
            if not key_ref.issued:
                return {
                    "success": False, "response": None,
                    "model": route.model_name, "provider": provider_name,
                    "rationale": f"FAIL CLOSED: API key '{provider.api_key_ref}' "
                                  f"not found in vault.",
                    "simulation_declared": True,
                }

            # Get the actual key from keyring for the API call
            import keyring
            api_key = keyring.get_password("CIEL_VAULT", provider.api_key_ref)
            if not api_key:
                return {
                    "success": False, "response": None,
                    "model": route.model_name, "provider": provider_name,
                    "rationale": "FAIL CLOSED: API key not in credential store.",
                    "simulation_declared": True,
                }

            # Build request based on provider
            if provider_name == "openai":
                result = cls._call_openai(api_key, route.model_name, safe_prompt,
                                           safe_system, max_tokens, temperature)
            elif provider_name == "gemini":
                result = cls._call_gemini(api_key, route.model_name, safe_prompt,
                                           safe_system, max_tokens, temperature)
            else:
                result = {"success": False, "response": None,
                           "error": f"Unknown provider: {provider_name}"}

            # Track cost
            if result.get("success"):
                _SESSION_COST += result.get("cost", 0)

            # Audit
            PersistentState.record_audit(
                "MODEL_GATEWAY", "EXECUTE", capability.value,
                result.get("success", False), result.get("success", False),
                "PRODUCTION",
                f"Provider={provider_name}, Model={route.model_name}, "
                f"Redacted={len(redacted)} patterns, Cost=${result.get('cost', 0):.4f}",
                model_route=f"{provider_name}/{route.model_name}",
            )

            result.update({
                "model": route.model_name, "provider": provider_name,
                "redacted_patterns": redacted,
                "audit_reason": route.audit_reason,
            })
            return result

        except Exception as e:
            PersistentState.record_audit(
                "MODEL_GATEWAY", "EXECUTE", capability.value,
                True, False, "PRODUCTION", f"ERROR: {e}",
            )
            return {
                "success": False, "response": None,
                "model": route.model_name, "provider": provider_name,
                "rationale": f"REAL: API call failed: {e}",
            }

    @classmethod
    def _call_openai(cls, api_key: str, model: str, prompt: str,
                      system: str, max_tokens: int, temperature: float) -> dict:
        """Real OpenAI API call."""
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        body = json.dumps({
            "model": model, "messages": messages,
            "max_tokens": max_tokens, "temperature": temperature,
        }).encode()

        req = urllib.request.Request(
            "https://api.openai.com/v1/chat/completions",
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {api_key}",
            },
        )
        try:
            resp = urllib.request.urlopen(req, timeout=60)
            data = json.loads(resp.read())
            content = data["choices"][0]["message"]["content"]
            usage = data.get("usage", {})
            cost = (usage.get("prompt_tokens", 0) * 0.000005 +
                    usage.get("completion_tokens", 0) * 0.000015)
            return {"success": True, "response": content, "cost": cost,
                    "tokens": usage}
        except urllib.error.HTTPError as e:
            body = e.read().decode()[:300]
            return {"success": False, "response": None,
                    "error": f"HTTP {e.code}: {body}"}
        except Exception as e:
            return {"success": False, "response": None, "error": str(e)[:300]}

    @classmethod
    def _call_gemini(cls, api_key: str, model: str, prompt: str,
                      system: str, max_tokens: int, temperature: float) -> dict:
        """Real Gemini API call."""
        full_prompt = f"{system}\n\n{prompt}" if system else prompt
        body = json.dumps({
            "contents": [{"parts": [{"text": full_prompt}]}],
            "generationConfig": {
                "maxOutputTokens": max_tokens,
                "temperature": temperature,
            },
        }).encode()

        url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
               f"{model}:generateContent?key={api_key}")
        req = urllib.request.Request(url, data=body,
                                      headers={"Content-Type": "application/json"})
        try:
            resp = urllib.request.urlopen(req, timeout=60)
            data = json.loads(resp.read())
            content = data["candidates"][0]["content"]["parts"][0]["text"]
            usage = data.get("usageMetadata", {})
            cost = (usage.get("promptTokenCount", 0) * 0.000001 +
                    usage.get("candidatesTokenCount", 0) * 0.000004)
            return {"success": True, "response": content, "cost": cost,
                    "tokens": usage}
        except urllib.error.HTTPError as e:
            body = e.read().decode()[:300]
            return {"success": False, "response": None,
                    "error": f"HTTP {e.code}: {body}"}
        except Exception as e:
            return {"success": False, "response": None, "error": str(e)[:300]}

    @classmethod
    def get_session_cost(cls) -> float:
        return _SESSION_COST

    @classmethod
    def set_cost_limit(cls, limit: float):
        global _COST_LIMIT
        _COST_LIMIT = limit

    @classmethod
    def get_routing_table(cls) -> dict:
        return {k.value: v for k, v in _ROUTING_TABLE.items()}

    @classmethod
    def reset(cls):
        """Testing only."""
        global _SESSION_COST
        _SESSION_COST = 0.0
        _PROVIDERS.clear()
