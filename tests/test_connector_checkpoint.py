"""Phase 8 Tests: Connector Checkpoint"""
import pytest
from connectors.connector_checkpoint import ConnectorCheckpointManager
from connectors.connector_models import (
    ConnectorAction, ConnectorClassification, ConnectorRequest,
    ConnectorRiskLevel, ConnectorType,
)


def _req():
    return ConnectorRequest(connector_type=ConnectorType.FILESYSTEM,
                            action=ConnectorAction.QUARANTINE_DELETE, target="t")

def _cls(requires_cp=True):
    return ConnectorClassification(
        connector_type=ConnectorType.FILESYSTEM,
        action=ConnectorAction.QUARANTINE_DELETE,
        risk_level=ConnectorRiskLevel.DESTRUCTIVE,
        requires_checkpoint=requires_cp, requires_rollback_declaration=True,
        requires_replay_capture=True, requires_permission=True, rationale="test",
    )


class TestCheckpointCreation:
    def test_creates_with_id(self):
        cp = ConnectorCheckpointManager.create(_req(), _cls(), {"exists": True})
        assert cp.checkpoint_id.startswith("cp-")

    def test_restorable_with_prestate(self):
        cp = ConnectorCheckpointManager.create(_req(), _cls(), {"exists": True})
        assert cp.restorable

    def test_not_restorable_without_prestate(self):
        cp = ConnectorCheckpointManager.create(_req(), _cls())
        assert not cp.restorable


class TestCheckpointValidation:
    def test_valid_checkpoint(self):
        cp = ConnectorCheckpointManager.create(_req(), _cls(), {"x": 1})
        valid, msg = ConnectorCheckpointManager.validate(cp)
        assert valid

    def test_invalid_checkpoint(self):
        from connectors.connector_models import ConnectorCheckpoint
        cp = ConnectorCheckpoint(checkpoint_id="cp-1", connector_type=ConnectorType.FILESYSTEM,
                                 valid=False)
        valid, msg = ConnectorCheckpointManager.validate(cp)
        assert not valid

    def test_not_restorable_fails(self):
        cp = ConnectorCheckpointManager.create(_req(), _cls())
        valid, msg = ConnectorCheckpointManager.validate(cp)
        assert not valid


class TestRequirements:
    def test_destructive_requires_checkpoint(self):
        assert ConnectorCheckpointManager.is_required(_cls(True))

    def test_read_only_no_checkpoint(self):
        assert not ConnectorCheckpointManager.is_required(_cls(False))


class TestProperties:
    def test_frozen(self):
        cp = ConnectorCheckpointManager.create(_req(), _cls(), {"x": 1})
        with pytest.raises(AttributeError):
            cp.valid = False
