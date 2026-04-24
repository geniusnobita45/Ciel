"""Phase 10 Tests: Snapshot Engine — REMEDIATED. Real file backups."""
import os, pytest
from runtime.recovery.snapshot_engine import SnapshotEngine
from runtime.runtime_models import SnapshotType

@pytest.fixture(autouse=True)
def clean():
    SnapshotEngine.clear()
    yield
    SnapshotEngine.clear()

class TestRealBackup:
    def test_file_actually_copied(self, tmp_path):
        f = tmp_path / "data.txt"
        f.write_text("critical production data")
        s = SnapshotEngine.create(str(f))
        assert s.valid and s.restorable
        assert s.state.get("backed_up") is True
        assert os.path.exists(s.state.get("backup_path", ""))

    def test_real_restore_after_delete(self, tmp_path):
        """THE SUPREME TEST: Delete file, restore from snapshot. File must exist."""
        f = tmp_path / "important.txt"
        f.write_text("THIS DATA MUST SURVIVE DELETION")
        s = SnapshotEngine.create(str(f))
        # Delete original
        os.remove(str(f))
        assert not os.path.exists(str(f))
        # Restore
        restored = SnapshotEngine.restore(s.snapshot_id)
        assert restored.valid and restored.restorable
        # THE REAL TEST
        assert os.path.exists(str(f)), "CRITICAL: File NOT restored. Recovery is still fake."
        assert f.read_text() == "THIS DATA MUST SURVIVE DELETION"

    def test_directory_archive(self, tmp_path):
        d = tmp_path / "project"
        d.mkdir()
        (d / "main.py").write_text("print('hello')")
        (d / "config.json").write_text('{"key": "value"}')
        s = SnapshotEngine.create(str(d))
        assert s.valid and s.state.get("backed_up")
        assert os.path.exists(s.state.get("archive_path", ""))

    def test_checksum_verification(self, tmp_path):
        f = tmp_path / "check.txt"
        f.write_text("checksum me")
        s = SnapshotEngine.create(str(f))
        assert s.state.get("checksum")
        ok, msg = SnapshotEngine.validate(s.snapshot_id)
        assert ok

class TestValidation:
    def test_valid_snapshot(self, tmp_path):
        f = tmp_path / "x.txt"
        f.write_text("data")
        s = SnapshotEngine.create(str(f))
        ok, msg = SnapshotEngine.validate(s.snapshot_id)
        assert ok
    def test_missing_snapshot(self):
        ok, msg = SnapshotEngine.validate("nonexistent")
        assert not ok
    def test_nonexistent_target(self, tmp_path):
        s = SnapshotEngine.create(str(tmp_path / "nope.txt"))
        assert s.valid
        assert not s.restorable  # Can't backup what doesn't exist

class TestRestore:
    def test_restore_missing_snapshot(self):
        r = SnapshotEngine.restore("nonexistent")
        assert not r.valid

class TestList:
    def test_list(self, tmp_path):
        f = tmp_path / "x.txt"
        f.write_text("x")
        SnapshotEngine.create(str(f))
        snapshots = SnapshotEngine.list_snapshots()
        assert len(snapshots) >= 1
        assert snapshots[0].get("backed_up") is True

class TestEnvironment:
    def test_env_snapshot(self):
        s = SnapshotEngine.create("env", snapshot_type=SnapshotType.ENVIRONMENT)
        assert s.valid
        assert "python_version" in s.state

class TestProperties:
    def test_frozen(self, tmp_path):
        f = tmp_path / "x.txt"
        f.write_text("x")
        s = SnapshotEngine.create(str(f))
        with pytest.raises(AttributeError):
            s.valid = False
    def test_has_rationale(self, tmp_path):
        f = tmp_path / "x.txt"
        f.write_text("x")
        s = SnapshotEngine.create(str(f))
        assert "REAL" in s.rationale
