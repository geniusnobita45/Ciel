"""
Ciel — Phase 4.10 Tests: Constitutional Guard

Pure deterministic tests. No mocks. No IO.
Tests: bounds, read-only, fork detection, symmetry,
exception integrity, registry sync, determinism.
"""

from __future__ import annotations

import pytest

from architecture.exceptions import (
    ConstitutionalViolation,
    CriticalViolation,
    ForbiddenBehaviorViolation,
    HighSeverityViolation,
    InvariantViolation,
)
from architecture.guard import ConstitutionalGuard


# ═══════════════════════════════════════════════════════════
# A — INVARIANT ENFORCEMENT (BOUNDS)
# ═══════════════════════════════════════════════════════════


class TestBoundsEnforcement:

    def test_confidence_above_1_raises(self):
        with pytest.raises(CriticalViolation) as exc:
            ConstitutionalGuard.enforce_bounds(1.01, 0.0, 1.0, "H2")
        assert exc.value.invariant_id == "H2"
        assert "exceeds maximum" in str(exc.value)

    def test_confidence_below_0_raises(self):
        with pytest.raises(CriticalViolation) as exc:
            ConstitutionalGuard.enforce_bounds(-0.01, 0.0, 1.0, "H2")
        assert exc.value.invariant_id == "H2"
        assert "below minimum" in str(exc.value)

    def test_confidence_at_1_passes(self):
        result = ConstitutionalGuard.enforce_bounds(1.0, 0.0, 1.0, "H2")
        assert result == 1.0

    def test_confidence_at_0_passes(self):
        result = ConstitutionalGuard.enforce_bounds(0.0, 0.0, 1.0, "H2")
        assert result == 0.0

    def test_confidence_mid_range_passes(self):
        result = ConstitutionalGuard.enforce_bounds(0.5, 0.0, 1.0, "H2")
        assert result == 0.5

    def test_bounds_context_includes_values(self):
        with pytest.raises(CriticalViolation) as exc:
            ConstitutionalGuard.enforce_bounds(2.0, 0.0, 1.0, "H2")
        assert exc.value.context["value"] == 2.0
        assert exc.value.context["max"] == 1.0


# ═══════════════════════════════════════════════════════════
# B — VALIDATE INVARIANT
# ═══════════════════════════════════════════════════════════


class TestValidateInvariant:

    def test_true_condition_passes(self):
        # Should not raise
        ConstitutionalGuard.validate_invariant("INV-04", True)

    def test_false_condition_raises(self):
        with pytest.raises(ConstitutionalViolation):
            ConstitutionalGuard.validate_invariant("INV-04", False)

    def test_violation_includes_invariant_id(self):
        with pytest.raises(ConstitutionalViolation) as exc:
            ConstitutionalGuard.validate_invariant("INV-05", False)
        assert exc.value.invariant_id == "INV-05"

    def test_violation_includes_severity_from_registry(self):
        with pytest.raises(ConstitutionalViolation) as exc:
            ConstitutionalGuard.validate_invariant("INV-04", False)
        assert exc.value.severity == "SUPREME"

    def test_forbidden_behavior_raises_correct_type(self):
        with pytest.raises(ForbiddenBehaviorViolation):
            ConstitutionalGuard.validate_invariant("FB-11", False)

    def test_high_severity_raises_correct_type(self):
        with pytest.raises(HighSeverityViolation):
            ConstitutionalGuard.validate_invariant("INV-14", False)

    def test_context_passed_through(self):
        ctx = {"operation": "test_read"}
        with pytest.raises(ConstitutionalViolation) as exc:
            ConstitutionalGuard.validate_invariant(
                "INV-04", False, ctx,
            )
        assert exc.value.context["operation"] == "test_read"

    def test_unmapped_invariant_still_raises(self):
        with pytest.raises(ConstitutionalViolation):
            ConstitutionalGuard.validate_invariant("UNKNOWN-99", False)


# ═══════════════════════════════════════════════════════════
# C — FORK DETECTION
# ═══════════════════════════════════════════════════════════


class TestForkDetection:

    def test_no_fork_passes(self):
        ConstitutionalGuard.assert_no_fork(None, "mem::1")

    def test_fork_detected_raises(self):
        with pytest.raises(CriticalViolation) as exc:
            ConstitutionalGuard.assert_no_fork("mem::1::v2", "mem::1")
        assert exc.value.invariant_id == "CF-04"
        assert "already superseded" in str(exc.value)

    def test_fork_context_includes_ids(self):
        with pytest.raises(CriticalViolation) as exc:
            ConstitutionalGuard.assert_no_fork("mem::1::v2", "mem::1")
        assert exc.value.context["memory_id"] == "mem::1"
        assert exc.value.context["superseded_by"] == "mem::1::v2"


# ═══════════════════════════════════════════════════════════
# D — SYMMETRY CHECK
# ═══════════════════════════════════════════════════════════


