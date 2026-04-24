"""Phase 8 Tests: Shell Connector"""
import pytest
from connectors.shell_connector import ShellConnector
from connectors.connector_models import ConnectorAction, ConnectorRequest, ConnectorType


def _req(action=ConnectorAction.EXECUTE_ALLOWLISTED, params=None):
    return ConnectorRequest(connector_type=ConnectorType.SHELL, action=action,
                            target="shell", params=params or {})


class TestAllowlist:
    def test_allowlisted_executes(self):
        r = ShellConnector.execute(_req(params={"command": "dir C:\\Users"}))
        assert r.executed

    def test_git_allowed(self):
        r = ShellConnector.execute(_req(params={"command": "git status"}))
        assert r.executed

    def test_python_allowed(self):
        r = ShellConnector.execute(_req(params={"command": "python --version"}))
        assert r.executed

    def test_pip_allowed(self):
        r = ShellConnector.execute(_req(params={"command": "pip list"}))
        assert r.executed


class TestBlocklist:
    def test_format_blocked(self):
        r = ShellConnector.execute(_req(params={"command": "format C:"}))
        assert not r.executed
        assert "BLOCKED" in r.error

    def test_rm_rf_blocked(self):
        r = ShellConnector.execute(_req(params={"command": "rm -rf /"}))
        assert not r.executed

    def test_shutdown_blocked(self):
        r = ShellConnector.execute(_req(params={"command": "shutdown /s"}))
        assert not r.executed

    def test_regedit_blocked(self):
        r = ShellConnector.execute(_req(params={"command": "regedit"}))
        assert not r.executed


class TestUnknownCommands:
    def test_unknown_rejected(self):
        r = ShellConnector.execute(_req(params={"command": "custom_nuke_tool --all"}))
        assert not r.executed
        assert "allowlist" in r.error.lower()


class TestEdgeCases:
    def test_empty_command(self):
        r = ShellConnector.execute(_req(params={"command": ""}))
        assert not r.executed

    def test_no_command(self):
        r = ShellConnector.execute(_req(params={}))
        assert not r.executed

    def test_inspect_environment(self):
        r = ShellConnector.execute(_req(ConnectorAction.INSPECT_ENVIRONMENT))
        assert r.executed

class TestProperties:
    def test_frozen(self):
        r = ShellConnector.execute(_req(params={"command": "dir C:\\"}))
        with pytest.raises(AttributeError):
            r.executed = False
