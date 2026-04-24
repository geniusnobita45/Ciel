"""Phase 8 Tests: Watcher Connector"""
import pytest
from connectors.watcher_connector import WatcherConnector
from connectors.connector_models import ConnectorAction, ConnectorRequest, ConnectorType


def _req(action, target="C:\\Users\\watch"):
    return ConnectorRequest(connector_type=ConnectorType.WATCHER, action=action, target=target)


class TestStartWatch:
    def test_start_executes(self):
        r = WatcherConnector.execute(_req(ConnectorAction.START_WATCH))
        assert r.executed
        assert "Detection only" in r.rationale

    def test_detection_not_authorization(self):
        r = WatcherConnector.execute(_req(ConnectorAction.START_WATCH))
        assert "NOT grant execution permission" in r.rationale

class TestStopWatch:
    def test_stop_executes(self):
        r = WatcherConnector.execute(_req(ConnectorAction.STOP_WATCH))
        assert r.executed

class TestProperties:
    def test_frozen(self):
        r = WatcherConnector.execute(_req(ConnectorAction.START_WATCH))
        with pytest.raises(AttributeError):
            r.executed = False

    def test_wrong_type(self):
        r = WatcherConnector.execute(ConnectorRequest(
            connector_type=ConnectorType.SHELL, action=ConnectorAction.START_WATCH, target="x"))
        assert not r.executed
