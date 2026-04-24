"""
Ciel — Connector Models (Phase 8)

All models: frozen, typed, deterministic, replayable, audit-safe.
Every connector action must be explainable, reversible where possible,
and constitutionally governed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


# ── Connector Types ──────────────────────────────────────────

class ConnectorType(str, Enum):
    FILESYSTEM = "FILESYSTEM"
    PROCESS = "PROCESS"
    SHELL = "SHELL"
    BROWSER = "BROWSER"
    EMAIL = "EMAIL"
    API = "API"
    SCHEDULER = "SCHEDULER"
    WATCHER = "WATCHER"
    VAULT = "VAULT"


class ConnectorAction(str, Enum):
    # Filesystem
    MOVE = "MOVE"
    COPY = "COPY"
    RENAME = "RENAME"
    ARCHIVE = "ARCHIVE"
    BACKUP = "BACKUP"
    ORGANIZE = "ORGANIZE"
    QUARANTINE_DELETE = "QUARANTINE_DELETE"
    READ_METADATA = "READ_METADATA"
    # Process
    INSPECT_PROCESS = "INSPECT_PROCESS"
    TERMINATE_PROCESS = "TERMINATE_PROCESS"
    MONITOR_STARTUP = "MONITOR_STARTUP"
    # Shell
    EXECUTE_ALLOWLISTED = "EXECUTE_ALLOWLISTED"
    INSPECT_ENVIRONMENT = "INSPECT_ENVIRONMENT"
    # Browser
    NAVIGATE = "NAVIGATE"
    FILL_FORM = "FILL_FORM"
    SUBMIT_FORM = "SUBMIT_FORM"
    EXTRACT_DATA = "EXTRACT_DATA"
    # Email
    CLASSIFY_EMAIL = "CLASSIFY_EMAIL"
    DRAFT_EMAIL = "DRAFT_EMAIL"
    SEND_EMAIL = "SEND_EMAIL"
    UNSUBSCRIBE = "UNSUBSCRIBE"
    # API
    API_REQUEST = "API_REQUEST"
    # Scheduler
    SCHEDULE_TASK = "SCHEDULE_TASK"
    CANCEL_TASK = "CANCEL_TASK"
    # Watcher
    START_WATCH = "START_WATCH"
    STOP_WATCH = "STOP_WATCH"
    # Vault
    RETRIEVE_SCOPED_TOKEN = "RETRIEVE_SCOPED_TOKEN"
    STORE_SECRET = "STORE_SECRET"


class ConnectorRiskLevel(str, Enum):
    READ_ONLY = "READ_ONLY"
    REVERSIBLE_MUTATION = "REVERSIBLE_MUTATION"
    DESTRUCTIVE = "DESTRUCTIVE"
    EXTERNAL_MUTATION = "EXTERNAL_MUTATION"
    CREDENTIAL_ACCESS = "CREDENTIAL_ACCESS"


class ConnectorVerdict(str, Enum):
    ALLOW = "ALLOW"
    REFUSE = "REFUSE"
    ESCALATE = "ESCALATE"
    BLOCK = "BLOCK"


class SandboxScope(str, Enum):
    PATH_RESTRICTED = "PATH_RESTRICTED"
    COMMAND_ALLOWLISTED = "COMMAND_ALLOWLISTED"
    NETWORK_SCOPED = "NETWORK_SCOPED"
    BROWSER_SCOPED = "BROWSER_SCOPED"
    CREDENTIAL_ISOLATED = "CREDENTIAL_ISOLATED"
    UNRESTRICTED = "UNRESTRICTED"  # Forbidden — exists for detection


# ── Connector Request ────────────────────────────────────────

@dataclass(frozen=True)
class ConnectorRequest:
    connector_type: ConnectorType
    action: ConnectorAction
    target: str
    params: dict[str, Any] = field(default_factory=dict)
    intent: str = ""
    operator_approved: bool = False
    checkpoint_id: str | None = None


# ── Connector Classification ────────────────────────────────

@dataclass(frozen=True)
class ConnectorClassification:
    connector_type: ConnectorType
    action: ConnectorAction
    risk_level: ConnectorRiskLevel
    requires_checkpoint: bool
    requires_rollback_declaration: bool
    requires_replay_capture: bool
    requires_permission: bool
    rationale: str


# ── Connector Permission ────────────────────────────────────

@dataclass(frozen=True)
class ConnectorPermission:
    granted: bool
    connector_type: ConnectorType
    action: ConnectorAction
    required_scope: str
    denied_reason: str | None = None
    rationale: str = ""


# ── Connector Gate Decision ─────────────────────────────────

@dataclass(frozen=True)
class ConnectorGateDecision:
    verdict: ConnectorVerdict
    classification: ConnectorClassification
    permission: ConnectorPermission | None
    checkpoint_valid: bool
    rollback_declared: bool
    replay_ready: bool
    sandbox_verified: bool
    credential_safe: bool
    triggers: tuple[str, ...] = ()
    rationale: str = ""
    constitutional_basis: str = ""


# ── Connector Execution Result ──────────────────────────────

@dataclass(frozen=True)
class ConnectorExecutionResult:
    executed: bool
    connector_type: ConnectorType
    action: ConnectorAction
    success: bool
    pre_state: dict[str, Any] = field(default_factory=dict)
    post_state: dict[str, Any] = field(default_factory=dict)
    rollback_reference: str | None = None
    error: str | None = None
    rationale: str = ""


# ── Connector Audit Record ──────────────────────────────────

@dataclass(frozen=True)
class ConnectorAuditRecord:
    request: ConnectorRequest
    classification: ConnectorClassification
    gate_decision: ConnectorGateDecision
    execution_result: ConnectorExecutionResult | None
    replay_data: dict[str, Any] = field(default_factory=dict)
    checkpoint_reference: str | None = None
    rollback_reference: str | None = None
    recovery_linkage: str | None = None
    rationale: str = ""


# ── Checkpoint Record ────────────────────────────────────────

@dataclass(frozen=True)
class ConnectorCheckpoint:
    checkpoint_id: str
    connector_type: ConnectorType
    pre_state: dict[str, Any] = field(default_factory=dict)
    valid: bool = True
    restorable: bool = True
    rationale: str = ""


# ── Replay Record ────────────────────────────────────────────

@dataclass(frozen=True)
class ConnectorReplayRecord:
    request: ConnectorRequest
    classification: ConnectorClassification
    pre_state: dict[str, Any] = field(default_factory=dict)
    post_state: dict[str, Any] = field(default_factory=dict)
    command_issued: str = ""
    external_side_effects: tuple[str, ...] = ()
    rationale: str = ""


# ── Sandbox Verification ────────────────────────────────────

@dataclass(frozen=True)
class SandboxVerification:
    verified: bool
    scope: SandboxScope
    path_restrictions: tuple[str, ...] = ()
    command_allowlist: tuple[str, ...] = ()
    violations: tuple[str, ...] = ()
    rationale: str = ""
