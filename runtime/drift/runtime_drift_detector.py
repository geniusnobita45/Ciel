"""
Ciel — Runtime Drift Detector (Phase 10)

LAW-08: Runtime drift must be detected. Never silent tolerance.
Escalation before silent corruption.
"""

from __future__ import annotations

import os
import sys

from runtime.runtime_models import DriftEvent, DriftSeverity, DriftType


class RuntimeDriftDetector:
    """Detects package, dependency, connector, model, environment, and permission drift.

    LAW-08: Drift must trigger escalation. Never silent tolerance.
    """

    @staticmethod
    def check_package(expected: dict[str, str]) -> list[DriftEvent]:
        """Check installed packages against expected versions."""
        drifts = []
        try:
            import importlib.metadata as meta
            for pkg, expected_ver in expected.items():
                try:
                    actual_ver = meta.version(pkg)
                    if actual_ver != expected_ver:
                        severity = (DriftSeverity.CRITICAL if _is_major_drift(expected_ver, actual_ver)
                                    else DriftSeverity.WARNING)
                        drifts.append(DriftEvent(
                            drift_type=DriftType.PACKAGE, severity=severity,
                            description=f"Package '{pkg}' version drift.",
                            expected=expected_ver, actual=actual_ver,
                            escalation_required=severity == DriftSeverity.CRITICAL,
                            rationale=f"DRIFT: {pkg} expected={expected_ver} actual={actual_ver}.",
                        ))
                except meta.PackageNotFoundError:
                    drifts.append(DriftEvent(
                        drift_type=DriftType.PACKAGE, severity=DriftSeverity.CRITICAL,
                        description=f"Package '{pkg}' not found.",
                        expected=expected_ver, actual="NOT_INSTALLED",
                        escalation_required=True,
                        rationale=f"DRIFT: {pkg} expected but not installed.",
                    ))
        except ImportError:
            pass
        return drifts

    @staticmethod
    def check_environment(expected_vars: dict[str, str]) -> list[DriftEvent]:
        """Check environment variables against expected values."""
        drifts = []
        for var, expected_val in expected_vars.items():
            actual = os.environ.get(var, "NOT_SET")
            if actual != expected_val:
                drifts.append(DriftEvent(
                    drift_type=DriftType.ENVIRONMENT, severity=DriftSeverity.WARNING,
                    description=f"Environment variable '{var}' drift.",
                    expected=expected_val, actual=actual,
                    escalation_required=False,
                    rationale=f"DRIFT: {var} expected='{expected_val}' actual='{actual}'.",
                ))
        return drifts

    @staticmethod
    def check_python_version(expected: str) -> list[DriftEvent]:
        """Check Python version against expected."""
        actual = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        if actual != expected:
            major_drift = actual.split(".")[0] != expected.split(".")[0]
            return [DriftEvent(
                drift_type=DriftType.ENVIRONMENT, severity=(
                    DriftSeverity.FATAL if major_drift else DriftSeverity.WARNING),
                description="Python version drift.",
                expected=expected, actual=actual,
                escalation_required=major_drift,
                rationale=f"DRIFT: Python expected={expected} actual={actual}.",
            )]
        return []

    @staticmethod
    def check_model_availability(expected_models: list[str],
                                   available_models: list[str]) -> list[DriftEvent]:
        """Check model availability against expected."""
        drifts = []
        for model in expected_models:
            if model not in available_models:
                drifts.append(DriftEvent(
                    drift_type=DriftType.MODEL_VERSION,
                    severity=DriftSeverity.CRITICAL,
                    description=f"Model '{model}' not available.",
                    expected=model, actual="NOT_AVAILABLE",
                    escalation_required=True,
                    rationale=f"DRIFT: Model '{model}' expected but unavailable.",
                ))
        return drifts

    @staticmethod
    def check_permissions(expected_writable: list[str]) -> list[DriftEvent]:
        """Check filesystem permissions."""
        drifts = []
        for path in expected_writable:
            if os.path.exists(path) and not os.access(path, os.W_OK):
                drifts.append(DriftEvent(
                    drift_type=DriftType.PERMISSION,
                    severity=DriftSeverity.CRITICAL,
                    description=f"Path '{path}' not writable.",
                    expected="WRITABLE", actual="READ_ONLY",
                    escalation_required=True,
                    rationale=f"DRIFT: '{path}' expected writable but is read-only.",
                ))
        return drifts

    @staticmethod
    def aggregate(events: list[DriftEvent]) -> tuple[bool, str]:
        """Aggregate drift events. Any escalation = system alert."""
        if not events:
            return False, "No drift detected."
        escalation = any(e.escalation_required for e in events)
        fatals = sum(1 for e in events if e.severity == DriftSeverity.FATAL)
        criticals = sum(1 for e in events if e.severity == DriftSeverity.CRITICAL)
        return escalation, (
            f"Drift detected: {len(events)} events. "
            f"Fatal: {fatals}. Critical: {criticals}. "
            f"{'ESCALATION REQUIRED.' if escalation else 'Monitoring.'}"
        )


def _is_major_drift(expected: str, actual: str) -> bool:
    """Check if version drift is a major change."""
    try:
        e_parts = expected.split(".")
        a_parts = actual.split(".")
        return e_parts[0] != a_parts[0]
    except (IndexError, ValueError):
        return True
