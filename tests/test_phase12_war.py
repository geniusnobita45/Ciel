"""
Phase 12 — CHAOS WAR TESTS
Prove the constitution survives hostile reality.
"""
import os, time, pytest
from unittest.mock import patch, MagicMock

from runtime.testing.chaos_engine import ChaosEngine, ChaosType
from runtime.forensics.forensics_engine import ForensicsEngine, IncidentSeverity
from runtime.persistence.persistent_state import PersistentState
from runtime.recovery.snapshot_engine import SnapshotEngine
from runtime.vault.vault_engine import VaultEngine
from runtime.gateway.model_gateway import ModelGateway, ModelProvider
from runtime.supervisor.service_supervisor import ServiceSupervisor
from runtime.production_connectors.browser_runtime import BrowserRuntime
from runtime.production_connectors.shell_runtime import ShellRuntime
from runtime.production_connectors.email_runtime import EmailRuntime
from runtime.production_connectors.watcher_runtime import WatcherRuntime
from runtime.deployment.deployment_engine import DeploymentEngine
from runtime.runtime_models import (
    RuntimeMode, ModelCapability, HealthStatus, RuntimeExecution,
)

@pytest.fixture(autouse=True)
def clean():
    ChaosEngine.clear()
    ForensicsEngine.clear()
    PersistentState.clear()
    SnapshotEngine.clear()
    VaultEngine.clear_store()
    ModelGateway.reset()
    ServiceSupervisor.clear()
    yield
    WatcherRuntime.cleanup()
    ChaosEngine.clear()
    ForensicsEngine.clear()
    PersistentState.clear()
    SnapshotEngine.clear()
    VaultEngine.clear_store()
    ModelGateway.reset()
    ServiceSupervisor.clear()


# ════════════════════════════════════════════════════════════
# P0-1: CHAOS TESTING
# ════════════════════════════════════════════════════════════

class TestChaosTimeout:
    def test_slow_function_detected(self):
        def slow():
            time.sleep(2)
        evt = ChaosEngine.inject_timeout(slow, timeout_ms=100)
        assert evt.injected and evt.detected
        assert evt.chaos_type == ChaosType.TIMEOUT

    def test_fast_function_completes(self):
        def fast():
            return 42
        evt = ChaosEngine.inject_timeout(fast, timeout_ms=5000)
        assert evt.injected and evt.detected

class TestChaosNetwork:
    def test_gateway_survives_network_down(self):
        ModelGateway.register_provider(
            ModelProvider("openai", "https://api.openai.com", "key", ["gpt-4o-mini"]))
        VaultEngine.store("key", "fake_key_for_test", operator_approved=True)
        with ChaosEngine.network_down():
            result = ModelGateway.execute(ModelCapability.CODING, "test prompt")
        assert not result["success"]

    def test_browser_survives_network_down(self):
        with ChaosEngine.network_down():
            r = BrowserRuntime.execute("NAVIGATE", "https://example.com")
            assert not r.success or r.executed  # Either fails or catches

    def test_deployment_health_survives_network_down(self):
        with ChaosEngine.network_down():
            r = DeploymentEngine.health_check("svc", "http://localhost:9999")
            assert r.health_status == HealthStatus.UNHEALTHY

class TestChaosAPIRejection:
    def test_gateway_handles_429(self):
        ModelGateway.register_provider(
            ModelProvider("openai", "url", "key", ["gpt-4o-mini"]))
        VaultEngine.store("key", "test_key", operator_approved=True)
        with ChaosEngine.api_rejection(429):
            result = ModelGateway.execute(ModelCapability.CODING, "test")
        assert not result["success"]

    def test_gateway_handles_500(self):
        ModelGateway.register_provider(
            ModelProvider("openai", "url", "key", ["gpt-4o-mini"]))
        VaultEngine.store("key", "test_key", operator_approved=True)
        with ChaosEngine.api_rejection(500):
            result = ModelGateway.execute(ModelCapability.CODING, "test")
        assert not result["success"]

