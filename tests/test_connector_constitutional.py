"""Phase 8 Tests: Constitutional Connector Enforcement"""
import pytest
from connectors.connector_gate import ConnectorGate
from connectors.connector_router import ConnectorRouter
from connectors.connector_sandbox import ConnectorSandbox
from connectors.connector_permissions import ConnectorPermissions
from connectors.connector_checkpoint import ConnectorCheckpointManager
from connectors.connector_replay import ConnectorReplay
from connectors.connector_audit import ConnectorAudit
from connectors.filesystem_connector import FilesystemConnector
from connectors.process_connector import ProcessConnector
from connectors.shell_connector import ShellConnector
from connectors.browser_connector import BrowserConnector
from connectors.email_connector import EmailConnector
from connectors.api_connector import ApiConnector
from connectors.scheduler_connector import SchedulerConnector
from connectors.watcher_connector import WatcherConnector
from connectors.vault_connector import VaultConnector
from connectors.connector_models import (
    ConnectorAction, ConnectorRequest, ConnectorType, ConnectorVerdict,
)


class TestLAW01NoBypass:
    """LAW-01: No connector may bypass the gate."""

    def test_no_execute_methods_on_gate_components(self):
        forbidden = {"run", "dispatch", "invoke", "perform"}
        for cls in (ConnectorRouter, ConnectorGate, ConnectorPermissions,
                    ConnectorCheckpointManager, ConnectorReplay, ConnectorAudit):
            methods = [m for m in dir(cls) if not m.startswith("_")]
            for method in methods:
                assert not any(f in method.lower() for f in forbidden), (
                    f"{cls.__name__}.{method} has forbidden method"
                )

    def test_connectors_do_not_self_authorize(self):
        """Connectors do not call the gate internally — gate is external."""
        for cls in (FilesystemConnector, ProcessConnector, ShellConnector,
                    BrowserConnector, EmailConnector, ApiConnector,
                    SchedulerConnector, WatcherConnector, VaultConnector):
            methods = [m for m in dir(cls) if not m.startswith("_")]
            for method in methods:
                assert "gate" not in method.lower(), (
                    f"{cls.__name__}.{method} references gate — connectors must not self-authorize"
                )


class TestLAW02NotTrusted:
    """LAW-02: Every connector is untrusted by default."""

    def test_no_default_trust_in_permissions(self):
        cls = ConnectorRouter.classify(ConnectorRequest(
            connector_type=ConnectorType.FILESYSTEM,
            action=ConnectorAction.MOVE, target="x",
        ))
        p = ConnectorPermissions.validate(cls)
        assert not p.granted  # No scopes = no trust


class TestLAW03DestructiveRequiresProof:
    """LAW-03: Destructive actions require stronger proof."""

    def test_quarantine_delete_requires_checkpoint(self):
        cls = ConnectorRouter.classify(ConnectorRequest(
            connector_type=ConnectorType.FILESYSTEM,
            action=ConnectorAction.QUARANTINE_DELETE, target="x",
        ))
        assert cls.requires_checkpoint
        assert cls.requires_rollback_declaration

    def test_shell_execute_requires_checkpoint(self):
        cls = ConnectorRouter.classify(ConnectorRequest(
            connector_type=ConnectorType.SHELL,
            action=ConnectorAction.EXECUTE_ALLOWLISTED, target="x",
        ))
        assert cls.requires_checkpoint

    def test_send_email_requires_replay(self):
        cls = ConnectorRouter.classify(ConnectorRequest(
            connector_type=ConnectorType.EMAIL,
            action=ConnectorAction.SEND_EMAIL, target="x",
        ))
        assert cls.requires_replay_capture


class TestLAW04CredentialIsolation:
    """LAW-04: Credentials must never touch general memory."""

    def test_vault_returns_reference_only(self):
        r = VaultConnector.execute(ConnectorRequest(
            connector_type=ConnectorType.VAULT,
            action=ConnectorAction.RETRIEVE_SCOPED_TOKEN,
            target="key", params={"scope": "admin"},
        ))
        result_str = str(r.post_state).lower()
        for pattern in ("password", "secret_value", "raw_key", "private_key"):
            assert pattern not in result_str

    def test_credential_leak_detected(self):
        assert VaultConnector.check_credential_leak({"password": "hunter2"})
        assert VaultConnector.check_credential_leak("my api_key leaked")
        assert not VaultConnector.check_credential_leak({"name": "safe", "count": 42})


