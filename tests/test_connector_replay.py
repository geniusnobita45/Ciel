"""Phase 8 Tests: Connector Replay"""
import pytest
from connectors.connector_replay import ConnectorReplay
from connectors.connector_models import (
    ConnectorAction, ConnectorClassification, ConnectorRequest,
    ConnectorRiskLevel, ConnectorType,
)


def _req():
    return ConnectorRequest(connector_type=ConnectorType.FILESYSTEM,
                            action=ConnectorAction.MOVE, target="t")

def _cls(requires_replay=True):
    return ConnectorClassification(
        connector_type=ConnectorType.FILESYSTEM, action=ConnectorAction.MOVE,
        risk_level=ConnectorRiskLevel.REVERSIBLE_MUTATION,
        requires_checkpoint=False, requires_rollback_declaration=False,
        requires_replay_capture=requires_replay, requires_permission=True,
        rationale="test",
    )


class TestReplayCapture:
    def test_captures_full_replay(self):
        r = ConnectorReplay.capture(_req(), _cls(), {"a": 1}, {"b": 2}, "move a b")
        assert r.pre_state == {"a": 1}
        assert r.post_state == {"b": 2}
        assert r.command_issued == "move a b"

    def test_captures_side_effects(self):
        r = ConnectorReplay.capture(_req(), _cls(),
                                     external_side_effects=("webhook_sent",))
        assert "webhook_sent" in r.external_side_effects


class TestReplayRequired:
    def test_mutation_requires_replay(self):
        assert ConnectorReplay.is_required(_cls(True))

    def test_read_only_no_replay(self):
        assert not ConnectorReplay.is_required(_cls(False))


class TestReplayCompleteness:
    def test_complete_replay(self):
        r = ConnectorReplay.capture(_req(), _cls(), {"a": 1}, {"b": 2}, "cmd")
        valid, missing = ConnectorReplay.validate_completeness(r)
        assert valid

    def test_incomplete_no_trace(self):
        r = ConnectorReplay.capture(_req(), _cls())
        valid, missing = ConnectorReplay.validate_completeness(r)
        assert not valid
        assert len(missing) > 0


class TestProperties:
    def test_frozen(self):
        r = ConnectorReplay.capture(_req(), _cls(), command_issued="x")
        with pytest.raises(AttributeError):
            r.command_issued = "hacked"

    def test_has_rationale(self):
        r = ConnectorReplay.capture(_req(), _cls(), command_issued="x")
        assert r.rationale
