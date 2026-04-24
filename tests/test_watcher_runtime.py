"""Phase 10 Tests: Watcher Runtime — REMEDIATED. Real watchdog."""
import pytest, time
from runtime.production_connectors.watcher_runtime import WatcherRuntime, _WATCHDOG_AVAILABLE
from runtime.runtime_models import RuntimeMode

@pytest.fixture(autouse=True)
def clean():
    yield
    WatcherRuntime.cleanup()

class TestWatch:
    @pytest.mark.skipif(not _WATCHDOG_AVAILABLE, reason="watchdog not installed")
    def test_start_real(self, tmp_path):
        r = WatcherRuntime.execute("START_WATCH", str(tmp_path))
        assert r.executed and r.success
        assert r.post_state.get("real_thread") is True
        assert r.post_state.get("thread_alive") is True
    @pytest.mark.skipif(not _WATCHDOG_AVAILABLE, reason="watchdog not installed")
    def test_stop(self, tmp_path):
        WatcherRuntime.execute("START_WATCH", str(tmp_path))
        r = WatcherRuntime.execute("STOP_WATCH", str(tmp_path))
        assert r.executed
    @pytest.mark.skipif(not _WATCHDOG_AVAILABLE, reason="watchdog not installed")
    def test_list(self, tmp_path):
        WatcherRuntime.execute("START_WATCH", str(tmp_path))
        r = WatcherRuntime.execute("LIST", "")
        assert r.executed and r.post_state["count"] >= 1
    @pytest.mark.skipif(not _WATCHDOG_AVAILABLE, reason="watchdog not installed")
    def test_detects_real_events(self, tmp_path):
        from runtime.production_connectors.watcher_runtime import _ACTIVE_WATCHERS
        WatcherRuntime.execute("START_WATCH", str(tmp_path))
        # Create a file — should generate real event
        (tmp_path / "test_event.txt").write_text("hello")
        time.sleep(0.5)
        handler = _ACTIVE_WATCHERS.get(str(tmp_path), {}).get("handler")
        if handler:
            assert len(handler.events) > 0, "Watchdog should detect real filesystem events"

class TestNonexistent:
    @pytest.mark.skipif(not _WATCHDOG_AVAILABLE, reason="watchdog not installed")
    def test_nonexistent_path(self):
        r = WatcherRuntime.execute("START_WATCH", "/nonexistent/path/xyz")
        assert not r.executed

class TestSimulation:
    def test_simulation(self):
        r = WatcherRuntime.execute("START_WATCH", "x", mode=RuntimeMode.SIMULATION)
        assert not r.executed and r.simulation_declared

class TestProperties:
    def test_frozen(self, tmp_path):
        r = WatcherRuntime.execute("START_WATCH", str(tmp_path))
        with pytest.raises(AttributeError):
            r.executed = True
    @pytest.mark.skipif(not _WATCHDOG_AVAILABLE, reason="watchdog not installed")
    def test_rationale_mentions_real(self, tmp_path):
        r = WatcherRuntime.execute("START_WATCH", str(tmp_path))
        assert "REAL" in r.rationale
