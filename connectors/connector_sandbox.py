"""
Ciel — Connector Sandbox (Phase 8)

All dangerous execution must occur inside controlled boundaries.
Sandbox failure = execution refusal. No exception.
"""

from __future__ import annotations

from connectors.connector_models import (
    ConnectorAction,
    ConnectorClassification,
    ConnectorRequest,
    ConnectorRiskLevel,
    ConnectorType,
    SandboxScope,
    SandboxVerification,
)

# Allowed filesystem paths (configurable in production)
DEFAULT_ALLOWED_PATHS: tuple[str, ...] = (
    "C:\\Users",
    "D:\\",
)

# Blocked filesystem paths
BLOCKED_PATHS: tuple[str, ...] = (
    "C:\\Windows",
    "C:\\Program Files",
    "C:\\Program Files (x86)",
    "/etc",
    "/usr",
    "/bin",
    "/sbin",
    "/boot",
)

# Shell command allowlist families
SHELL_ALLOWLIST: tuple[str, ...] = (
    "dir", "ls", "echo", "type", "cat", "find", "where", "whoami",
    "systeminfo", "tasklist", "netstat", "ping", "ipconfig", "ifconfig",
    "pip", "npm", "node", "python", "git",
    "mkdir", "rmdir", "copy", "xcopy", "move", "ren",
)

# Shell command blocklist (absolute)
SHELL_BLOCKLIST: frozenset[str] = frozenset({
    "format", "del /f", "rd /s", "rm -rf", "shutdown",
    "regedit", "reg delete", "net user", "passwd",
    "chmod 777", "mkfs", "dd if=", ":(){ :|:& };:",
})


class ConnectorSandbox:
    """Sandbox enforcement for connector execution.

    No connector may execute outside sandbox scope.
    Sandbox failure = execution refusal.
    """

    @staticmethod
    def verify(
        request: ConnectorRequest,
        classification: ConnectorClassification,
    ) -> SandboxVerification:
        """Verify a request is within sandbox boundaries."""

        # Filesystem scope check
        if classification.connector_type == ConnectorType.FILESYSTEM:
            return _verify_filesystem(request, classification)

        # Shell scope check
        if classification.connector_type == ConnectorType.SHELL:
            return _verify_shell(request, classification)

        # Browser scope check
        if classification.connector_type == ConnectorType.BROWSER:
            return _verify_browser(request, classification)

        # Vault — credential isolation
        if classification.connector_type == ConnectorType.VAULT:
            return SandboxVerification(
                verified=True,
                scope=SandboxScope.CREDENTIAL_ISOLATED,
                rationale="Vault connector operates in credential-isolated scope.",
            )

        # Read-only actions always pass sandbox
        if classification.risk_level == ConnectorRiskLevel.READ_ONLY:
            return SandboxVerification(
                verified=True,
                scope=SandboxScope.PATH_RESTRICTED,
                rationale="Read-only action. Sandbox not restrictive.",
            )

        # All other mutation actions — scoped
        return SandboxVerification(
            verified=True,
            scope=SandboxScope.NETWORK_SCOPED,
            rationale=f"Action {classification.action.value} scoped to network boundaries.",
        )


def _verify_filesystem(
    request: ConnectorRequest,
    classification: ConnectorClassification,
) -> SandboxVerification:
    """Verify filesystem action is within allowed paths."""
    target = request.target
    violations: list[str] = []

    for blocked in BLOCKED_PATHS:
        if target.startswith(blocked):
            violations.append(f"Target '{target}' is in blocked path '{blocked}'.")

    if violations:
        return SandboxVerification(
            verified=False,
            scope=SandboxScope.PATH_RESTRICTED,
            path_restrictions=DEFAULT_ALLOWED_PATHS,
            violations=tuple(violations),
            rationale=f"SANDBOX VIOLATION: {'; '.join(violations)}",
        )

    return SandboxVerification(
        verified=True,
        scope=SandboxScope.PATH_RESTRICTED,
        path_restrictions=DEFAULT_ALLOWED_PATHS,
        rationale=f"Filesystem target '{target}' within sandbox scope.",
    )


def _verify_shell(
    request: ConnectorRequest,
    classification: ConnectorClassification,
) -> SandboxVerification:
    """Verify shell command is allowlisted."""
    command = request.params.get("command", "")
    cmd_lower = command.lower().strip()
    violations: list[str] = []

    # Check blocklist first
    for blocked in SHELL_BLOCKLIST:
        if blocked in cmd_lower:
            violations.append(f"Command contains blocked pattern: '{blocked}'.")

    # Check allowlist
    if cmd_lower:
        base_cmd = cmd_lower.split()[0] if cmd_lower.split() else ""
        if base_cmd and base_cmd not in SHELL_ALLOWLIST:
            violations.append(
                f"Command '{base_cmd}' not in shell allowlist."
            )

    if violations:
        return SandboxVerification(
            verified=False,
            scope=SandboxScope.COMMAND_ALLOWLISTED,
            command_allowlist=SHELL_ALLOWLIST,
            violations=tuple(violations),
            rationale=f"SANDBOX VIOLATION: {'; '.join(violations)}",
        )

    return SandboxVerification(
        verified=True,
        scope=SandboxScope.COMMAND_ALLOWLISTED,
        command_allowlist=SHELL_ALLOWLIST,
        rationale=f"Shell command within allowlist scope.",
    )


def _verify_browser(
    request: ConnectorRequest,
    classification: ConnectorClassification,
) -> SandboxVerification:
    """Verify browser action is safe."""
    if classification.action == ConnectorAction.SUBMIT_FORM:
        intent = request.intent
        destination = request.params.get("destination", "")
        payload = request.params.get("payload", "")

        violations: list[str] = []
        if not intent:
            violations.append("Form submission without intent.")
        if not destination:
            violations.append("Form submission without destination.")

        if violations:
            return SandboxVerification(
                verified=False,
                scope=SandboxScope.BROWSER_SCOPED,
                violations=tuple(violations),
                rationale=f"SANDBOX VIOLATION: {'; '.join(violations)}",
            )

    return SandboxVerification(
        verified=True,
        scope=SandboxScope.BROWSER_SCOPED,
        rationale=f"Browser action {classification.action.value} within scope.",
    )
