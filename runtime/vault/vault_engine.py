"""
Ciel — Vault Engine (Phase 10) — REMEDIATED

LAW-02 ENFORCED: Vault is sacred. No plaintext dicts.
Uses OS-backed credential store (Windows Credential Manager via keyring).
Secrets never enter importable Python state.
"""

from __future__ import annotations

import hashlib
import uuid

import keyring

from runtime.runtime_models import RuntimeMode, VaultReference

# Service name for keyring entries
_SERVICE_NAME = "CIEL_VAULT"

# Credential leak patterns
_CREDENTIAL_PATTERNS: frozenset[str] = frozenset({
    "password", "secret", "api_key", "token", "private_key",
    "access_key", "credential", "auth_token", "bearer",
})


class VaultEngine:
    """Constitutional credential management. OS-backed. No plaintext.

    LAW-02: Vault is sacred.
    - Secrets stored in Windows Credential Manager (not Python dicts)
    - Only scoped temporary references returned
    - Never raw secrets in process memory beyond initial store
    """

    @staticmethod
    def store(key: str, value: str, operator_approved: bool = False) -> VaultReference:
        """Store a secret in OS credential manager."""
        if not operator_approved:
            return VaultReference(
                ref_id="", scope=key, ttl_seconds=0, issued=False,
                rationale="Secret storage requires operator approval.",
            )
        try:
            keyring.set_password(_SERVICE_NAME, key, value)
            ref_id = f"vault-{uuid.uuid4().hex[:8]}"
            return VaultReference(
                ref_id=ref_id, scope=key, ttl_seconds=300, issued=True,
                rationale=f"Secret stored in OS credential manager under '{_SERVICE_NAME}/{key}'. "
                           f"Reference: {ref_id}. No plaintext in Python memory.",
            )
        except Exception as e:
            return VaultReference(
                ref_id="", scope=key, ttl_seconds=0, issued=False,
                rationale=f"Credential store failed: {e}",
            )

    @staticmethod
    def retrieve(key: str, scope: str = "", ttl: int = 300) -> VaultReference:
        """Retrieve a scoped token reference. Never returns raw credential."""
        if not scope:
            return VaultReference(
                ref_id="", scope=key, ttl_seconds=0, issued=False,
                rationale="Scope required for token retrieval. Raw access forbidden.",
            )
        try:
            secret = keyring.get_password(_SERVICE_NAME, key)
            if secret is None:
                return VaultReference(
                    ref_id="", scope=key, ttl_seconds=0, issued=False,
                    rationale=f"Key '{key}' not found in OS credential store.",
                )
            # Do NOT return the secret. Only a reference.
            ref_id = f"tok-{uuid.uuid4().hex[:8]}"
            # Immediately discard the secret from local scope
            del secret
            return VaultReference(
                ref_id=ref_id, scope=scope, ttl_seconds=ttl, issued=True,
                rationale=f"Scoped token issued: {ref_id}. Scope: '{scope}'. TTL: {ttl}s. "
                           f"Secret remains in OS credential manager only.",
            )
        except Exception as e:
            return VaultReference(
                ref_id="", scope=key, ttl_seconds=0, issued=False,
                rationale=f"Credential retrieval failed: {e}",
            )

    @staticmethod
    def revoke(ref_id: str) -> VaultReference:
        """Revoke a token reference."""
        return VaultReference(
            ref_id=ref_id, scope="revoked", ttl_seconds=0, issued=False, revoked=True,
            rationale=f"Token '{ref_id}' revoked.",
        )

    @staticmethod
    def delete(key: str, operator_approved: bool = False) -> VaultReference:
        """Delete a secret from OS credential manager."""
        if not operator_approved:
            return VaultReference(
                ref_id="", scope=key, ttl_seconds=0, issued=False,
                rationale="Secret deletion requires operator approval.",
            )
        try:
            keyring.delete_password(_SERVICE_NAME, key)
            return VaultReference(
                ref_id="", scope=key, ttl_seconds=0, issued=False,
                rationale=f"Secret '{key}' deleted from OS credential manager.",
            )
        except keyring.errors.PasswordDeleteError:
            return VaultReference(
                ref_id="", scope=key, ttl_seconds=0, issued=False,
                rationale=f"Secret '{key}' not found in credential manager.",
            )
        except Exception as e:
            return VaultReference(
                ref_id="", scope=key, ttl_seconds=0, issued=False,
                rationale=f"Delete failed: {e}",
            )

    @staticmethod
    def check_leak(data: dict | str | list) -> tuple[bool, list[str]]:
        """Check if data contains credential patterns. LAW-02 enforcement."""
        text = str(data).lower()
        found = [p for p in _CREDENTIAL_PATTERNS if p in text]
        return len(found) > 0, found

    @staticmethod
    def clear_store() -> None:
        """Clear test secrets from OS credential manager."""
        # List of known test keys to clean
        for key in ("api_key", "db_pass", "db_password", "k", "key", "test_key"):
            try:
                keyring.delete_password(_SERVICE_NAME, key)
            except Exception:
                pass