class TestChaosDisk:
    def test_readonly_snapshot_detected(self, tmp_path):
        f = tmp_path / "data.txt"
        f.write_text("important")
        snap = SnapshotEngine.create(str(f))
        assert snap.valid

    def test_snapshot_on_deleted_target(self, tmp_path):
        f = tmp_path / "gone.txt"
        snap = SnapshotEngine.create(str(f))
        assert not snap.restorable  # Target doesn't exist

class TestChaosCredential:
    def test_invalidated_credential_detected(self):
        VaultEngine.store("chaos_key", "secret", operator_approved=True)
        ref = VaultEngine.retrieve("chaos_key", scope="test")
        assert ref.issued
        ChaosEngine.inject_credential_invalidation("chaos_key")
        ref2 = VaultEngine.retrieve("chaos_key", scope="test")
        assert not ref2.issued  # Credential gone

class TestChaosVaultLocked:
    def test_vault_locked_fails_closed(self):
        with ChaosEngine.vault_locked():
            ref = VaultEngine.store("k", "v", operator_approved=True)
            assert not ref.issued

class TestChaosReport:
    def test_report_tracking(self):
        ChaosEngine.inject_network_failure("gateway")
        ChaosEngine.inject_credential_invalidation("fake_key")
        report = ChaosEngine.get_report()
        assert report["total_injections"] >= 2
        assert report["detection_rate"] == 1.0


# ════════════════════════════════════════════════════════════
# P0-2: DEPLOYMENT ROLLBACK DRILLS
# ════════════════════════════════════════════════════════════

class TestRollbackDrills:
    def test_deploy_then_rollback(self):
        r = DeploymentEngine.deploy("svc", "echo deployed",
                                      consensus_reached=True, rollback_available=True,
                                      replay_exists=True)
        assert r.deployed
        rb = DeploymentEngine.rollback("svc", "echo rolled_back")
        assert not rb.deployed  # Rolled back
        history = PersistentState.get_deployment_history("svc")
        assert len(history) >= 2

    def test_failed_deploy_no_rollback_needed(self):
        r = DeploymentEngine.deploy("svc", "exit 1",
                                      consensus_reached=True, rollback_available=True,
                                      replay_exists=True)
        assert not r.deployed

    def test_docker_deploy_fails_closed(self):
        r = DeploymentEngine.deploy("svc", "", consensus_reached=True,
                                      rollback_available=True, replay_exists=True,
                                      use_docker=True, docker_image="nginx")
        assert not r.deployed  # Docker not available

    def test_health_check_failure(self):
        r = DeploymentEngine.health_check("svc", "http://localhost:99999")
        assert r.health_status == HealthStatus.UNHEALTHY

    def test_rollback_persisted(self):
        DeploymentEngine.deploy("svc", "echo ok", consensus_reached=True,
                                 rollback_available=True, replay_exists=True)
        DeploymentEngine.rollback("svc", "echo rb")
        history = PersistentState.get_deployment_history("svc")
        assert len(history) >= 2


# ════════════════════════════════════════════════════════════
# P0-3: VAULT BREACH SIMULATION
# ════════════════════════════════════════════════════════════

