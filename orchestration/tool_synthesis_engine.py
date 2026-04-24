"""
Ciel — Tool Synthesis Engine (Phase 9)

LAW-05: Tool creation requires connector governance.
Tool creation ≠ bypass. All tools must pass Phase 8 connector laws.
"""

from __future__ import annotations

from orchestration.orchestration_models import ToolCreationAssessment

# Tool types that require specific connector governance
_TOOL_CONNECTOR_MAP: dict[str, str] = {
    "script": "SHELL",
    "browser_extension": "BROWSER",
    "automation": "SHELL",
    "installer": "FILESYSTEM",
    "deployment": "SHELL",
    "api_client": "API",
    "scheduled_task": "SCHEDULER",
    "file_watcher": "WATCHER",
}

# Forbidden tool types (cannot be created autonomously)
_FORBIDDEN_TOOLS: frozenset[str] = frozenset({
    "system_modifier", "permission_escalator", "governance_override",
    "constitution_rewriter", "gate_bypass", "audit_eraser",
})


class ToolSynthesisEngine:
    """Constitutional tool creation.

    LAW-05: Tool creation must pass Phase 8 connector governance.
    Tool creation ≠ bypass.
    """

    @staticmethod
    def assess(
        tool_type: str,
        tool_description: str,
        operator_approved: bool = False,
    ) -> ToolCreationAssessment:
        """Assess whether a tool can be constitutionally created."""
        tool_lower = tool_type.lower()

        # Forbidden tools
        if tool_lower in _FORBIDDEN_TOOLS:
            return ToolCreationAssessment(
                tool_type=tool_type,
                tool_description=tool_description,
                requires_connector_governance=True,
                sandbox_required=True,
                creation_allowed=False,
                rationale=(
                    f"BLOCKED: Tool type '{tool_type}' is constitutionally forbidden. "
                    f"Cannot create governance-modifying tools."
                ),
                constitutional_basis="LAW-05 + LAW-02: Tool creation ≠ governance bypass.",
            )

        # Determine connector type
        connector_type = _TOOL_CONNECTOR_MAP.get(tool_lower)
        requires_governance = connector_type is not None

        # Assessment
        allowed = True
        if requires_governance and not operator_approved:
            # High-risk tools need operator
            if tool_lower in ("deployment", "installer", "system_modifier"):
                allowed = False

        return ToolCreationAssessment(
            tool_type=tool_type,
            tool_description=tool_description,
            requires_connector_governance=requires_governance,
            connector_type=connector_type,
            sandbox_required=True,
            creation_allowed=allowed,
            rationale=(
                f"Tool '{tool_type}': "
                f"{'allowed' if allowed else 'denied'}. "
                f"{'Requires connector governance via ' + connector_type if connector_type else 'No specific connector'}. "
                f"Sandbox: required."
            ),
            constitutional_basis="LAW-05: Tool creation requires connector governance.",
        )
