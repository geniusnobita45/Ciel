"""Phase 11 Tests: Constitutional Enforcement — All 9 Laws Verified"""
import os, pytest
from runtime.production_connectors.filesystem_runtime import FilesystemRuntime
from runtime.production_connectors.shell_runtime import ShellRuntime
from runtime.production_connectors.browser_runtime import BrowserRuntime, _PLAYWRIGHT_AVAILABLE
from runtime.production_connectors.email_runtime import EmailRuntime
from runtime.production_connectors.api_runtime import ApiRuntime
from runtime.production_connectors.scheduler_runtime import SchedulerRuntime
from runtime.production_connectors.watcher_runtime import WatcherRuntime
from runtime.vault.vault_engine import VaultEngine
from runtime.gateway.model_gateway import ModelGateway, ModelProvider
from runtime.memory.vector_engine import VectorEngine
from runtime.deployment.deployment_engine import DeploymentEngine
from runtime.recovery.snapshot_engine import SnapshotEngine
from runtime.supervisor.service_supervisor import ServiceSupervisor
from runtime.drift.runtime_drift_detector import RuntimeDriftDetector
from runtime.production_audit import ProductionAudit
from runtime.persistence.persistent_state import PersistentState
from runtime.runtime_models import (
    RuntimeMode, SnapshotType, ModelCapability, ModelRoute, HealthStatus,
    RuntimeExecution, DriftEvent, DriftSeverity, DriftType,
)

@pytest.fixture(autouse=True)
def clean():
    VaultEngine.clear_store()
    SnapshotEngine.clear()
    ServiceSupervisor.clear()
    ModelGateway.reset()
    PersistentState.clear()
    yield
    WatcherRuntime.cleanup()
    SnapshotEngine.clear()
    VaultEngine.clear_store()
    ModelGateway.reset()
    PersistentState.clear()

class TestLAW01NoFakeExecution:
    def test_shell_real(self):
        r = ShellRuntime.execute("echo law01_test", timeout=5)
        assert r.executed and r.mode == RuntimeMode.PRODUCTION
    def test_simulation_declares(self):
        r = ShellRuntime.execute("echo sim", mode=RuntimeMode.SIMULATION)
        assert r.simulation_declared and not r.executed
    def test_audit_catches_leak(self):
        fake = RuntimeExecution(mode=RuntimeMode.SIMULATION, connector_type="SHELL",
            action="x", target="y", executed=True, success=True, rationale="test")
        a = ProductionAudit.record(fake)
        ok, _ = ProductionAudit.verify_no_simulation_leak(a)
        assert not ok
    @pytest.mark.skipif(not _PLAYWRIGHT_AVAILABLE, reason="Playwright not installed")
    def test_browser_real_execution(self):
        r = BrowserRuntime.execute("NAVIGATE", "https://example.com")
        assert r.executed and r.success  # REAL browser
    def test_email_honest_without_smtp(self):
        r = EmailRuntime.execute("SEND", "x@x.com", operator_approved=True)
        assert not r.executed and r.simulation_declared

class TestLAW02VaultSacred:
    def test_no_plaintext_dict(self):
        import runtime.vault.vault_engine as mod
        assert not hasattr(mod, '_VAULT_STORE')
    def test_os_keyring(self):
        r = VaultEngine.store("k", "secret_val", operator_approved=True)
        assert r.issued
        assert "secret_val" not in str(r)
    def test_leak_detection(self):
        has_leak, _ = VaultEngine.check_leak({"api_key": "abc", "token": "xyz"})
        assert has_leak

class TestLAW03RealRecovery:
    def test_real_restore(self, tmp_path):
        f = tmp_path / "x.txt"
        f.write_text("MUST SURVIVE")
        s = SnapshotEngine.create(str(f))
        os.remove(str(f))
        SnapshotEngine.restore(s.snapshot_id)
        assert os.path.exists(str(f))
        assert f.read_text() == "MUST SURVIVE"
    def test_checksum(self, tmp_path):
        f = tmp_path / "x.txt"
        f.write_text("checksum data")
        s = SnapshotEngine.create(str(f))
        ok, _ = SnapshotEngine.validate(s.snapshot_id)
        assert ok

class TestLAW04HonestHybrid:
    def test_gateway_governed(self):
        ModelGateway.register_provider(
            ModelProvider("openai", "url", "key_ref", ["gpt-4o-mini"]))
        r = ModelGateway.route(ModelCapability.CODING)
        assert r.selected and "GOVERNED" in r.rationale
    def test_redaction(self):
        redacted, found = ModelGateway.redact_prompt("password=hunter2")
        assert "password" in found
        assert "hunter2" not in redacted

class TestLAW05Observable:
    def test_dead_pid(self):
        ServiceSupervisor.register("dead", pid=99999)
        h = ServiceSupervisor.check_health("dead")
        assert h.status == HealthStatus.CRASHED
    def test_persistence_survives(self):
        PersistentState.record_execution("X", "Y", "Z", True, True)
        PersistentState._initialized = False
        history = PersistentState.get_execution_history("X")
        assert len(history) >= 1

class TestLAW06RoutingFailClosed:
    def test_no_provider(self):
        r = ModelGateway.route(ModelCapability.CODING)
        assert not r.selected
    def test_deterministic(self):
        r1 = ModelGateway.route(ModelCapability.CODING)
        r2 = ModelGateway.route(ModelCapability.CODING)
        assert r1.model_name == r2.model_name

class TestLAW07DeploymentReversibility:
    def test_no_consensus(self):
        r = DeploymentEngine.deploy("svc", "echo ok", consensus_reached=False,
                                      rollback_available=True, replay_exists=True)
        assert not r.deployed
    def test_no_rollback(self):
        r = DeploymentEngine.deploy("svc", "echo ok", consensus_reached=True,
                                      rollback_available=False, replay_exists=True)
        assert not r.deployed

class TestLAW08DriftDetected:
    def test_package_drift(self):
        drifts = RuntimeDriftDetector.check_package({"nonexistent_xyz": "1.0"})
        assert len(drifts) >= 1
    def test_aggregation(self):
        events = [DriftEvent(DriftType.PACKAGE, DriftSeverity.CRITICAL,
                              "drift", "1", "2", escalation_required=True)]
        esc, _ = RuntimeDriftDetector.aggregate(events)
        assert esc

class TestLAW09FailureRecovery:
    def test_api_retry_governance(self):
        r = ApiRuntime.execute("https://x.com", {"is_retry": True})
        assert not r.executed

class TestAllFrozen:
    def test_execution(self):
        r = FilesystemRuntime.execute("READ_METADATA", ".")
        with pytest.raises(AttributeError):
            r.executed = False
    def test_snapshot(self, tmp_path):
        f = tmp_path / "x.txt"
        f.write_text("x")
        s = SnapshotEngine.create(str(f))
        with pytest.raises(AttributeError):
            s.valid = False
