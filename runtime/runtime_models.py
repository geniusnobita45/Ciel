"""
Ciel — Runtime Models (Phase 10)

Production runtime data models. Every model: typed, frozen, real.
LAW-01: Mock execution forbidden for production paths.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class RuntimeMode(str, Enum):
    PRODUCTION = "PRODUCTION"
    SIMULATION = "SIMULATION"


class RuntimeStatus(str, Enum):
    RUNNING = "RUNNING"
    STOPPED = "STOPPED"
    CRASHED = "CRASHED"
    DEGRADED = "DEGRADED"
    STARTING = "STARTING"
    RECOVERING = "RECOVERING"


class DriftType(str, Enum):
    PACKAGE = "PACKAGE"
    DEPENDENCY = "DEPENDENCY"
    CONNECTOR = "CONNECTOR"
    MODEL_VERSION = "MODEL_VERSION"
    ENVIRONMENT = "ENVIRONMENT"
    PERMISSION = "PERMISSION"


class DriftSeverity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"
    FATAL = "FATAL"


class ModelCapability(str, Enum):
    CODING = "CODING"
    REASONING = "REASONING"
    PLANNING = "PLANNING"
    REVIEWING = "REVIEWING"
    SECURITY = "SECURITY"
    CREATIVITY = "CREATIVITY"
    FALLBACK = "FALLBACK"


class HealthStatus(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    UNHEALTHY = "UNHEALTHY"
    CRASHED = "CRASHED"


class SnapshotType(str, Enum):
    FILESYSTEM = "FILESYSTEM"
    DATABASE = "DATABASE"
    DEPLOYMENT = "DEPLOYMENT"
    ENVIRONMENT = "ENVIRONMENT"
    CONFIGURATION = "CONFIGURATION"


@dataclass(frozen=True)
class RuntimeExecution:
    mode: RuntimeMode
    connector_type: str
    action: str
    target: str
    executed: bool
    success: bool
    pre_state: dict[str, Any] = field(default_factory=dict)
    post_state: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    rollback_reference: str | None = None
    rationale: str = ""
    simulation_declared: bool = False


@dataclass(frozen=True)
class VaultReference:
    ref_id: str
    scope: str
    ttl_seconds: int
    issued: bool
    expired: bool = False
    revoked: bool = False
    rationale: str = ""


@dataclass(frozen=True)
class ModelRoute:
    capability: ModelCapability
    model_name: str
    selected: bool
    fallback: str | None = None
    rationale: str = ""
    audit_reason: str = ""


@dataclass(frozen=True)
class VectorResult:
    query: str
    results: tuple[dict[str, Any], ...]
    similarity_scores: tuple[float, ...]
    confidence: float
    provenance: tuple[str, ...] = ()
    rationale: str = ""


@dataclass(frozen=True)
class Snapshot:
    snapshot_id: str
    snapshot_type: SnapshotType
    target: str
    state: dict[str, Any] = field(default_factory=dict)
    valid: bool = True
    restorable: bool = True
    rationale: str = ""


@dataclass(frozen=True)
class DeploymentResult:
    deployed: bool
    service_name: str
    endpoint: str | None = None
    container_id: str | None = None
    health_verified: bool = False
    health_status: HealthStatus | None = None
    rollback_available: bool = False
    replay_exists: bool = False
    rationale: str = ""


@dataclass(frozen=True)
class ServiceHealth:
    service_name: str
    status: HealthStatus
    uptime_seconds: float = 0.0
    error_rate: float = 0.0
    memory_usage_mb: float = 0.0
    cpu_percent: float = 0.0
    crash_predicted: bool = False
    rationale: str = ""


@dataclass(frozen=True)
class DriftEvent:
    drift_type: DriftType
    severity: DriftSeverity
    description: str
    expected: str
    actual: str
    escalation_required: bool = False
    rationale: str = ""


@dataclass(frozen=True)
class ProductionAuditRecord:
    action: str
    connector: str
    mode: RuntimeMode
    executed: bool
    success: bool
    snapshot_reference: str | None = None
    vault_reference: str | None = None
    model_route: str | None = None
    drift_events: tuple[DriftEvent, ...] = ()
    rationale: str = ""
