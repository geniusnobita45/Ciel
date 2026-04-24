"""
Ciel — Mission Planner (Phase 9)

Transforms high-level engineering objectives into constitutional mission plans.
Plans only. Never executes.
"""

from __future__ import annotations

from orchestration.orchestration_models import (
    MissionPlan, RiskLevel,
)

# Architecture styles
_ARCHITECTURE_MAP: dict[str, str] = {
    "api": "REST API + Database",
    "web": "Full-Stack Web Application",
    "cli": "Command-Line Tool",
    "library": "Python Library/Package",
    "service": "Background Service/Daemon",
    "automation": "Automation Pipeline",
}

# Risk keywords
_HIGH_RISK_KEYWORDS: frozenset[str] = frozenset({
    "production", "deploy", "database", "migration", "credential",
    "payment", "auth", "security", "delete", "destroy",
})

_CRITICAL_RISK_KEYWORDS: frozenset[str] = frozenset({
    "production deploy", "database migration", "credential rotation",
    "payment processing", "security patch",
})


class MissionPlanner:
    """Transforms objectives into constitutional mission plans.

    Plans only. Never executes directly.
    """

    @staticmethod
    def analyze(objective: str) -> MissionPlan:
        """Analyze an engineering objective into a mission plan."""
        obj_lower = objective.lower()

        # Detect architecture style
        arch_style = "General Purpose"
        for key, style in _ARCHITECTURE_MAP.items():
            if key in obj_lower:
                arch_style = style
                break

        # Detect modules
        modules = _detect_modules(obj_lower)

        # Detect dependencies
        dependencies = _detect_dependencies(obj_lower)

        # Risk assessment
        risk = _assess_risk(obj_lower)

        # Debate requirement
        requires_debate = risk in (RiskLevel.HIGH, RiskLevel.CRITICAL)

        return MissionPlan(
            objective=objective,
            scope=f"Full engineering lifecycle for: {objective}",
            modules=tuple(modules),
            architecture_style=arch_style,
            dependencies=tuple(dependencies),
            constraints=(
                "Constitutional governance required",
                "All code must be explainable",
                "Deployment requires consensus",
            ),
            risk_level=risk,
            requires_debate=requires_debate,
            rationale=(
                f"Mission planned for '{objective}'. "
                f"Architecture: {arch_style}. Risk: {risk.value}. "
                f"Modules: {len(modules)}. Dependencies: {len(dependencies)}. "
                f"{'Debate required.' if requires_debate else 'Standard execution.'}"
            ),
            constitutional_basis="Phase 9: Mission planning under constitutional authority.",
        )


def _detect_modules(objective: str) -> list[str]:
    modules = []
    module_hints = {
        "api": "api_layer", "rest": "api_layer", "fastapi": "api_layer",
        "database": "database_layer", "sqlite": "database_layer", "sql": "database_layer",
        "frontend": "frontend", "react": "frontend", "ui": "frontend",
        "auth": "authentication", "login": "authentication",
        "test": "test_suite", "docker": "deployment",
    }
    for hint, module in module_hints.items():
        if hint in objective and module not in modules:
            modules.append(module)
    if not modules:
        modules = ["core_module"]
    return modules


def _detect_dependencies(objective: str) -> list[str]:
    deps = []
    dep_hints = {
        "fastapi": "fastapi", "react": "react", "sqlite": "sqlite3",
        "docker": "docker", "postgres": "psycopg2", "redis": "redis",
        "flask": "flask", "django": "django",
    }
    for hint, dep in dep_hints.items():
        if hint in objective and dep not in deps:
            deps.append(dep)
    return deps


def _assess_risk(objective: str) -> RiskLevel:
    for keyword in _CRITICAL_RISK_KEYWORDS:
        if keyword in objective:
            return RiskLevel.CRITICAL
    for keyword in _HIGH_RISK_KEYWORDS:
        if keyword in objective:
            return RiskLevel.HIGH
    if any(w in objective for w in ("build", "create", "generate", "implement")):
        return RiskLevel.MEDIUM
    return RiskLevel.LOW
