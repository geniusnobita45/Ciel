"""Phase 10 Tests: Filesystem Runtime"""
import os, pytest, shutil, tempfile
from runtime.production_connectors.filesystem_runtime import FilesystemRuntime
from runtime.runtime_models import RuntimeMode

@pytest.fixture
def tmp(tmp_path):
    f = tmp_path / "test.txt"
    f.write_text("hello")
    return tmp_path, f

class TestReadMetadata:
    def test_existing_file(self, tmp):
        _, f = tmp
        r = FilesystemRuntime.execute("READ_METADATA", str(f))
        assert r.executed and r.success
        assert r.post_state["exists"]
        assert r.post_state["size"] == 5
    def test_nonexistent(self, tmp_path):
        r = FilesystemRuntime.execute("READ_METADATA", str(tmp_path / "nope.txt"))
        assert r.executed and r.success
        assert not r.post_state["exists"]

class TestMove:
    def test_real_move(self, tmp):
        d, f = tmp
        dest = str(d / "moved.txt")
        r = FilesystemRuntime.execute("MOVE", str(f), {"destination": dest}, snapshot_exists=True)
        assert r.executed and r.success
        assert os.path.exists(dest) and not os.path.exists(str(f))
    def test_no_snapshot_blocked(self, tmp):
        _, f = tmp
        r = FilesystemRuntime.execute("MOVE", str(f), {"destination": "x"}, snapshot_exists=False)
        assert not r.executed
        assert "Snapshot" in r.error
    def test_no_destination(self, tmp):
        _, f = tmp
        r = FilesystemRuntime.execute("MOVE", str(f), {}, snapshot_exists=True)
        assert not r.executed

class TestCopy:
    def test_real_copy(self, tmp):
        d, f = tmp
        dest = str(d / "copy.txt")
        r = FilesystemRuntime.execute("COPY", str(f), {"destination": dest})
        assert r.executed and r.success
        assert os.path.exists(dest) and os.path.exists(str(f))

class TestRename:
    def test_real_rename(self, tmp):
        d, f = tmp
        r = FilesystemRuntime.execute("RENAME", str(f), {"new_name": "renamed.txt"}, snapshot_exists=True)
        assert r.executed and r.success
        assert os.path.exists(str(d / "renamed.txt"))
    def test_no_snapshot_blocked(self, tmp):
        _, f = tmp
        r = FilesystemRuntime.execute("RENAME", str(f), {"new_name": "x"}, snapshot_exists=False)
        assert not r.executed

class TestQuarantineDelete:
    def test_quarantine(self, tmp):
        _, f = tmp
        r = FilesystemRuntime.execute("QUARANTINE_DELETE", str(f), snapshot_exists=True)
        assert r.executed and r.success
        assert not os.path.exists(str(f))
    def test_no_snapshot_blocked(self, tmp):
        _, f = tmp
        r = FilesystemRuntime.execute("QUARANTINE_DELETE", str(f), snapshot_exists=False)
        assert not r.executed
    def test_permanent_needs_operator(self, tmp):
        _, f = tmp
        r = FilesystemRuntime.execute("QUARANTINE_DELETE", str(f), {"permanent": True}, snapshot_exists=True)
        assert not r.executed

class TestBackup:
    def test_real_backup(self, tmp):
        _, f = tmp
        r = FilesystemRuntime.execute("BACKUP", str(f))
        assert r.executed and r.success

class TestSimulation:
    def test_simulation_no_real(self, tmp):
        _, f = tmp
        r = FilesystemRuntime.execute("MOVE", str(f), {"destination": "x"}, mode=RuntimeMode.SIMULATION)
        assert not r.executed
        assert r.simulation_declared
        assert os.path.exists(str(f))  # File untouched

class TestProperties:
    def test_frozen(self, tmp):
        _, f = tmp
        r = FilesystemRuntime.execute("READ_METADATA", str(f))
        with pytest.raises(AttributeError):
            r.executed = False
    def test_has_rationale(self, tmp):
        _, f = tmp
        r = FilesystemRuntime.execute("READ_METADATA", str(f))
        assert "Real" in r.rationale or "REAL" in r.rationale