class TestSymmetryCheck:

    def test_symmetric_passes(self):
        ConstitutionalGuard.assert_symmetric_markers(
            "mem::a", "mem::b",
            markers_a=["mem::b"],
            markers_b=["mem::a"],
        )

    def test_asymmetric_a_has_b_only_raises(self):
        with pytest.raises(CriticalViolation) as exc:
            ConstitutionalGuard.assert_symmetric_markers(
                "mem::a", "mem::b",
                markers_a=["mem::b"],
                markers_b=[],
            )
        assert exc.value.invariant_id == "CF-07"

    def test_asymmetric_b_has_a_only_raises(self):
        with pytest.raises(CriticalViolation):
            ConstitutionalGuard.assert_symmetric_markers(
                "mem::a", "mem::b",
                markers_a=[],
                markers_b=["mem::a"],
            )

    def test_neither_has_marker_passes(self):
        ConstitutionalGuard.assert_symmetric_markers(
            "mem::a", "mem::b",
            markers_a=[],
            markers_b=[],
        )


# ═══════════════════════════════════════════════════════════
# E — EXCEPTION INTEGRITY
# ═══════════════════════════════════════════════════════════


class TestExceptionIntegrity:

    def test_critical_has_supreme_severity(self):
        exc = CriticalViolation("CF-04", "test")
        assert exc.severity == "SUPREME"
        assert exc.invariant_id == "CF-04"

    def test_high_severity_correct(self):
        exc = HighSeverityViolation("INV-14", "test")
        assert exc.severity == "HIGH"

    def test_invariant_violation_has_fields(self):
        exc = InvariantViolation("INV-08", "msg", "CRITICAL", {"k": "v"})
        assert exc.invariant_id == "INV-08"
        assert exc.severity == "CRITICAL"
        assert exc.context == {"k": "v"}

    def test_forbidden_behavior_default_supreme(self):
        exc = ForbiddenBehaviorViolation("FB-11", "msg")
        assert exc.severity == "SUPREME"

    def test_all_violations_are_exceptions(self):
        for cls in (
            CriticalViolation,
            HighSeverityViolation,
            InvariantViolation,
            ForbiddenBehaviorViolation,
        ):
            assert issubclass(cls, ConstitutionalViolation)
            assert issubclass(cls, Exception)

    def test_str_includes_severity_and_id(self):
        exc = CriticalViolation("CF-08", "Write gate bypass")
        s = str(exc)
        assert "SUPREME" in s
        assert "CF-08" in s


# ═══════════════════════════════════════════════════════════
# F — REGISTRY SYNC
# ═══════════════════════════════════════════════════════════


class TestRegistrySync:

    def test_guard_uses_registry_severity(self):
        """Guard pulls severity from registry, not hardcoded."""
        with pytest.raises(ConstitutionalViolation) as exc:
            ConstitutionalGuard.validate_invariant("H2", False)
        assert exc.value.severity == "SUPREME"

    def test_guard_uses_registry_failure_mode(self):
        with pytest.raises(ConstitutionalViolation) as exc:
            ConstitutionalGuard.validate_invariant("INV-11", False)
        assert "fork" in str(exc.value).lower() or "audit" in str(exc.value).lower()

    def test_critical_failure_maps_to_critical_exception(self):
        with pytest.raises(CriticalViolation):
            ConstitutionalGuard.validate_invariant("CF-04", False)


# ═══════════════════════════════════════════════════════════
# G — DETERMINISM
# ═══════════════════════════════════════════════════════════


class TestDeterminism:

    def test_same_violation_same_output(self):
        """Identical inputs produce identical exception."""
        results = []
        for _ in range(5):
            try:
                ConstitutionalGuard.enforce_bounds(2.0, 0.0, 1.0, "H2")
            except CriticalViolation as e:
                results.append((e.invariant_id, e.severity, str(e)))

        assert len(set(results)) == 1

    def test_same_invariant_same_exception(self):
        results = []
        for _ in range(5):
            try:
                ConstitutionalGuard.validate_invariant("INV-04", False)
            except ConstitutionalViolation as e:
                results.append((e.invariant_id, e.severity))

        assert len(set(results)) == 1


# ═══════════════════════════════════════════════════════════
# H — HALT ON CRITICAL
# ═══════════════════════════════════════════════════════════


class TestHaltOnCritical:

    def test_halt_re_raises(self):
        violation = CriticalViolation("CF-08", "bypass")
        with pytest.raises(CriticalViolation):
            ConstitutionalGuard.halt_on_critical(violation)

    def test_halt_preserves_context(self):
        violation = CriticalViolation(
            "CF-04", "fork", {"memory_id": "mem::1"},
        )
        with pytest.raises(CriticalViolation) as exc:
            ConstitutionalGuard.halt_on_critical(violation)
        assert exc.value.context["memory_id"] == "mem::1"
