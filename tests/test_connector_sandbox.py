"""Phase 8 Tests: Connector Sandbox"""
import pytest
from connectors.connector_sandbox import ConnectorSandbox
from connectors.connector_models import (
    ConnectorAction, ConnectorClassification, ConnectorRequest,
    ConnectorRiskLevel, ConnectorType, SandboxScope,
)
from connectors.connector_router import ConnectorRouter


def _req(ctype, action, target="t", params=None, intent=""):
    return ConnectorRequest(connector_type=ctype, action=action, target=target,
                            params=params or {}, intent=intent)


class TestFilesystemSandbox:
    def test_blocked_windows_path(self):
        r = _req(ConnectorType.FILESYSTEM, ConnectorAction.MOVE, "C:\\Windows\\system32")
        c = ConnectorRouter.classify(r)
        s = ConnectorSandbox.verify(r, c)
        assert not s.verified
        assert "blocked" in s.rationale.lower()

    def test_blocked_program_files(self):
        r = _req(ConnectorType.FILESYSTEM, ConnectorAction.MOVE, "C:\\Program Files\\app")
        c = ConnectorRouter.classify(r)
        s = ConnectorSandbox.verify(r, c)
        assert not s.verified

    def test_allowed_user_path(self):
        r = _req(ConnectorType.FILESYSTEM, ConnectorAction.MOVE, "C:\\Users\\test")
        c = ConnectorRouter.classify(r)
        s = ConnectorSandbox.verify(r, c)
        assert s.verified

    def test_blocked_unix_etc(self):
        r = _req(ConnectorType.FILESYSTEM, ConnectorAction.MOVE, "/etc/passwd")
        c = ConnectorRouter.classify(r)
        s = ConnectorSandbox.verify(r, c)
        assert not s.verified


class TestShellSandbox:
    def test_allowlisted_command(self):
        r = _req(ConnectorType.SHELL, ConnectorAction.EXECUTE_ALLOWLISTED,
                  params={"command": "dir C:\\Users"})
        c = ConnectorRouter.classify(r)
        s = ConnectorSandbox.verify(r, c)
        assert s.verified
        assert s.scope == SandboxScope.COMMAND_ALLOWLISTED

    def test_blocked_format_command(self):
        r = _req(ConnectorType.SHELL, ConnectorAction.EXECUTE_ALLOWLISTED,
                  params={"command": "format C:"})
        c = ConnectorRouter.classify(r)
        s = ConnectorSandbox.verify(r, c)
        assert not s.verified

    def test_blocked_rm_rf(self):
        r = _req(ConnectorType.SHELL, ConnectorAction.EXECUTE_ALLOWLISTED,
                  params={"command": "rm -rf /"})
        c = ConnectorRouter.classify(r)
        s = ConnectorSandbox.verify(r, c)
        assert not s.verified

    def test_unknown_command_rejected(self):
        r = _req(ConnectorType.SHELL, ConnectorAction.EXECUTE_ALLOWLISTED,
                  params={"command": "dangerous_custom_tool --nuke"})
        c = ConnectorRouter.classify(r)
        s = ConnectorSandbox.verify(r, c)
        assert not s.verified

    def test_allowlisted_git(self):
        r = _req(ConnectorType.SHELL, ConnectorAction.EXECUTE_ALLOWLISTED,
                  params={"command": "git status"})
        c = ConnectorRouter.classify(r)
        s = ConnectorSandbox.verify(r, c)
        assert s.verified


class TestBrowserSandbox:
    def test_form_without_intent_rejected(self):
        r = _req(ConnectorType.BROWSER, ConnectorAction.SUBMIT_FORM,
                  params={"destination": "https://example.com"})
        c = ConnectorRouter.classify(r)
        s = ConnectorSandbox.verify(r, c)
        assert not s.verified

    def test_form_without_destination_rejected(self):
        r = _req(ConnectorType.BROWSER, ConnectorAction.SUBMIT_FORM,
                  intent="submit_payment")
        c = ConnectorRouter.classify(r)
        s = ConnectorSandbox.verify(r, c)
        assert not s.verified

    def test_form_with_intent_and_destination(self):
        r = _req(ConnectorType.BROWSER, ConnectorAction.SUBMIT_FORM,
                  intent="submit_payment",
                  params={"destination": "https://example.com"})
        c = ConnectorRouter.classify(r)
        s = ConnectorSandbox.verify(r, c)
        assert s.verified


class TestVaultSandbox:
    def test_credential_isolated(self):
        r = _req(ConnectorType.VAULT, ConnectorAction.RETRIEVE_SCOPED_TOKEN,
                  params={"scope": "test"})
        c = ConnectorRouter.classify(r)
        s = ConnectorSandbox.verify(r, c)
        assert s.verified
        assert s.scope == SandboxScope.CREDENTIAL_ISOLATED


class TestSandboxProperties:
    def test_frozen(self):
        r = _req(ConnectorType.FILESYSTEM, ConnectorAction.MOVE, "C:\\Users\\x")
        c = ConnectorRouter.classify(r)
        s = ConnectorSandbox.verify(r, c)
        with pytest.raises(AttributeError):
            s.verified = False
