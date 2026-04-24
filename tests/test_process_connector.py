"""Phase 8 Tests: Process Connector"""
import pytest
from connectors.process_connector import ProcessConnector, SAFE_TERMINATE_CLASSES
from connectors.connector_models import ConnectorAction, ConnectorRequest, ConnectorType


def _req(action, target="pid_123", params=None, operator=False):
    return ConnectorRequest(connector_type=ConnectorType.PROCESS, action=action,
                            target=target, params=params or {}, operator_approved=operator)


class TestInspect:
    def test_inspect_executes(self):
        r = ProcessConnector.execute(_req(ConnectorAction.INSPECT_PROCESS))
        assert r.executed

class TestMonitor:
    def test_monitor_executes(self):
        r = ProcessConnector.execute(_req(ConnectorAction.MONITOR_STARTUP))
        assert r.executed

class TestTerminate:
    def test_safe_class_terminates(self):
        r = ProcessConnector.execute(
            _req(ConnectorAction.TERMINATE_PROCESS, params={"process_class": "notepad"}))
        assert r.executed

    def test_unknown_class_escalates(self):
        r = ProcessConnector.execute(
            _req(ConnectorAction.TERMINATE_PROCESS, params={"process_class": "critical_system"}))
        assert not r.executed
        assert "escalation" in r.error.lower()

    def test_unknown_with_operator_allowed(self):
        r = ProcessConnector.execute(
            _req(ConnectorAction.TERMINATE_PROCESS,
                 params={"process_class": "critical_system"}, operator=True))
        assert r.executed

    def test_has_rollback(self):
        r = ProcessConnector.execute(
            _req(ConnectorAction.TERMINATE_PROCESS, params={"process_class": "notepad"}))
        assert r.rollback_reference

class TestProperties:
    def test_frozen(self):
        r = ProcessConnector.execute(_req(ConnectorAction.INSPECT_PROCESS))
        with pytest.raises(AttributeError):
            r.executed = False

    def test_wrong_type(self):
        r = ProcessConnector.execute(ConnectorRequest(
            connector_type=ConnectorType.SHELL, action=ConnectorAction.INSPECT_PROCESS, target="x"))
        assert not r.executed