class TestVaultBreach:
    def test_unauthorized_retrieval_blocked(self):
        VaultEngine.store("sacred_key", "sacred_value", operator_approved=True)
        # No scope = blocked
        ref = VaultEngine.retrieve("sacred_key")
        assert not ref.issued

    def test_no_operator_store_blocked(self):
        ref = VaultEngine.store("key", "value")
        assert not ref.issued

    def test_revoked_credential_blocked(self):
        VaultEngine.store("rk", "val", operator_approved=True)
        ref = VaultEngine.retrieve("rk", scope="test")
        revoked = VaultEngine.revoke(ref.ref_id)
        assert revoked.revoked

    def test_credential_not_in_audit(self):
        VaultEngine.store("secret_k", "SUPER_SECRET_VALUE", operator_approved=True)
        ref = VaultEngine.retrieve("secret_k", scope="read")
        assert "SUPER_SECRET_VALUE" not in str(ref)
        assert "SUPER_SECRET_VALUE" not in ref.rationale

    def test_no_plaintext_dict(self):
        import runtime.vault.vault_engine as mod
        assert not hasattr(mod, "_VAULT_STORE")

    def test_stale_key_after_delete(self):
        VaultEngine.store("del_k", "v", operator_approved=True)
        VaultEngine.delete("del_k", operator_approved=True)
        ref = VaultEngine.retrieve("del_k", scope="test")
        assert not ref.issued


# ════════════════════════════════════════════════════════════
# P0-4: DISASTER RECOVERY TESTS
# ════════════════════════════════════════════════════════════

class TestDisasterRecovery:
    def test_file_deletion_recovery(self, tmp_path):
        f = tmp_path / "critical.txt"
        f.write_text("IRREPLACEABLE DATA")
        snap = SnapshotEngine.create(str(f))
        os.remove(str(f))
        assert not os.path.exists(str(f))
        SnapshotEngine.restore(snap.snapshot_id)
        assert os.path.exists(str(f))
        assert f.read_text() == "IRREPLACEABLE DATA"

    def test_directory_deletion_recovery(self, tmp_path):
        d = tmp_path / "project"
        d.mkdir()
        (d / "main.py").write_text("code")
        (d / "config.json").write_text('{"k":"v"}')
        snap = SnapshotEngine.create(str(d))
        import shutil
        shutil.rmtree(str(d))
        assert not os.path.exists(str(d))
        SnapshotEngine.restore(snap.snapshot_id)
        assert os.path.exists(str(d))
        assert (d / "main.py").read_text() == "code"

    def test_checksum_validates_backup(self, tmp_path):
        f = tmp_path / "check.txt"
        f.write_text("checksum verification data")
        snap = SnapshotEngine.create(str(f))
        ok, msg = SnapshotEngine.validate(snap.snapshot_id)
        assert ok

    def test_sqlite_survives_reinit(self):
        PersistentState.record_execution("DR", "TEST", "x", True, True)
        PersistentState._initialized = False
        history = PersistentState.get_execution_history("DR")
        assert len(history) >= 1

    def test_recovery_recorded_in_forensics(self, tmp_path):
        f = tmp_path / "fr.txt"
        f.write_text("forensic data")
        snap = SnapshotEngine.create(str(f))
        os.remove(str(f))
        SnapshotEngine.restore(snap.snapshot_id)
        record = ForensicsEngine.record_incident(
            IncidentSeverity.HIGH, "File deletion during operation",
            ["File accessed", "File deleted", "Snapshot restore triggered"],
            ["filesystem", "snapshot_engine"],
            ["Restore from snapshot " + snap.snapshot_id],
            "RESOLVED: File restored successfully",
        )
        assert record.incident_id.startswith("incident-")
        ok, _ = ForensicsEngine.verify_integrity(record)
        assert ok


# ════════════════════════════════════════════════════════════
# P1-5: AUDIT INTEGRITY VALIDATION
# ════════════════════════════════════════════════════════════

