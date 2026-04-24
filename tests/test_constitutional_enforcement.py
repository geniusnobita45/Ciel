"""
Ciel — Phase 4.9 Tests: Constitutional Enforcement

Pure structural verification. No mocks. No IO.

Tests:
1. Registry integrity passes
2. No duplicate invariant IDs
3. All required invariants exist
4. Every invariant has enforcement points
5. Every invariant has test references
6. Every invariant has failure mode
7. Every invariant has detection strategy
8. No invalid severity values
9. No invalid law types
10. Critical failures are classified correctly
11. SUPREME invariants are mapped
12. Constitution drift detection
13. Enforcement files exist on disk
14. Test files referenced actually exist
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from architecture.enforcement import (
    ConstitutionalEnforcementRegistry,
    REQUIRED_INVARIANT_IDS,
    _VALID_SEVERITIES,
    _VALID_LAW_TYPES,
)

# Project root for file existence checks
_PROJECT_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def registry():
    return ConstitutionalEnforcementRegistry()


# ═════════════════════════════════════════════════════════════
# SECTION A — REGISTRY INTEGRITY
# ═════════════════════════════════════════════════════════════


class TestRegistryIntegrity:

    def test_registry_integrity_passes(self, registry):
        """Core gate: registry has zero violations."""
        violations = registry.validate_registry_integrity()
        assert violations == [], (
            "Constitutional registry violations:\n"
            + "\n".join(f"  {v.invariant_id}: {v.violation}" for v in violations)
        )

    def test_no_duplicate_invariant_ids(self, registry):
        """IDs must be unique across the entire registry."""
        all_inv = registry.get_all()
        ids = [inv.invariant_id for inv in all_inv]
        assert len(ids) == len(set(ids)), (
            f"Duplicate IDs: {[x for x in ids if ids.count(x) > 1]}"
        )

    def test_registry_is_non_empty(self, registry):
        assert len(registry.get_all()) > 0


# ═════════════════════════════════════════════════════════════
# SECTION B — REQUIRED INVARIANTS
# ═════════════════════════════════════════════════════════════


class TestRequiredInvariants:

    def test_all_required_invariants_exist(self, registry):
        """Every required invariant ID must be in the registry."""
        all_ids = {inv.invariant_id for inv in registry.get_all()}
        missing = REQUIRED_INVARIANT_IDS - all_ids
        assert missing == set(), (
            f"Missing required invariants: {sorted(missing)}"
        )

    @pytest.mark.parametrize("inv_id", sorted(REQUIRED_INVARIANT_IDS))
    def test_required_invariant_lookup(self, registry, inv_id):
        """Each required invariant must be retrievable by ID."""
        inv = registry.get_by_invariant(inv_id)
        assert inv is not None, f"Invariant {inv_id} not found"
        assert inv.invariant_id == inv_id


# ═════════════════════════════════════════════════════════════
# SECTION C — ENFORCEMENT COMPLETENESS
# ═════════════════════════════════════════════════════════════


class TestEnforcementCompleteness:

    def test_every_invariant_has_enforcing_files(self, registry):
        for inv in registry.get_all():
            assert inv.enforced_by_files, (
                f"{inv.invariant_id} has no enforced_by_files"
            )

    def test_every_invariant_has_enforcing_functions(self, registry):
        for inv in registry.get_all():
            assert inv.enforced_by_functions, (
                f"{inv.invariant_id} has no enforced_by_functions"
            )

    def test_every_invariant_has_test_references(self, registry):
        for inv in registry.get_all():
            assert inv.verified_by_tests, (
                f"{inv.invariant_id} has no verified_by_tests"
            )

    def test_every_invariant_has_failure_mode(self, registry):
        for inv in registry.get_all():
            assert inv.failure_mode_if_broken.strip(), (
                f"{inv.invariant_id} has blank failure_mode_if_broken"
            )

    def test_every_invariant_has_detection_strategy(self, registry):
        for inv in registry.get_all():
            assert inv.detection_strategy.strip(), (
                f"{inv.invariant_id} has blank detection_strategy"
            )

    def test_every_invariant_has_description(self, registry):
        for inv in registry.get_all():
            assert inv.description.strip(), (
                f"{inv.invariant_id} has blank description"
            )

    def test_every_invariant_has_title(self, registry):
        for inv in registry.get_all():
            assert inv.title.strip(), (
                f"{inv.invariant_id} has blank title"
            )


# ═════════════════════════════════════════════════════════════
# SECTION D — SEVERITY CLASSIFICATION
# ═════════════════════════════════════════════════════════════


class TestSeverityClassification:

    def test_no_invalid_severity(self, registry):
        for inv in registry.get_all():
            assert inv.severity in _VALID_SEVERITIES, (
                f"{inv.invariant_id} has invalid severity: {inv.severity}"
            )

    def test_no_invalid_law_type(self, registry):
        for inv in registry.get_all():
            assert inv.law_type in _VALID_LAW_TYPES, (
                f"{inv.invariant_id} has invalid law_type: {inv.law_type}"
            )

    def test_critical_failures_are_mapped(self, registry):
        cfs = registry.get_critical_failures()
        cf_ids = {inv.invariant_id for inv in cfs}
        expected = {"CF-04", "CF-07", "CF-08", "CF-10"}
        assert expected.issubset(cf_ids), (
            f"Missing critical failures: {expected - cf_ids}"
        )

    def test_supreme_invariants_exist(self, registry):
        supremes = registry.get_supreme()
        assert len(supremes) >= 5, (
            f"Expected at least 5 SUPREME invariants, got {len(supremes)}"
        )

    def test_supreme_ids_include_core(self, registry):
        supreme_ids = {inv.invariant_id for inv in registry.get_supreme()}
        core = {"INV-04", "INV-05", "INV-11", "CF-04", "H1", "H2"}
        missing = core - supreme_ids
        assert missing == set(), (
            f"Core SUPREME invariants missing: {sorted(missing)}"
        )


# ═════════════════════════════════════════════════════════════
# SECTION E — DRIFT DETECTION (FILES EXIST)
# ═════════════════════════════════════════════════════════════


class TestDriftDetection:

    def test_enforcement_files_exist(self, registry):
        """Every file referenced in enforced_by_files must exist."""
        missing = []
        for inv in registry.get_all():
            for f in inv.enforced_by_files:
                path = _PROJECT_ROOT / f
                if not path.exists():
                    missing.append(f"{inv.invariant_id}: {f}")
        assert missing == [], (
            "Enforcement files missing from disk:\n"
            + "\n".join(f"  {m}" for m in missing)
        )

    def test_test_files_exist(self, registry):
        """Every test file referenced must exist."""
        missing = []
        for inv in registry.get_all():
            for t in inv.verified_by_tests:
                # Extract file path from test reference
                test_file = t.split("::")[0]
                path = _PROJECT_ROOT / test_file
                if not path.exists():
                    missing.append(f"{inv.invariant_id}: {test_file}")
        assert missing == [], (
            "Test files missing from disk:\n"
            + "\n".join(f"  {m}" for m in missing)
        )

    def test_no_stale_enforcement_references(self, registry):
        """All referenced enforcement files should be non-empty."""
        empty = []
        for inv in registry.get_all():
            for f in inv.enforced_by_files:
                path = _PROJECT_ROOT / f
                if path.exists() and path.stat().st_size == 0:
                    empty.append(f"{inv.invariant_id}: {f}")
        assert empty == [], (
            "Empty enforcement files (stale references):\n"
            + "\n".join(f"  {e}" for e in empty)
        )


# ═════════════════════════════════════════════════════════════
# SECTION F — IMMUTABILITY
# ═════════════════════════════════════════════════════════════


class TestImmutability:

    def test_invariant_is_frozen(self, registry):
        """ConstitutionalInvariant must be immutable."""
        inv = registry.get_all()[0]
        with pytest.raises(AttributeError):
            inv.severity = "LOW"  # type: ignore

    def test_registry_count_stable(self, registry):
        """Registry must have exactly the expected number of invariants."""
        count = len(registry.get_all())
        assert count == len(REQUIRED_INVARIANT_IDS), (
            f"Registry has {count} invariants but {len(REQUIRED_INVARIANT_IDS)} required"
        )
