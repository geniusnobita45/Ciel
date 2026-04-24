"""Phase 8 Tests: Connector Integration — Full Pipeline"""
import pytest
from connectors.connector_gate import ConnectorGate
from connectors.connector_router import ConnectorRouter
from connectors.connector_checkpoint import ConnectorCheckpointManager
from connectors.connector_replay import ConnectorReplay
from connectors.connector_audit import ConnectorAudit
from connectors.connector_sandbox import ConnectorSandbox
from connectors.filesystem_connector import FilesystemConnector
from connectors.shell_connector import ShellConnector
from connectors.email_connector import EmailConnector
from connectors.vault_connector import VaultConnector
from connectors.api_connector import ApiConnector
from connectors.connector_models import (
    ConnectorAction, ConnectorRequest, ConnectorType, ConnectorVerdict,
)


def _req(ctype, action, target="t", params=None, intent="", operator=False):
    return ConnectorRequest(connector_type=ctype, action=action, target=target,
                            params=params or {}, intent=intent, operator_approved=operator)


class TestFullFilesystemPipeline:
    def test_move_end_to_end(self):
        req = _req(ConnectorType.FILESYSTEM, ConnectorAction.MOVE,
                    "C:\\Users\\test.txt", {"destination": "C:\\Users\\moved.txt"})
        # Gate
        decision = ConnectorGate.enforce(req, frozenset({"write"}), replay_ready=True)
        assert decision.verdict == ConnectorVerdict.ALLOW
        # Execute
        result = FilesystemConnector.execute(req)
        assert result.executed
        # Audit
        cls = ConnectorRouter.classify(req)
        audit = ConnectorAudit.record(req, cls, decision, result)
        valid, _ = ConnectorAudit.validate_completeness(audit)
        assert valid


class TestFullShellPipeline:
    def test_allowlisted_end_to_end(self):
        req = _req(ConnectorType.SHELL, ConnectorAction.EXECUTE_ALLOWLISTED,
                    params={"command": "git status"})
        decision = ConnectorGate.enforce(
            req, frozenset({"destructive"}), operator_approved=True,
            checkpoint_exists=True, rollback_declared=True, replay_ready=True,
        )
        assert decision.verdict == ConnectorVerdict.ALLOW
        result = ShellConnector.execute(req)
        assert result.executed

    def test_blocked_command_pipeline(self):
        req = _req(ConnectorType.SHELL, ConnectorAction.EXECUTE_ALLOWLISTED,
                    params={"command": "format C:"})
        decision = ConnectorGate.enforce(req, frozenset({"destructive"}),
                                          operator_approved=True, checkpoint_exists=True,
                                          rollback_declared=True, replay_ready=True)
        # Sandbox should block
        assert decision.verdict == ConnectorVerdict.BLOCK


class TestFullEmailPipeline:
    def test_send_requires_all_approvals(self):
        req = _req(ConnectorType.EMAIL, ConnectorAction.SEND_EMAIL, "user@x.com")
        decision = ConnectorGate.enforce(req, frozenset({"external"}))
        assert decision.verdict != ConnectorVerdict.ALLOW

    def test_send_with_full_approval(self):
        req = _req(ConnectorType.EMAIL, ConnectorAction.SEND_EMAIL,
                    "user@x.com", operator=True)
        decision = ConnectorGate.enforce(
            req, frozenset({"external"}), operator_approved=True,
            checkpoint_exists=True, rollback_declared=True, replay_ready=True,
        )
        assert decision.verdict == ConnectorVerdict.ALLOW


class TestCheckpointReplayIntegration:
    def test_checkpoint_created_for_destructive(self):
        req = _req(ConnectorType.FILESYSTEM, ConnectorAction.QUARANTINE_DELETE, "file.txt")
        cls = ConnectorRouter.classify(req)
        assert ConnectorCheckpointManager.is_required(cls)
        cp = ConnectorCheckpointManager.create(req, cls, {"exists": True})
        valid, msg = ConnectorCheckpointManager.validate(cp)
        assert valid

    def test_replay_captured_for_mutation(self):
        req = _req(ConnectorType.FILESYSTEM, ConnectorAction.MOVE, "file.txt")
        cls = ConnectorRouter.classify(req)
        assert ConnectorReplay.is_required(cls)
        replay = ConnectorReplay.capture(req, cls, {"a": 1}, {"b": 2}, "move a b")
        valid, missing = ConnectorReplay.validate_completeness(replay)
        assert valid


class TestGateRefusesPipeline:
    def test_no_permission_no_execution(self):
        req = _req(ConnectorType.FILESYSTEM, ConnectorAction.MOVE, "test.txt")
        decision = ConnectorGate.enforce(req, frozenset())
        assert decision.verdict == ConnectorVerdict.REFUSE

    def test_sandbox_violation_blocks(self):
        req = _req(ConnectorType.FILESYSTEM, ConnectorAction.MOVE, "C:\\Windows\\test.dll")
        decision = ConnectorGate.enforce(req, frozenset({"write"}))
        assert decision.verdict == ConnectorVerdict.BLOCK
