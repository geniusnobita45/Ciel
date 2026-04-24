"""Phase 10 Tests: Scheduler Runtime — REMEDIATED. Tests real schtasks behavior."""
import pytest
from runtime.production_connectors.scheduler_runtime import SchedulerRuntime
from runtime.runtime_models import RuntimeMode

class TestSchedule:
    def test_no_command_simulation(self):
        r = SchedulerRuntime.execute("SCHEDULE", "test_task", {"schedule": "daily", "visible": True})
        assert not r.executed and r.simulation_declared
    def test_invisible_blocked(self):
        r = SchedulerRuntime.execute("SCHEDULE", "x", {"schedule": "daily", "visible": False})
        assert not r.executed
    def test_no_schedule(self):
        r = SchedulerRuntime.execute("SCHEDULE", "x", {"visible": True})
        assert not r.executed

class TestList:
    def test_list_real(self):
        r = SchedulerRuntime.execute("LIST", "")
        assert r.executed  # Real schtasks query
        assert r.post_state.get("real_os_query") is True

class TestSimulation:
    def test_simulation(self):
        r = SchedulerRuntime.execute("SCHEDULE", "x", mode=RuntimeMode.SIMULATION)
        assert not r.executed and r.simulation_declared

class TestProperties:
    def test_frozen(self):
        r = SchedulerRuntime.execute("LIST", "")
        with pytest.raises(AttributeError):
            r.executed = False