class TestLAW05ConnectorFailureRecovery:
    """LAW-05: Connector failures are recovery-critical."""

    def test_permanent_delete_refused_is_governance(self):
        r = FilesystemConnector.execute(ConnectorRequest(
            connector_type=ConnectorType.FILESYSTEM,
            action=ConnectorAction.QUARANTINE_DELETE, target="x",
            params={"permanent": True},
        ))
        assert not r.executed
        assert r.error  # Error explains why

    def test_unknown_process_kill_refused(self):
        r = ProcessConnector.execute(ConnectorRequest(
            connector_type=ConnectorType.PROCESS,
            action=ConnectorAction.TERMINATE_PROCESS, target="x",
            params={"process_class": "unknown_critical"},
        ))
        assert not r.executed


class TestLAW06ReplayRequired:
    """LAW-06: External mutation requires replay."""

    def test_all_mutations_require_replay(self):
        mutation_actions = [
            (ConnectorType.FILESYSTEM, ConnectorAction.MOVE),
            (ConnectorType.FILESYSTEM, ConnectorAction.QUARANTINE_DELETE),
            (ConnectorType.BROWSER, ConnectorAction.SUBMIT_FORM),
            (ConnectorType.EMAIL, ConnectorAction.SEND_EMAIL),
            (ConnectorType.API, ConnectorAction.API_REQUEST),
        ]
        for ctype, action in mutation_actions:
            cls = ConnectorRouter.classify(ConnectorRequest(
                connector_type=ctype, action=action, target="x",
            ))
            assert cls.requires_replay_capture, (
                f"{ctype.value}/{action.value} must require replay capture"
            )


class TestAllModelsImmutable:
    def test_classification_frozen(self):
        cls = ConnectorRouter.classify(ConnectorRequest(
            connector_type=ConnectorType.FILESYSTEM,
            action=ConnectorAction.MOVE, target="x",
        ))
        with pytest.raises(AttributeError):
            cls.risk_level = "HACKED"

    def test_gate_decision_frozen(self):
        d = ConnectorGate.enforce(ConnectorRequest(
            connector_type=ConnectorType.FILESYSTEM,
            action=ConnectorAction.READ_METADATA, target="x",
        ))
        with pytest.raises(AttributeError):
            d.verdict = ConnectorVerdict.ALLOW

    def test_sandbox_frozen(self):
        r = ConnectorRequest(connector_type=ConnectorType.FILESYSTEM,
                              action=ConnectorAction.MOVE, target="C:\\Users\\x")
        c = ConnectorRouter.classify(r)
        s = ConnectorSandbox.verify(r, c)
        with pytest.raises(AttributeError):
            s.verified = False


class TestDeterminism:
    def test_gate_deterministic(self):
        req = ConnectorRequest(connector_type=ConnectorType.FILESYSTEM,
                                action=ConnectorAction.READ_METADATA, target="x")
        d1 = ConnectorGate.enforce(req)
        d2 = ConnectorGate.enforce(req)
        assert d1.verdict == d2.verdict

    def test_router_deterministic(self):
        req = ConnectorRequest(connector_type=ConnectorType.SHELL,
                                action=ConnectorAction.EXECUTE_ALLOWLISTED, target="x")
        c1 = ConnectorRouter.classify(req)
        c2 = ConnectorRouter.classify(req)
        assert c1.risk_level == c2.risk_level


class TestNoWritePathsInGovernance:
    def test_no_store_or_write_methods(self):
        forbidden = {"write", "insert", "update", "delete", "save", "persist", "store"}
        for cls in (ConnectorRouter, ConnectorGate, ConnectorPermissions,
                    ConnectorSandbox, ConnectorCheckpointManager, ConnectorReplay):
            methods = [m for m in dir(cls) if not m.startswith("_")]
            for method in methods:
                # Allow "store" only in VaultConnector (store_secret is a connector action)
                assert not any(f == method.lower() for f in forbidden), (
                    f"{cls.__name__}.{method} has forbidden write method"
                )
