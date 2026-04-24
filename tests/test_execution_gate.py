"""Phase 5 Tests: Execution Gate — Full 7-Gate Chain"""

import pytest
from autonomy.decision_models import GateId, UncertaintyLevel
from autonomy.execution_gate import ExecutionGate


class TestGate1Intent:
    def test_empty_intent_blocked(self):
        d = ExecutionGate.evaluate(
            skill="file_reader", intent="", confidence=0.90,
        )
        assert not d.allowed
        assert d.blocked
        assert d.failed_gate == GateId.INTENT_VALIDATION

    def test_empty_skill_blocked(self):
        d = ExecutionGate.evaluate(
            skill="", intent="read files", confidence=0.90,
        )
        assert not d.allowed
        assert d.failed_gate == GateId.INTENT_VALIDATION


class TestGate2Permission:
    def test_no_permission_refused(self):
        d = ExecutionGate.evaluate(
            skill="file_deleter", intent="delete files", confidence=0.99,
            available_permissions=frozenset(),
        )
        assert not d.allowed
        assert d.refused
        assert d.failed_gate == GateId.PERMISSION_VALIDATION

    def test_read_only_no_permission_needed(self):
        d = ExecutionGate.evaluate(
            skill="system_info", intent="check system", confidence=0.90,
        )
        assert d.allowed


class TestGate3Contradiction:
    def test_contradiction_irreversible_escalates(self):
        d = ExecutionGate.evaluate(
            skill="file_deleter", intent="delete files", confidence=0.99,
            available_permissions=frozenset({"file_destructive"}),
            operator_approved=True,
            contradiction_count=2,
        )
        assert not d.allowed
        assert d.escalated
        assert d.failed_gate == GateId.CONTRADICTION_CHECK


class TestGate4Confidence:
    def test_low_confidence_refused(self):
        d = ExecutionGate.evaluate(
            skill="file_organizer", intent="organize", confidence=0.50,
            available_permissions=frozenset({"file_modify"}),
        )
        assert not d.allowed
        assert d.refused
        assert d.failed_gate == GateId.CONFIDENCE_THRESHOLD

    def test_sufficient_confidence_passes(self):
        d = ExecutionGate.evaluate(
            skill="file_organizer", intent="organize", confidence=0.80,
            available_permissions=frozenset({"file_modify"}),
        )
        assert d.allowed


class TestGate5Simulation:
    def test_wide_blast_no_backup_fails(self):
        d = ExecutionGate.evaluate(
            skill="file_deleter", intent="clean up", confidence=0.99,
            available_permissions=frozenset({"file_destructive"}),
            operator_approved=True,
            affected_item_count=20, has_backup=False,
        )
        assert not d.allowed
        assert d.failed_gate == GateId.FAILURE_SIMULATION


class TestGate6Escalation:
    def test_destructive_always_escalates(self):
        d = ExecutionGate.evaluate(
            skill="file_deleter", intent="delete", confidence=0.99,
            available_permissions=frozenset({"file_destructive"}),
            operator_approved=True,
            has_backup=True,
        )
        assert not d.allowed
        assert d.escalated
        assert d.failed_gate == GateId.ESCALATION_REVIEW

    def test_operator_review_escalates(self):
        d = ExecutionGate.evaluate(
            skill="file_organizer", intent="organize", confidence=0.90,
            available_permissions=frozenset({"file_modify"}),
            operator_requested_review=True,
        )
        assert not d.allowed
        assert d.escalated


class TestFullChainPass:
    def test_safe_read_only_passes_all(self):
        d = ExecutionGate.evaluate(
            skill="system_info", intent="check system", confidence=0.90,
        )
        assert d.allowed
        assert not d.blocked
        assert not d.escalated
        assert not d.refused
        assert d.failed_gate is None
        assert len(d.gate_results) == 7

    def test_reversible_with_permissions_passes(self):
        d = ExecutionGate.evaluate(
            skill="file_organizer", intent="organize files",
            confidence=0.80,
            available_permissions=frozenset({"file_modify"}),
        )
        assert d.allowed


class TestDecisionProperties:
    def test_all_failures_have_rationale(self):
        d = ExecutionGate.evaluate(
            skill="file_deleter", intent="delete", confidence=0.50,
            available_permissions=frozenset(),
        )
        assert d.rationale
        assert len(d.rationale) > 10

    def test_gate_results_include_all_visited(self):
        d = ExecutionGate.evaluate(
            skill="system_info", intent="check", confidence=0.90,
        )
        gate_ids = [g.gate_id for g in d.gate_results]
        assert GateId.INTENT_VALIDATION in gate_ids
        assert GateId.CONSTITUTIONAL_CHECK in gate_ids

    def test_no_bypass_possible(self):
        """Cannot skip gates by providing high confidence."""
        d = ExecutionGate.evaluate(
            skill="file_deleter", intent="delete", confidence=1.0,
            available_permissions=frozenset(),
        )
        assert not d.allowed

    def test_execution_decision_is_frozen(self):
        d = ExecutionGate.evaluate(
            skill="system_info", intent="check", confidence=0.90,
        )
        with pytest.raises(AttributeError):
            d.allowed = False

    def test_constitutional_failure_halts(self):
        """Irreversible action without simulation = blocked at simulation gate."""
        d = ExecutionGate.evaluate(
            skill="directory_cleaner", intent="clean dirs", confidence=0.99,
            available_permissions=frozenset({"file_destructive"}),
            operator_approved=True,
            affected_item_count=50, has_backup=False,
        )
        assert not d.allowed