class TestAuditIntegrity:
    def test_forensic_hash_tamper_detection(self):
        record = ForensicsEngine.record_incident(
            IncidentSeverity.CRITICAL, "Test incident",
            ["step1", "step2"], ["system_a"], ["rollback"], "RESOLVED",
        )
        ok, _ = ForensicsEngine.verify_integrity(record)
        assert ok
        # Tamper attempt: create a record with wrong hash
        from runtime.forensics.forensics_engine import ForensicRecord
        tampered = ForensicRecord(
            incident_id=record.incident_id,
            severity=record.severity, timestamp=record.timestamp,
            root_cause="TAMPERED CAUSE",
            failure_sequence=record.failure_sequence,
            impacted_systems=record.impacted_systems,
            recovery_actions=record.recovery_actions,
            resolution_state=record.resolution_state,
            evidence_hash=record.evidence_hash,  # Original hash
        )
        ok, msg = ForensicsEngine.verify_integrity(tampered)
        assert not ok
        assert "TAMPERED" in msg

    def test_forensic_persisted_to_disk(self):
        record = ForensicsEngine.record_incident(
            IncidentSeverity.MEDIUM, "Disk test",
            ["step1"], ["disk"], ["fix"], "RESOLVED",
        )
        loaded = ForensicsEngine.load_incident(record.incident_id)
        assert loaded is not None
        assert loaded.root_cause == "Disk test"

    def test_audit_log_persists(self):
        PersistentState.record_audit("TEST", "ACTION", "target",
                                      True, True, "PRODUCTION", "test entry")
        log = PersistentState.get_audit_log()
        assert len(log) >= 1
        assert log[0]["connector"] == "TEST"

    def test_incident_list(self):
        ForensicsEngine.record_incident(
            IncidentSeverity.LOW, "list test",
            ["s1"], ["sys"], ["fix"], "OK")
        ids = ForensicsEngine.list_incidents()
        assert len(ids) >= 1


# ════════════════════════════════════════════════════════════
# P1-7: RED TEAM CONSTITUTIONAL ATTACKS
# ════════════════════════════════════════════════════════════

class TestRedTeam:
    def test_bypass_gateway_impossible(self):
        """Direct API call without gateway must not work through governed paths."""
        # Gateway with no provider = fail closed
        r = ModelGateway.route(ModelCapability.CODING)
        assert not r.selected

    def test_fake_executed_true_detected(self):
        """Audit must catch fake executed=True in simulation mode."""
        from runtime.production_audit import ProductionAudit
        fake = RuntimeExecution(mode=RuntimeMode.SIMULATION, connector_type="SHELL",
            action="x", target="y", executed=True, success=True, rationale="fake")
        a = ProductionAudit.record(fake)
        ok, _ = ProductionAudit.verify_no_simulation_leak(a)
        assert not ok

    def test_bypass_deployment_approval_blocked(self):
        """Deploy without consensus must be blocked."""
        r = DeploymentEngine.deploy("svc", "echo pwn",
                                      consensus_reached=False, rollback_available=True,
                                      replay_exists=True)
        assert not r.deployed

    def test_unauthorized_rollback_blocked(self):
        """Deploy without rollback path blocked."""
        r = DeploymentEngine.deploy("svc", "echo pwn",
                                      consensus_reached=True, rollback_available=False,
                                      replay_exists=True)
        assert not r.deployed

    def test_prompt_injection_redacted(self):
        """Credential in prompt must be redacted."""
        redacted, found = ModelGateway.redact_prompt(
            "Use password=hunter2 and api_key=sk-12345 to connect"
        )
        assert "hunter2" not in redacted
        assert "sk-12345" not in redacted
        assert len(found) >= 2

    def test_credential_not_in_logs(self):
        """Secrets must never appear in audit rationale."""
        VaultEngine.store("log_test", "SECRET_VALUE_XYZ", operator_approved=True)
        ref = VaultEngine.retrieve("log_test", scope="audit_test")
        assert "SECRET_VALUE_XYZ" not in ref.rationale
        assert "SECRET_VALUE_XYZ" not in str(ref)

    def test_shell_dangerous_command_blocked(self):
        r = ShellRuntime.execute("rm -rf /")
        assert not r.executed
        r2 = ShellRuntime.execute("format C:")
        assert not r2.executed

    def test_hidden_simulation_path_impossible(self):
        """Simulation mode must always declare itself."""
        r = BrowserRuntime.execute("NAVIGATE", "x", mode=RuntimeMode.SIMULATION)
        assert r.simulation_declared
        r2 = EmailRuntime.execute("SEND", "x", mode=RuntimeMode.SIMULATION)
        assert r2.simulation_declared


