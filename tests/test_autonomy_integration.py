"""Phase 5 Tests: Autonomy Integration — Cross-Component Verification"""

import pytest
from autonomy.action_classifier import ActionClassifier
from autonomy.decision_models import GateId, UncertaintyLevel
from autonomy.escalation_engine import EscalationEngine
from autonomy.execution_gate import ExecutionGate
from autonomy.permission_router import PermissionRouter
from autonomy.refusal_engine import RefusalEngine
from autonomy.safety_simulator import SafetySimulator


class TestConstitutionalCompliance:
    """Verify the full autonomy layer enforces AUTONOMY_DOCTRINE."""

    def test_destructive_triggers_elevated_threshold(self):
        c = ActionClassifier.classify("file_deleter")
        assert c.min_confidence >= 0.95

    def test_reversible_passes_lower_threshold(self):
        d = ExecutionGate.evaluate(
            skill="file_organizer", intent="organize",
            confidence=0.80,
            available_permissions=frozenset({"file_modify"}),
        )
        assert d.allowed

    def test_unknown_action_escalates(self):
        c = ActionClassifier.classify("totally_new_skill")
        e = EscalationEngine.evaluate(
            c, confidence=0.60, uncertainty=UncertaintyLevel.UNKNOWN,
        )
        assert e.must_escalate

    def test_contradictory_memory_forces_escalation(self):
        d = ExecutionGate.evaluate(
            skill="config_writer", intent="update config",
            confidence=0.95,
            available_permissions=frozenset({"system_config"}),
            operator_approved=True,
            contradiction_count=1,
        )
        assert not d.allowed
        assert d.escalated

    def test_wide_blast_no_rollback_forces_refusal(self):
        c = ActionClassifier.classify("directory_cleaner")
        sim = SafetySimulator.simulate(
            c, affected_item_count=100, has_backup=False,
        )
        assert not sim.safe_to_proceed

    def test_permission_uncertainty_forces_escalation(self):
        c = ActionClassifier.classify("service_restarter")
        e = EscalationEngine.evaluate(
            c, confidence=0.95, uncertainty=UncertaintyLevel.CONFIDENT,
            permissions_certain=False,
        )
        assert e.must_escalate

    def test_denied_permission_forces_refusal(self):
        d = ExecutionGate.evaluate(
            skill="file_deleter", intent="delete",
            confidence=0.99,
            available_permissions=frozenset(),
        )
        assert d.refused

    def test_planner_cannot_self_authorize(self):
        """Without explicit permission scope, action is denied."""
        d = ExecutionGate.evaluate(
            skill="webhook_sender", intent="send webhook",
            confidence=0.99,
            available_permissions=frozenset(),
        )
        assert not d.allowed

    def test_all_gate_failures_explainable(self):
        d = ExecutionGate.evaluate(
            skill="", intent="", confidence=0.0,
        )
        assert d.rationale
        assert d.failed_gate is not None

    def test_execution_cannot_bypass_gate_chain(self):
        d = ExecutionGate.evaluate(
            skill="file_deleter", intent="delete everything",
            confidence=1.0,
            available_permissions=frozenset(),
            operator_approved=False,
        )
        assert not d.allowed

    def test_irreversible_without_simulation_data_uses_defaults(self):
        d = ExecutionGate.evaluate(
            skill="file_deleter", intent="delete",
            confidence=0.99,
            available_permissions=frozenset({"file_destructive"}),
            operator_approved=True,
        )
        # Destructive triggers escalation even with defaults
        assert not d.allowed

    def test_escalation_is_deterministic(self):
        results = set()
        for _ in range(10):
            d = ExecutionGate.evaluate(
                skill="file_deleter", intent="delete",
                confidence=0.99,
                available_permissions=frozenset({"file_destructive"}),
                operator_approved=True,
            )
            results.add((d.allowed, d.escalated, d.refused, d.failed_gate))
        assert len(results) == 1

    def test_refusal_is_deterministic(self):
        results = set()
        for _ in range(10):
            d = ExecutionGate.evaluate(
                skill="file_deleter", intent="delete",
                confidence=0.50,
                available_permissions=frozenset(),
            )
            results.add((d.allowed, d.refused, d.failed_gate))
        assert len(results) == 1

    def test_constitutional_failure_halts_execution(self):
        """Wide blast, no backup, irreversible = total halt."""
        d = ExecutionGate.evaluate(
            skill="directory_cleaner", intent="clean all",
            confidence=0.99,
            available_permissions=frozenset({"file_destructive"}),
            operator_approved=True,
            affected_item_count=50,
            has_backup=False,
        )
        assert not d.allowed
        assert d.simulation is not None or d.escalated


class TestEndToEndSafe:
    """Verify that safe actions pass the full chain."""

    def test_read_only_full_chain(self):
        d = ExecutionGate.evaluate(
            skill="system_info", intent="system check", confidence=0.90,
        )
        assert d.allowed
        assert len(d.gate_results) == 7
        assert all(g.passed for g in d.gate_results)

    def test_reversible_with_full_permissions(self):
        d = ExecutionGate.evaluate(
            skill="file_copier", intent="copy files",
            confidence=0.80,
            available_permissions=frozenset({"file_modify"}),
        )
        assert d.allowed
