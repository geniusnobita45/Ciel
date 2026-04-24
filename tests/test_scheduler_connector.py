"""Phase 8 Tests: Scheduler Connector"""
import pytest
from connectors.scheduler_connector import SchedulerConnector
from connectors.connector_models import ConnectorAction, ConnectorRequest, ConnectorType


def _req(action, target="task_cleanup", params=None):
    return ConnectorRequest(connector_type=ConnectorType.SCHEDULER, action=action,
                            target=target, params=params or {})


class TestSchedule:
    def test_visible_schedule_executes(self):
        r = SchedulerConnector.execute(
            _req(ConnectorAction.SCHEDULE_TASK, params={"schedule": "daily", "visible": True}))
        assert r.executed
        assert r.post_state.get("visible") is True

    def test_invisible_schedule_refused(self):
        r = SchedulerConnector.execute(
            _req(ConnectorAction.SCHEDULE_TASK, params={"schedule": "daily", "visible": False}))
        assert not r.executed
        assert "invisible" in r.error.lower()

    def test_no_schedule_refused(self):
        r = SchedulerConnector.execute(
            _req(ConnectorAction.SCHEDULE_TASK, params={}))
        assert not r.executed

    def test_has_rollback(self):
        r = SchedulerConnector.execute(
            _req(ConnectorAction.SCHEDULE_TASK, params={"schedule": "daily"}))
        assert r.rollback_reference

class TestCancel:
    def test_cancel_executes(self):
        r = SchedulerConnector.execute(_req(ConnectorAction.CANCEL_TASK))
        assert r.executed

class TestProperties:
    def test_frozen(self):
        r = SchedulerConnector.execute(_req(ConnectorAction.CANCEL_TASK))
        with pytest.raises(AttributeError):
            r.executed = False
