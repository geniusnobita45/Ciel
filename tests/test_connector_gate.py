"""Phase 8 Tests: Connector Gate"""
import pytest
from connectors.connector_gate import ConnectorGate
from connectors.connector_models import (
    ConnectorAction, ConnectorRequest, ConnectorType, ConnectorVerdict,
)


def _req(ctype=ConnectorType.FILESYSTEM, action=ConnectorAction.MOVE, target="t",
         params=None, intent="", operator=False):
    return ConnectorRequest(
        connector_type=ctype, action=action, target=target,
        params=params or {}, intent=intent, operator_approved=operator,
    )


class TestAllowVerdict:
    def test_read_only_allowed(self):
        d = ConnectorGate.enforce(
            _req(action=ConnectorAction.READ_METADATA),
        )
        assert d.verdict == ConnectorVerdict.ALLOW

    def test_mutation_with_full_compliance(self):
        d = ConnectorGate.enforce(
            _req(action=ConnectorAction.MOVE),
            available_scopes=frozenset({"write"}),
            replay_ready=True,
        )
        assert d.verdict == ConnectorVerdict.ALLOW


class TestRefuseVerdict:
    def test_missing_permission(self):
        d = ConnectorGate.enforce(
            _req(action=ConnectorAction.MOVE),
            available_scopes=frozenset(),
        )
        assert d.verdict == ConnectorVerdict.REFUSE

    def test_missing_checkpoint_for_destructive(self):
        d = ConnectorGate.enforce(
            _req(action=ConnectorAction.QUARANTINE_DELETE),
            available_scopes=frozenset({"destructive"}),
            checkpoint_exists=False,
        )
        assert d.verdict == ConnectorVerdict.REFUSE

    def test_missing_rollback_for_destructive(self):
        d = ConnectorGate.enforce(
            _req(action=ConnectorAction.QUARANTINE_DELETE),
            available_scopes=frozenset({"destructive"}),
            checkpoint_exists=True,
            rollback_declared=False,
        )
        assert d.verdict == ConnectorVerdict.REFUSE


class TestBlockVerdict:
    def test_credential_safety_violation(self):
        d = ConnectorGate.enforce(
            _req(ConnectorType.VAULT, ConnectorAction.RETRIEVE_SCOPED_TOKEN,
                 params={"scope": "test"}),
            available_scopes=frozenset({"vault"}),
            credential_safe=False,
        )
        assert d.verdict == ConnectorVerdict.BLOCK

    def test_sandbox_violation(self):
        d = ConnectorGate.enforce(
            _req(ConnectorType.FILESYSTEM, ConnectorAction.MOVE, target="C:\\Windows\\system32"),
            available_scopes=frozenset({"write"}),
        )
        assert d.verdict == ConnectorVerdict.BLOCK


class TestEscalateVerdict:
    def test_recovery_path_unclear(self):
        d = ConnectorGate.enforce(
            _req(action=ConnectorAction.QUARANTINE_DELETE),
            available_scopes=frozenset({"destructive"}),
            checkpoint_exists=True,
            rollback_declared=True,
            recovery_path_clear=False,
            replay_ready=True,
        )
        assert d.verdict == ConnectorVerdict.ESCALATE

    def test_replay_not_ready_for_mutation(self):
        d = ConnectorGate.enforce(
            _req(action=ConnectorAction.QUARANTINE_DELETE),
            available_scopes=frozenset({"destructive"}),
            checkpoint_exists=True,
            rollback_declared=True,
            replay_ready=False,
        )
        # replay_not_ready triggers escalation or refuse
        assert d.verdict != ConnectorVerdict.ALLOW


class TestGateProperties:
    def test_frozen(self):
        d = ConnectorGate.enforce(_req(action=ConnectorAction.READ_METADATA))
        with pytest.raises(AttributeError):
            d.verdict = ConnectorVerdict.BLOCK

    def test_has_rationale(self):
        d = ConnectorGate.enforce(_req(action=ConnectorAction.READ_METADATA))
        assert d.rationale

    def test_deterministic(self):
        r = _req(action=ConnectorAction.READ_METADATA)
        d1 = ConnectorGate.enforce(r)
        d2 = ConnectorGate.enforce(r)
        assert d1.verdict == d2.verdict

    def test_triggers_listed_on_refusal(self):
        d = ConnectorGate.enforce(
            _req(action=ConnectorAction.MOVE), available_scopes=frozenset(),
        )
        assert len(d.triggers) > 0
