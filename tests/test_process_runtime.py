"""Phase 10 Tests: Process Runtime — REMEDIATED. Real psutil."""
import pytest, os
from runtime.production_connectors.process_runtime import ProcessRuntime
from runtime.runtime_models import RuntimeMode

class TestInspect:
    def test_inspect_python(self):
        r = ProcessRuntime.execute("INSPECT", "python")
        assert r.executed
        assert r.post_state.get("real_psutil") is True
        assert isinstance(r.post_state.get("count"), int)
    def test_inspect_nonexistent(self):
        r = ProcessRuntime.execute("INSPECT", "zzz_nonexistent_process_xyz")
        assert r.executed
        assert r.post_state["count"] == 0

class TestTerminate:
    def test_no_pid_simulation(self):
        r = ProcessRuntime.execute("TERMINATE", "x", {"process_class": "notepad"})
        assert not r.executed and r.simulation_declared
    def test_unknown_class_no_operator(self):
        r = ProcessRuntime.execute("TERMINATE", "x", {"process_class": "critical", "pid": 1})
        assert not r.executed
    def test_dead_pid(self):
        r = ProcessRuntime.execute("TERMINATE", "x", {"process_class": "notepad", "pid": 99999})
        assert r.executed and not r.success  # PID doesn't exist

class TestSimulation:
    def test_simulation(self):
        r = ProcessRuntime.execute("INSPECT", "x", mode=RuntimeMode.SIMULATION)
        assert not r.executed and r.simulation_declared

class TestProperties:
    def test_frozen(self):
        r = ProcessRuntime.execute("INSPECT", "python")
        with pytest.raises(AttributeError):
            r.executed = False
