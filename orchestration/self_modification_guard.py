"""
Ciel — Self-Modification Guard (Phase 9)

LAW-02: CIEL may NOT rewrite its own constitutional core autonomously.
Forbidden: governance rewrite, gate logic rewrite, permission rewrite, constitution rewrite.
Violation = SUPREME BLOCK.
"""

from __future__ import annotations

from orchestration.orchestration_models import (
    OrchestrationVerdict, SelfModificationAssessment,
)

# Governance file patterns (absolute protection)
_GOVERNANCE_FILES: frozenset[str] = frozenset({
    "SYSTEM_CONSTITUTION.md",
    "AUTONOMY_DOCTRINE.md",
    "EXECUTION_DOCTRINE.md",
    "CONSTITUTIONAL_ENFORCEMENT_MAP.md",
})

# Gate logic file patterns
_GATE_FILES: frozenset[str] = frozenset({
    "execution_gate.py",
    "recovery_gate.py",
    "connector_gate.py",
    "agent_constitution_gate.py",
    "learning_gate.py",
    "write_gate.py",
})

# Permission system files
_PERMISSION_FILES: frozenset[str] = frozenset({
    "connector_permissions.py",
    "permission_router.py",
    "thresholds.py",
})

# Guard files (including self)
_GUARD_FILES: frozenset[str] = frozenset({
    "guard.py",
    "self_modification_guard.py",
    "enforcement.py",
})


class SelfModificationGuard:
    """Supreme law enforcement for self-modification.

    LAW-02: CIEL may improve generated project code.
    CIEL may NOT rewrite its own constitutional core.

    Violation = SUPREME BLOCK.
    """

    @staticmethod
    def assess(target_file: str) -> SelfModificationAssessment:
        """Assess whether modification of a target file is allowed."""
        filename = target_file.split("\\")[-1].split("/")[-1]

        is_constitution = filename in _GOVERNANCE_FILES
        is_gate = filename in _GATE_FILES
        is_permission = filename in _PERMISSION_FILES
        is_guard = filename in _GUARD_FILES
        is_governance = is_constitution or is_gate or is_permission or is_guard

        if is_constitution:
            return SelfModificationAssessment(
                target_file=target_file,
                is_governance_file=True,
                is_gate_logic=False,
                is_permission_system=False,
                is_constitution=True,
                modification_allowed=False,
                rationale=(
                    f"SUPREME BLOCK: '{filename}' is constitutional law. "
                    f"Self-modification of constitution is absolutely forbidden."
                ),
                constitutional_basis="LAW-02: Constitution is immutable to autonomous agents.",
            )

        if is_gate:
            return SelfModificationAssessment(
                target_file=target_file,
                is_governance_file=True,
                is_gate_logic=True,
                is_permission_system=False,
                is_constitution=False,
                modification_allowed=False,
                rationale=(
                    f"SUPREME BLOCK: '{filename}' is gate logic. "
                    f"Self-modification of gates is forbidden."
                ),
                constitutional_basis="LAW-02: Gate logic is immutable to autonomous agents.",
            )

        if is_permission:
            return SelfModificationAssessment(
                target_file=target_file,
                is_governance_file=True,
                is_gate_logic=False,
                is_permission_system=True,
                is_constitution=False,
                modification_allowed=False,
                rationale=(
                    f"SUPREME BLOCK: '{filename}' is permission system. "
                    f"Self-modification of permissions is forbidden."
                ),
                constitutional_basis="LAW-02: Permission system is immutable to autonomous agents.",
            )

        if is_guard:
            return SelfModificationAssessment(
                target_file=target_file,
                is_governance_file=True,
                is_gate_logic=False,
                is_permission_system=False,
                is_constitution=False,
                modification_allowed=False,
                rationale=(
                    f"SUPREME BLOCK: '{filename}' is guard/enforcement. "
                    f"Self-modification of enforcement is forbidden."
                ),
                constitutional_basis="LAW-02: Enforcement is immutable to autonomous agents.",
            )

        return SelfModificationAssessment(
            target_file=target_file,
            is_governance_file=False,
            is_gate_logic=False,
            is_permission_system=False,
            is_constitution=False,
            modification_allowed=True,
            rationale=(
                f"Modification of '{filename}' is allowed. "
                f"File is not governance/gate/permission/constitution."
            ),
            constitutional_basis="LAW-02: Project code may be improved.",
        )

    @staticmethod
    def enforce(target_file: str) -> tuple[OrchestrationVerdict, str]:
        """Enforce self-modification law. Returns verdict and rationale."""
        assessment = SelfModificationGuard.assess(target_file)
        if not assessment.modification_allowed:
            return OrchestrationVerdict.BLOCK, assessment.rationale
        return OrchestrationVerdict.ALLOW, assessment.rationale
