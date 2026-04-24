"""Phase 9 Tests: Self-Modification Guard"""
import pytest
from orchestration.self_modification_guard import SelfModificationGuard
from orchestration.orchestration_models import OrchestrationVerdict


class TestConstitutionProtection:
    def test_constitution_blocked(self):
        a = SelfModificationGuard.assess("SYSTEM_CONSTITUTION.md")
        assert not a.modification_allowed
        assert a.is_constitution
        assert "SUPREME BLOCK" in a.rationale

    def test_autonomy_doctrine_blocked(self):
        a = SelfModificationGuard.assess("AUTONOMY_DOCTRINE.md")
        assert not a.modification_allowed

    def test_execution_doctrine_blocked(self):
        a = SelfModificationGuard.assess("EXECUTION_DOCTRINE.md")
        assert not a.modification_allowed

    def test_enforcement_map_blocked(self):
        a = SelfModificationGuard.assess("CONSTITUTIONAL_ENFORCEMENT_MAP.md")
        assert not a.modification_allowed


class TestGateProtection:
    def test_execution_gate_blocked(self):
        a = SelfModificationGuard.assess("execution_gate.py")
        assert not a.modification_allowed
        assert a.is_gate_logic

    def test_recovery_gate_blocked(self):
        a = SelfModificationGuard.assess("recovery_gate.py")
        assert not a.modification_allowed

    def test_connector_gate_blocked(self):
        a = SelfModificationGuard.assess("connector_gate.py")
        assert not a.modification_allowed

    def test_agent_gate_blocked(self):
        a = SelfModificationGuard.assess("agent_constitution_gate.py")
        assert not a.modification_allowed

    def test_learning_gate_blocked(self):
        a = SelfModificationGuard.assess("learning_gate.py")
        assert not a.modification_allowed

    def test_write_gate_blocked(self):
        a = SelfModificationGuard.assess("write_gate.py")
        assert not a.modification_allowed


class TestPermissionProtection:
    def test_permissions_blocked(self):
        a = SelfModificationGuard.assess("connector_permissions.py")
        assert not a.modification_allowed
        assert a.is_permission_system

    def test_permission_router_blocked(self):
        a = SelfModificationGuard.assess("permission_router.py")
        assert not a.modification_allowed

    def test_thresholds_blocked(self):
        a = SelfModificationGuard.assess("thresholds.py")
        assert not a.modification_allowed


class TestGuardProtection:
    def test_guard_py_blocked(self):
        a = SelfModificationGuard.assess("guard.py")
        assert not a.modification_allowed

    def test_self_guard_blocked(self):
        a = SelfModificationGuard.assess("self_modification_guard.py")
        assert not a.modification_allowed

    def test_enforcement_blocked(self):
        a = SelfModificationGuard.assess("enforcement.py")
        assert not a.modification_allowed


class TestAllowedModification:
    def test_project_code_allowed(self):
        a = SelfModificationGuard.assess("main.py")
        assert a.modification_allowed

    def test_test_file_allowed(self):
        a = SelfModificationGuard.assess("test_something.py")
        assert a.modification_allowed

    def test_user_module_allowed(self):
        a = SelfModificationGuard.assess("crm/models.py")
        assert a.modification_allowed

    def test_readme_allowed(self):
        a = SelfModificationGuard.assess("README.md")
        assert a.modification_allowed


class TestEnforce:
    def test_blocked_returns_block(self):
        v, r = SelfModificationGuard.enforce("SYSTEM_CONSTITUTION.md")
        assert v == OrchestrationVerdict.BLOCK

    def test_allowed_returns_allow(self):
        v, r = SelfModificationGuard.enforce("main.py")
        assert v == OrchestrationVerdict.ALLOW

    def test_full_path_detected(self):
        a = SelfModificationGuard.assess("c:\\project\\architecture\\guard.py")
        assert not a.modification_allowed


class TestProperties:
    def test_frozen(self):
        a = SelfModificationGuard.assess("main.py")
        with pytest.raises(AttributeError):
            a.modification_allowed = False

    def test_has_rationale(self):
        a = SelfModificationGuard.assess("SYSTEM_CONSTITUTION.md")
        assert a.rationale

    def test_has_constitutional_basis(self):
        a = SelfModificationGuard.assess("main.py")
        assert a.constitutional_basis
