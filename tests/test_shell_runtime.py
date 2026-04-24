"""Phase 10 Tests: Shell Runtime"""
import pytest
from runtime.production_connectors.shell_runtime import ShellRuntime
from runtime.runtime_models import RuntimeMode

class TestAllowlist:
    def test_dir_executes(self):
        r = ShellRuntime.execute("dir .", timeout=10)
        assert r.executed
    def test_echo_executes(self):
        r = ShellRuntime.execute("echo hello", timeout=5)
        assert r.executed and r.success
    def test_python_version(self):
        r = ShellRuntime.execute("python --version", timeout=10)
        assert r.executed

class TestBlocklist:
    def test_format_blocked(self):
        r = ShellRuntime.execute("format C:")
        assert not r.executed and "BLOCKED" in r.error
    def test_rm_rf_blocked(self):
        r = ShellRuntime.execute("rm -rf /")
        assert not r.executed
    def test_shutdown_blocked(self):
        r = ShellRuntime.execute("shutdown /s")
        assert not r.executed

class TestUnknown:
    def test_unknown_blocked(self):
        r = ShellRuntime.execute("dangerous_tool --nuke")
        assert not r.executed

class TestSnapshot:
    def test_mutating_needs_snapshot(self):
        r = ShellRuntime.execute("mkdir test_temp_dir_xyz", snapshot_exists=False)
        assert not r.executed
        assert "Snapshot" in r.error
    def test_mutating_with_snapshot(self, tmp_path):
        r = ShellRuntime.execute(f"mkdir {tmp_path / 'newdir'}", snapshot_exists=True, timeout=5)
        assert r.executed

class TestSimulation:
    def test_simulation(self):
        r = ShellRuntime.execute("echo hi", mode=RuntimeMode.SIMULATION)
        assert not r.executed and r.simulation_declared

class TestEdgeCases:
    def test_empty_command(self):
        r = ShellRuntime.execute("")
        assert not r.executed

class TestProperties:
    def test_frozen(self):
        r = ShellRuntime.execute("echo test", timeout=5)
        with pytest.raises(AttributeError):
            r.executed = False
    def test_has_rationale(self):
        r = ShellRuntime.execute("echo test", timeout=5)
        assert r.rationale
