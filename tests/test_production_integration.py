"""Phase 11 Tests: Production Integration — Real infrastructure."""
import os, pytest
from runtime.production_connectors.filesystem_runtime import FilesystemRuntime
from runtime.production_connectors.shell_runtime import ShellRuntime
from runtime.production_connectors.browser_runtime import BrowserRuntime, _PLAYWRIGHT_AVAILABLE
from runtime.production_connectors.process_runtime import ProcessRuntime
from runtime.production_connectors.email_runtime import EmailRuntime
from runtime.production_connectors.api_runtime import ApiRuntime
from runtime.production_connectors.scheduler_runtime import SchedulerRuntime
from runtime.production_connectors.watcher_runtime import WatcherRuntime
from runtime.vault.vault_engine import VaultEngine
from runtime.gateway.model_gateway import ModelGateway
from runtime.memory.vector_engine import VectorEngine
from runtime.deployment.deployment_engine import DeploymentEngine, InfrastructureVerifier
from runtime.recovery.snapshot_engine import SnapshotEngine
from runtime.supervisor.service_supervisor import ServiceSupervisor
from runtime.drift.runtime_drift_detector import RuntimeDriftDetector
from runtime.production_audit import ProductionAudit
from runtime.persistence.persistent_state import PersistentState
from runtime.runtime_models import RuntimeMode, SnapshotType, ModelCapability, HealthStatus

@pytest.fixture(autouse=True)
def clean():
    VaultEngine.clear_store()
    VectorEngine.clear()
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

class TestCase1DeploymentSovereignty:
    def test_deploy_bare(self):
        r = DeploymentEngine.deploy("test_app", "echo ok",
                                      consensus_reached=True, rollback_available=True,
                                      replay_exists=True)
        assert r.deployed
    def test_deploy_docker_blocked(self):
        r = DeploymentEngine.deploy("svc", "", consensus_reached=True,
                                      rollback_available=True, replay_exists=True,
                                      use_docker=True, docker_image="nginx")
        assert not r.deployed  # Docker not available
    def test_infra_check(self):
        r = InfrastructureVerifier.full_check()
        assert "vtx" in r and "docker" in r

class TestCase2RealBrowser:
    @pytest.mark.skipif(not _PLAYWRIGHT_AVAILABLE, reason="Playwright not installed")
    def test_navigate_real(self):
        r = BrowserRuntime.execute("NAVIGATE", "https://example.com")
        assert r.executed and r.success
        assert r.post_state.get("title")

class TestCase3VaultSacred:
    def test_no_plaintext(self):
        import runtime.vault.vault_engine as mod
        assert not hasattr(mod, '_VAULT_STORE')
    def test_keyring_store(self):
        VaultEngine.store("test_k", "s3cr3t", operator_approved=True)
        ref = VaultEngine.retrieve("test_k", scope="read")
        assert ref.issued
        assert "s3cr3t" not in str(ref)

class TestCase4GatewayFailClosed:
    def test_no_provider(self):
        r = ModelGateway.route(ModelCapability.CODING)
        assert not r.selected
        assert "FAIL CLOSED" in r.rationale
    def test_with_provider(self):
        from runtime.gateway.model_gateway import ModelProvider
        ModelGateway.register_provider(
            ModelProvider("openai", "https://api.openai.com", "openai_key",
                           ["gpt-4o", "gpt-4o-mini"]))
        r = ModelGateway.route(ModelCapability.CODING)
        assert r.selected and "GOVERNED" in r.rationale

class TestCase5SemanticMemory:
    @pytest.mark.skipif(not VectorEngine.available(), reason="Vector deps missing")
    def test_synonym_recall(self):
        VectorEngine.store("fixed authentication bypass vulnerability", source="phase5")
        r = VectorEngine.search("login security hole")
        assert len(r.results) >= 1

class TestCase6RealSnapshotRestore:
    def test_delete_then_restore(self, tmp_path):
        f = tmp_path / "critical.txt"
        f.write_text("irreplaceable")
        snap = SnapshotEngine.create(str(f))
        os.remove(str(f))
        SnapshotEngine.restore(snap.snapshot_id)
        assert os.path.exists(str(f))
        assert f.read_text() == "irreplaceable"

class TestCase7EmailHonest:
    def test_no_smtp(self):
        r = EmailRuntime.execute("SEND", "user@x.com", operator_approved=True)
        assert not r.executed and r.simulation_declared

class TestCase8ShellDangerous:
    def test_format_refused(self):
        r = ShellRuntime.execute("format C:")
        assert not r.executed

class TestCase9DriftDetection:
    def test_missing_package(self):
        drifts = RuntimeDriftDetector.check_package({"nonexistent_xyz": "1.0"})
        assert len(drifts) >= 1

class TestCase10CrashPrediction:
    def test_dead_pid(self):
        ServiceSupervisor.register("dead", pid=99999)
        h = ServiceSupervisor.check_health("dead")
        assert h.status == HealthStatus.CRASHED

class TestCase11RecoveryChain:
    def test_verified(self, tmp_path):
        f = tmp_path / "s.txt"
        f.write_text("original")
        snap = SnapshotEngine.create(str(f))
        ok, _ = SnapshotEngine.validate(snap.snapshot_id)
        assert ok
        os.remove(str(f))
        SnapshotEngine.restore(snap.snapshot_id)
        assert os.path.exists(str(f))

class TestCase12Persistence:
    def test_execution_persisted(self):
        PersistentState.record_execution("SHELL", "RUN", "echo test", True, True)
        history = PersistentState.get_execution_history()
        assert len(history) >= 1
    def test_deployment_persisted(self):
        DeploymentEngine.deploy("svc", "echo ok", consensus_reached=True,
                                 rollback_available=True, replay_exists=True)
        history = PersistentState.get_deployment_history()
        assert len(history) >= 1
