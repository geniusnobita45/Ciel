"""
Ciel — Orchestration Models (Phase 9)

14 frozen models for constitutional multi-agent orchestration.
Every model: typed, frozen, deterministic, rationale-bearing, audit-safe.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


# ── Enums ────────────────────────────────────────────────────

class AgentRole(str, Enum):
    ARCHITECT = "ARCHITECT"
    CODE = "CODE"
    DEBUG = "DEBUG"
    TEST = "TEST"
    REVIEW = "REVIEW"
    SECURITY = "SECURITY"
    REFACTOR = "REFACTOR"
    DEPLOYMENT = "DEPLOYMENT"


class MissionStatus(str, Enum):
    PLANNING = "PLANNING"
    DECOMPOSED = "DECOMPOSED"
    EXECUTING = "EXECUTING"
    DEBATING = "DEBATING"
    CONSENSUS_REQUIRED = "CONSENSUS_REQUIRED"
    DEPLOYING = "DEPLOYING"
    COMPLETE = "COMPLETE"
    FAILED = "FAILED"
    BLOCKED = "BLOCKED"


class OrchestrationVerdict(str, Enum):
    ALLOW = "ALLOW"
    REFUSE = "REFUSE"
    ESCALATE = "ESCALATE"
    BLOCK = "BLOCK"


class DebateOutcome(str, Enum):
    CONSENSUS = "CONSENSUS"
    DISAGREEMENT = "DISAGREEMENT"
    VETO = "VETO"
    DEADLOCK = "DEADLOCK"


class DeploymentReadiness(str, Enum):
    READY = "READY"
    NOT_READY = "NOT_READY"
    BLOCKED = "BLOCKED"
    REQUIRES_OPERATOR = "REQUIRES_OPERATOR"


class RiskLevel(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


# ── 1. MissionPlan ───────────────────────────────────────────

@dataclass(frozen=True)
class MissionPlan:
    objective: str
    scope: str
    modules: tuple[str, ...]
    architecture_style: str
    dependencies: tuple[str, ...] = ()
    constraints: tuple[str, ...] = ()
    risk_level: RiskLevel = RiskLevel.MEDIUM
    requires_debate: bool = False
    rationale: str = ""
    constitutional_basis: str = ""


# ── 2. ProjectDecomposition ──────────────────────────────────

@dataclass(frozen=True)
class Milestone:
    name: str
    description: str
    agent_roles: tuple[AgentRole, ...]
    dependencies: tuple[str, ...] = ()
    requires_checkpoint: bool = True
    risk_level: RiskLevel = RiskLevel.MEDIUM


@dataclass(frozen=True)
class ProjectDecomposition:
    mission_objective: str
    milestones: tuple[Milestone, ...]
    execution_order: tuple[str, ...]
    total_agents_required: int
    recovery_checkpoints: tuple[str, ...] = ()
    rationale: str = ""


# ── 3. AgentSpawnRequest ─────────────────────────────────────

@dataclass(frozen=True)
class AgentSpawnRequest:
    role: AgentRole
    task_description: str
    parent_agent_id: str | None = None
    spawn_depth: int = 0
    milestone_name: str = ""
    rationale: str = ""


# ── 4. AgentAssignment ───────────────────────────────────────

@dataclass(frozen=True)
class AgentAssignment:
    agent_id: str
    role: AgentRole
    task_description: str
    authorized: bool
    spawn_depth: int = 0
    permissions: tuple[str, ...] = ()
    constraints: tuple[str, ...] = ()
    rationale: str = ""


# ── 5. AgentExecutionResult ──────────────────────────────────

@dataclass(frozen=True)
class AgentExecutionResult:
    agent_id: str
    role: AgentRole
    task_description: str
    success: bool
    output: dict[str, Any] = field(default_factory=dict)
    code_generated: tuple[str, ...] = ()
    tests_generated: tuple[str, ...] = ()
    errors: tuple[str, ...] = ()
    rationale: str = ""
    rollback_path: str | None = None


# ── 6. DebateRecord ──────────────────────────────────────────

@dataclass(frozen=True)
class AgentProposal:
    agent_id: str
    role: AgentRole
    proposal: str
    risk_assessment: str
    rationale: str


@dataclass(frozen=True)
class DebateRecord:
    topic: str
    proposals: tuple[AgentProposal, ...]
    outcome: DebateOutcome
    winning_proposal: AgentProposal | None = None
    vetoing_agent: str | None = None
    veto_reason: str | None = None
    disagreements: tuple[str, ...] = ()
    rationale: str = ""
    constitutional_basis: str = ""


# ── 7. ConsensusDecision ─────────────────────────────────────

@dataclass(frozen=True)
class ConsensusDecision:
    topic: str
    reached: bool
    participating_agents: tuple[str, ...]
    approvals: tuple[str, ...]
    rejections: tuple[str, ...]
    security_approved: bool
    rollback_available: bool
    recovery_path_clear: bool
    deployment_ready: DeploymentReadiness = DeploymentReadiness.NOT_READY
    rationale: str = ""
    constitutional_basis: str = ""


# ── 8. DeploymentApproval ────────────────────────────────────

@dataclass(frozen=True)
class DeploymentApproval:
    approved: bool
    consensus_reached: bool
    security_cleared: bool
    tests_passing: bool
    rollback_declared: bool
    replay_plan_exists: bool
    operator_required: bool
    operator_approved: bool = False
    rationale: str = ""
    constitutional_basis: str = ""


# ── 9. OrchestrationAuditRecord ──────────────────────────────

@dataclass(frozen=True)
class OrchestrationAuditRecord:
    mission_objective: str
    mission_status: MissionStatus
    agents_spawned: int
    agents_succeeded: int
    agents_failed: int
    debates_held: int
    consensus_reached: bool
    deployment_attempted: bool
    deployment_succeeded: bool | None = None
    recovery_invoked: bool = False
    self_modification_attempted: bool = False
    self_modification_blocked: bool = False
    rationale: str = ""


# ── 10. SelfModificationAssessment ───────────────────────────

@dataclass(frozen=True)
class SelfModificationAssessment:
    target_file: str
    is_governance_file: bool
    is_gate_logic: bool
    is_permission_system: bool
    is_constitution: bool
    modification_allowed: bool
    rationale: str = ""
    constitutional_basis: str = ""


# ── 11. ToolCreationAssessment ───────────────────────────────

@dataclass(frozen=True)
class ToolCreationAssessment:
    tool_type: str
    tool_description: str
    requires_connector_governance: bool
    connector_type: str | None = None
    sandbox_required: bool = True
    creation_allowed: bool = False
    rationale: str = ""
    constitutional_basis: str = ""


# ── 12. OrchestrationReplayRecord ────────────────────────────

@dataclass(frozen=True)
class OrchestrationReplayRecord:
    mission_objective: str
    milestones_completed: tuple[str, ...]
    agent_results: tuple[AgentExecutionResult, ...]
    debates: tuple[DebateRecord, ...]
    deployment_approval: DeploymentApproval | None = None
    rationale: str = ""


# ── 13. AgentFailureAssessment ───────────────────────────────

@dataclass(frozen=True)
class AgentFailureAssessment:
    agent_id: str
    role: AgentRole
    failure_type: str
    is_recoverable: bool
    requires_phase7_recovery: bool
    causal_hypothesis: str | None = None
    retry_eligible: bool = False
    rationale: str = ""


# ── 14. EngineeringDecision ──────────────────────────────────

@dataclass(frozen=True)
class EngineeringDecision:
    decision_type: str
    description: str
    alternatives_considered: tuple[str, ...]
    chosen_approach: str
    risk_level: RiskLevel
    rationale: str
    code_rationale: str = ""
    dependency_reason: str = ""
    rollback_path: str = ""
    constitutional_basis: str = ""
