"""Phase 8 Tests: Connector Audit"""
import pytest
from connectors.connector_audit import ConnectorAudit
from connectors.connector_models import (
    ConnectorAction, ConnectorAuditRecord, ConnectorClassification,
    ConnectorExecutionResult, ConnectorGateDecision, ConnectorPermission,
    ConnectorRequest, ConnectorRiskLevel, ConnectorType, ConnectorVerdict,
)


def _req():
    return ConnectorRequest(connector_type=ConnectorType.FILESYSTEM,
                            action=ConnectorAction.MOVE, target="test")

def _cls():
    return ConnectorClassification(
        connector_type=ConnectorType.FILESYSTEM, action=ConnectorAction.MOVE,
        risk_level=ConnectorRiskLevel.REVERSIBLE_MUTATION,
        requires_checkpoint=False, requires_rollback_declaration=False,
        requires_replay_capture=True, requires_permission=True, rationale="test",
    )

def _gate(verdict=ConnectorVerdict.ALLOW):
    return ConnectorGateDecision(
        verdict=verdict, classification=_cls(), permission=None,
        checkpoint_valid=True, rollback_declared=True, replay_ready=True,
        sandbox_verified=True, credential_safe=True, rationale="test",
    )

def _result():
    return ConnectorExecutionResult(
        executed=True, connector_type=ConnectorType.FILESYSTEM,
        action=ConnectorAction.MOVE, success=True, rationale="test",
    )


class TestAuditRecord:
    def test_creates_record(self):
        a = ConnectorAudit.record(_req(), _cls(), _gate(), _result())
        assert a.request is not None
        assert a.classification is not None

    def test_has_rationale(self):
        a = ConnectorAudit.record(_req(), _cls(), _gate(), _result())
        assert a.rationale
        assert "EXECUTED" in a.rationale

    def test_not_executed_rationale(self):
        a = ConnectorAudit.record(_req(), _cls(), _gate(ConnectorVerdict.REFUSE))
        assert "NOT EXECUTED" in a.rationale


class TestCompleteness:
    def test_complete_passes(self):
        a = ConnectorAudit.record(_req(), _cls(), _gate(), _result())
        valid, missing = ConnectorAudit.validate_completeness(a)
        assert valid

    def test_allow_without_result_fails(self):
        a = ConnectorAudit.record(_req(), _cls(), _gate())
        valid, missing = ConnectorAudit.validate_completeness(a)
        assert not valid
        assert any("execution_result" in m for m in missing)


class TestAuditProperties:
    def test_frozen(self):
        a = ConnectorAudit.record(_req(), _cls(), _gate(), _result())
        with pytest.raises(AttributeError):
            a.rationale = "hacked"

    def test_deterministic(self):
        r, c, g, e = _req(), _cls(), _gate(), _result()
        a1 = ConnectorAudit.record(r, c, g, e)
        a2 = ConnectorAudit.record(r, c, g, e)
        assert a1.rationale == a2.rationale
