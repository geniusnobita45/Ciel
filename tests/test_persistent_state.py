"""Phase 11 Tests: Persistent State (SQLite)"""
import pytest
from runtime.persistence.persistent_state import PersistentState

@pytest.fixture(autouse=True)
def clean():
    PersistentState.clear()
    yield
    PersistentState.clear()

class TestExecution:
    def test_record(self):
        eid = PersistentState.record_execution("SHELL", "RUN", "echo hi", True, True)
        assert eid.startswith("exec-")
    def test_retrieve(self):
        PersistentState.record_execution("SHELL", "RUN", "echo hi", True, True)
        history = PersistentState.get_execution_history("SHELL")
        assert len(history) >= 1
        assert history[0]["connector"] == "SHELL"
    def test_survives_reopen(self):
        PersistentState.record_execution("FS", "MOVE", "/a", True, True)
        PersistentState._initialized = False  # Force re-init
        history = PersistentState.get_execution_history("FS")
        assert len(history) >= 1

class TestAudit:
    def test_record_audit(self):
        aid = PersistentState.record_audit("BROWSER", "NAVIGATE", "x", False, False,
                                            "PRODUCTION", "LAW-01")
        assert aid.startswith("audit-")
    def test_retrieve_audit(self):
        PersistentState.record_audit("BROWSER", "NAVIGATE", "x", False, False,
                                      "PRODUCTION", "LAW-01")
        log = PersistentState.get_audit_log()
        assert len(log) >= 1

class TestDeployment:
    def test_record_deployment(self):
        did = PersistentState.record_deployment("api", "echo ok", True, True,
                                                  rollback_cmd="echo rollback")
        assert did.startswith("deploy-")
    def test_deployment_history(self):
        PersistentState.record_deployment("api", "echo ok", True, True)
        history = PersistentState.get_deployment_history("api")
        assert len(history) >= 1
        assert history[0]["service_name"] == "api"

class TestRecovery:
    def test_record_recovery(self):
        rid = PersistentState.record_recovery("snap-abc", "/path", True, True)
        assert rid.startswith("recover-")
    def test_recovery_history(self):
        PersistentState.record_recovery("snap-abc", "/path", True)
        history = PersistentState.get_recovery_history()
        assert len(history) >= 1

class TestCount:
    def test_count_all(self):
        PersistentState.record_execution("X", "Y", "Z", True, True)
        counts = PersistentState.count_all()
        assert counts["execution_history"] >= 1
        assert "deployments" in counts
