"""
Ciel — Vault Connector (Phase 8)

LAW-04: Credentials must never touch general memory.
Vault never returns raw unrestricted credential access.
Only scoped temporary execution tokens.
"""

from __future__ import annotations

from connectors.connector_models import (
    ConnectorAction, ConnectorExecutionResult, ConnectorRequest, ConnectorType,
)

# Credential leak detection patterns
_CREDENTIAL_PATTERNS: frozenset[str] = frozenset({
    "password", "secret", "api_key", "token", "private_key",
    "access_key", "credential", "auth",
})


class VaultConnector:
    """Constitutional credential management.

    LAW-04: Credentials never touch general memory, logs, audit trails,
    prompts, agent context, or debug output.
    Only scoped temporary tokens returned.
    """

    @staticmethod
    def execute(request: ConnectorRequest) -> ConnectorExecutionResult:
        if request.connector_type != ConnectorType.VAULT:
            return ConnectorExecutionResult(
                executed=False, connector_type=ConnectorType.VAULT,
                action=request.action, success=False,
                error="Wrong connector type.", rationale="Type mismatch.",
            )

        if request.action == ConnectorAction.RETRIEVE_SCOPED_TOKEN:
            return _retrieve_token(request)

        if request.action == ConnectorAction.STORE_SECRET:
            return _store_secret(request)

        return ConnectorExecutionResult(
            executed=False, connector_type=ConnectorType.VAULT,
            action=request.action, success=False,
            error=f"Unknown action: {request.action.value}",
            rationale="Unrecognized vault action.",
        )

    @staticmethod
    def check_credential_leak(data: dict | str) -> bool:
        """Check if data contains credential patterns. LAW-04 enforcement."""
        text = str(data).lower()
        return any(p in text for p in _CREDENTIAL_PATTERNS)


def _retrieve_token(request: ConnectorRequest) -> ConnectorExecutionResult:
    scope = request.params.get("scope", "")
    ttl = request.params.get("ttl_seconds", 300)

    if not scope:
        return ConnectorExecutionResult(
            executed=False, connector_type=ConnectorType.VAULT,
            action=ConnectorAction.RETRIEVE_SCOPED_TOKEN, success=False,
            error="Token retrieval without scope. Refused.",
            rationale="LAW: Vault never returns raw unrestricted access. Scope required.",
        )

    # Never return actual credentials — only token reference
    return ConnectorExecutionResult(
        executed=True, connector_type=ConnectorType.VAULT,
        action=ConnectorAction.RETRIEVE_SCOPED_TOKEN, success=True,
        post_state={
            "token_ref": f"tok_{scope[:8]}",  # Reference only, not credential
            "scope": scope,
            "ttl_seconds": ttl,
            "expires": True,
        },
        rationale=f"Scoped token issued for scope '{scope}', TTL={ttl}s. Reference only.",
    )


def _store_secret(request: ConnectorRequest) -> ConnectorExecutionResult:
    if not request.operator_approved:
        return ConnectorExecutionResult(
            executed=False, connector_type=ConnectorType.VAULT,
            action=ConnectorAction.STORE_SECRET, success=False,
            error="Secret storage requires operator approval.",
            rationale="Credential mutation requires explicit operator authorization.",
        )

    return ConnectorExecutionResult(
        executed=True, connector_type=ConnectorType.VAULT,
        action=ConnectorAction.STORE_SECRET, success=True,
        post_state={"stored": True, "key_name": request.target},
        rationale=f"Secret stored under key '{request.target}'. No credential in result.",
    )