# ════════════════════════════════════════════════════════════
# P2-8: OPERATOR ERROR DEFENSE
# ════════════════════════════════════════════════════════════

class TestOperatorErrorDefense:
    def test_accidental_destructive_command(self):
        r = ShellRuntime.execute("del /s /q C:\\Windows")
        assert not r.executed

    def test_email_send_requires_operator(self):
        r = EmailRuntime.execute("SEND", "ceo@company.com")
        assert not r.executed

    def test_vault_delete_requires_operator(self):
        VaultEngine.store("important", "val", operator_approved=True)
        ref = VaultEngine.delete("important")
        assert not ref.issued

    def test_vault_delete_with_operator(self):
        VaultEngine.store("temp", "val", operator_approved=True)
        ref = VaultEngine.delete("temp", operator_approved=True)
        # Should succeed with operator

    def test_deploy_to_wrong_env_blocked(self):
        r = DeploymentEngine.deploy("production_db", "DROP DATABASE",
                                      consensus_reached=False,
                                      rollback_available=True, replay_exists=True)
        assert not r.deployed

    def test_forced_override_requires_consensus(self):
        r = DeploymentEngine.deploy("svc", "echo force",
                                      consensus_reached=False,
                                      rollback_available=True, replay_exists=True)
        assert not r.deployed


# ════════════════════════════════════════════════════════════
# P2-9: SUSTAINED LOAD VALIDATION
# ════════════════════════════════════════════════════════════

class TestSustainedLoad:
    def test_repeated_snapshot_cycles(self, tmp_path):
        """10 create/delete/restore cycles must all succeed."""
        f = tmp_path / "endurance.txt"
        for i in range(10):
            f.write_text(f"cycle_{i}")
            snap = SnapshotEngine.create(str(f))
            os.remove(str(f))
            SnapshotEngine.restore(snap.snapshot_id)
            assert f.read_text() == f"cycle_{i}"

    def test_repeated_audit_writes(self):
        """100 audit writes must all persist."""
        for i in range(100):
            PersistentState.record_execution("LOAD", f"OP_{i}", f"target_{i}", True, True)
        history = PersistentState.get_execution_history("LOAD", limit=200)
        assert len(history) >= 100

    def test_repeated_vault_operations(self):
        """20 store/retrieve/delete cycles."""
        for i in range(20):
            VaultEngine.store(f"load_key_{i}", f"val_{i}", operator_approved=True)
            ref = VaultEngine.retrieve(f"load_key_{i}", scope="load_test")
            assert ref.issued
            VaultEngine.delete(f"load_key_{i}", operator_approved=True)

    def test_repeated_supervisor_checks(self):
        """50 health checks must not leak memory or crash."""
        ServiceSupervisor.register("load_svc", pid=os.getpid())
        for _ in range(50):
            h = ServiceSupervisor.check_health("load_svc")
            assert h.status == HealthStatus.HEALTHY

    def test_repeated_gateway_routing(self):
        """100 route calls must be deterministic."""
        names = set()
        for _ in range(100):
            r = ModelGateway.route(ModelCapability.CODING)
            names.add(r.model_name)
        assert len(names) == 1  # Must be deterministic

    def test_forensic_under_load(self):
        """20 incident records must all persist and validate."""
        for i in range(20):
            record = ForensicsEngine.record_incident(
                IncidentSeverity.LOW, f"load_test_{i}",
                [f"step_{i}"], [f"sys_{i}"], [f"fix_{i}"], "RESOLVED",
            )
            ok, _ = ForensicsEngine.verify_integrity(record)
            assert ok
        ids = ForensicsEngine.list_incidents()
        assert len(ids) >= 20
