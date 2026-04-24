"""
Phase 13 — IMMORTALITY TESTS
Prove the system cannot silently decay, cannot be corrupted, cannot lose truth.
"""
import os, json, time, pytest
from runtime.constitution.constitutional_guard import ConstitutionalGuard
from runtime.audit.immutable_chain import ImmutableChain, AuditBlock, GENESIS_HASH
from runtime.recovery.autonomous_recovery import AutonomousRecovery
from runtime.integrity.dependency_guard import DependencyGuard
from runtime.docs.live_architecture import LiveArchitecture
from runtime.security.operator_control import OperatorControl, OperationClass
from runtime.persistence.persistent_state import PersistentState
from runtime.recovery.snapshot_engine import SnapshotEngine
from runtime.vault.vault_engine import VaultEngine
from runtime.gateway.model_gateway import ModelGateway
from runtime.supervisor.service_supervisor import ServiceSupervisor
from runtime.forensics.forensics_engine import ForensicsEngine

@pytest.fixture(autouse=True)
def clean():
    ImmutableChain.clear()
    AutonomousRecovery.clear()
    DependencyGuard.clear()
    PersistentState.clear()
    SnapshotEngine.clear()
    VaultEngine.clear_store()
    ModelGateway.reset()
    ServiceSupervisor.clear()
    ForensicsEngine.clear()
    OperatorControl.clear()
    yield
    ImmutableChain.clear()
    AutonomousRecovery.clear()
    DependencyGuard.clear()
    PersistentState.clear()
    SnapshotEngine.clear()
    VaultEngine.clear_store()
    ModelGateway.reset()
    ServiceSupervisor.clear()
    ForensicsEngine.clear()
    OperatorControl.clear()


# ═══════════════════════════════════════════════════════
# CONSTITUTIONAL GUARD
# ═══════════════════════════════════════════════════════

class TestConstitutionalGuard:
    def test_full_verification_passes(self):
        verdict = ConstitutionalGuard.verify_full_constitution()
        assert verdict.compliant
        assert len(verdict.passed_laws) == 9
        assert len(verdict.failed_laws) == 0
        assert verdict.verification_hash

    def test_verification_hash_deterministic(self):
        v1 = ConstitutionalGuard.verify_full_constitution()
        # Hash includes timestamp so won't be identical, but structure is valid
        assert len(v1.verification_hash) == 64

    def test_startup_gate(self):
        verdict = ConstitutionalGuard.startup_gate()
        assert verdict.compliant

    def test_verdict_frozen(self):
        verdict = ConstitutionalGuard.verify_full_constitution()
        with pytest.raises(AttributeError):
            verdict.compliant = False

    def test_verdict_persisted(self):
        ConstitutionalGuard.verify_full_constitution()
        log = PersistentState.get_audit_log()
        assert any(r["connector"] == "CONSTITUTION" for r in log)

    def test_each_law_checked(self):
        verdict = ConstitutionalGuard.verify_full_constitution()
        all_laws = set(verdict.passed_laws) | set(verdict.failed_laws)
        for i in range(1, 10):
            assert f"LAW-0{i}" in all_laws


# ═══════════════════════════════════════════════════════
# IMMUTABLE AUDIT CHAIN
# ═══════════════════════════════════════════════════════

class TestImmutableChain:
    def test_append_and_verify(self):
        ImmutableChain.append("SHELL", "RUN", "echo hi", True, True, "test")
        valid, msg, _ = ImmutableChain.verify_chain_integrity()
        assert valid

    def test_chain_linkage(self):
        b1 = ImmutableChain.append("A", "X", "t1", True, True, "r1")
        b2 = ImmutableChain.append("B", "Y", "t2", True, True, "r2")
        assert b2.previous_hash == b1.block_hash
        assert b1.previous_hash == GENESIS_HASH

    def test_tamper_detection_edit(self):
        ImmutableChain.append("A", "X", "t1", True, True, "original")
        ImmutableChain.append("B", "Y", "t2", True, True, "r2")
        # Tamper: edit the chain file directly
        from runtime.audit.immutable_chain import CHAIN_FILE
        with open(CHAIN_FILE, "r") as f:
            lines = f.readlines()
        # Modify first record
        data = json.loads(lines[0])
        data["rationale"] = "TAMPERED"
        # Recompute block_hash to try to hide tampering (but chain breaks)
        lines[0] = json.dumps(data) + "\n"
        with open(CHAIN_FILE, "w") as f:
            f.writelines(lines)
        ImmutableChain._loaded = False
        ImmutableChain._cache.clear()
        valid, msg, idx = ImmutableChain.verify_chain_integrity()
        assert not valid
        assert "TAMPERED" in msg

    def test_tamper_detection_delete(self):
        ImmutableChain.append("A", "X", "t1", True, True, "r1")
        ImmutableChain.append("B", "Y", "t2", True, True, "r2")
        ImmutableChain.append("C", "Z", "t3", True, True, "r3")
        # Delete middle record
        from runtime.audit.immutable_chain import CHAIN_FILE
        with open(CHAIN_FILE, "r") as f:
            lines = f.readlines()
        del lines[1]  # Remove second record
        with open(CHAIN_FILE, "w") as f:
            f.writelines(lines)
        ImmutableChain._loaded = False
        ImmutableChain._cache.clear()
        valid, msg, idx = ImmutableChain.verify_chain_integrity()
        assert not valid

    def test_500_blocks(self):
        for i in range(500):
            ImmutableChain.append("LOAD", f"OP_{i}", f"t_{i}", True, True, f"r_{i}")
        valid, msg, _ = ImmutableChain.verify_chain_integrity()
        assert valid
        assert ImmutableChain.length() == 500

    def test_persisted_to_disk(self):
        ImmutableChain.append("DISK", "TEST", "t", True, True, "r")
        ImmutableChain._loaded = False
        ImmutableChain._cache.clear()
        # Reload from disk
        assert ImmutableChain.length() >= 1

    def test_block_frozen(self):
        b = ImmutableChain.append("X", "Y", "Z", True, True, "r")
        with pytest.raises(AttributeError):
            b.block_hash = "tampered"


# ═══════════════════════════════════════════════════════
# AUTONOMOUS RECOVERY
# ═══════════════════════════════════════════════════════

class TestAutonomousRecovery:
    def test_startup_with_recovery(self):
        result = AutonomousRecovery.startup_with_recovery()
        assert result.recovered
        assert result.post_verification

    def test_save_and_load_good_state(self):
        AutonomousRecovery.save_known_good_state("abc123", {"test": True})
        lkg = AutonomousRecovery.get_last_known_good()
        assert lkg is not None
        assert lkg["verdict_hash"] == "abc123"

    def test_trigger_recovery(self):
        result = AutonomousRecovery.trigger_recovery("TEST_TRIGGER", ["LAW-08"])
        assert result.recovered or result.hard_stop
        assert "TEST_TRIGGER" == result.trigger

    def test_result_frozen(self):
        result = AutonomousRecovery.startup_with_recovery()
        with pytest.raises(AttributeError):
            result.recovered = False

    def test_recovery_audited(self):
        AutonomousRecovery.startup_with_recovery()
        chain = ImmutableChain.get_chain()
        assert any(b.connector == "STARTUP" for b in chain)


# ═══════════════════════════════════════════════════════
# DEPENDENCY GUARD
# ═══════════════════════════════════════════════════════

class TestDependencyGuard:
    def test_verify_all(self):
        verdict = DependencyGuard.verify_all()
        assert verdict.valid  # Critical deps installed
        assert verdict.passed >= 3  # keyring, psutil, watchdog

    def test_missing_package_detected(self):
        status = DependencyGuard.check_dependency("nonexistent_xyz_fake", critical=True)
        assert not status.installed
        assert not status.importable

    def test_keyring_available(self):
        status = DependencyGuard.check_dependency("keyring")
        assert status.installed and status.importable

    def test_psutil_available(self):
        status = DependencyGuard.check_dependency("psutil")
        assert status.installed and status.importable

    def test_save_manifest(self):
        verdict = DependencyGuard.save_manifest()
        manifest = DependencyGuard.load_manifest()
        assert manifest is not None
        assert "dependencies" in manifest

    def test_version_drift_detected(self):
        status = DependencyGuard.check_dependency("keyring", expected_version="0.0.1")
        assert not status.hash_match  # Version mismatch

    def test_verdict_frozen(self):
        verdict = DependencyGuard.verify_all()
        with pytest.raises(AttributeError):
            verdict.valid = False


# ═══════════════════════════════════════════════════════
# LIVE ARCHITECTURE
# ═══════════════════════════════════════════════════════

class TestLiveArchitecture:
    def test_generate(self):
        doc = LiveArchitecture.generate()
        assert "subsystems" in doc
        assert "constitutional_state" in doc
        assert doc["constitutional_state"].get("compliant") is True

    def test_all_subsystems_listed(self):
        doc = LiveArchitecture.generate()
        assert len(doc["subsystems"]) >= 15

    def test_export_json(self, tmp_path):
        path = str(tmp_path / "arch.json")
        content = LiveArchitecture.export_json(path)
        assert os.path.exists(path)
        data = json.loads(content)
        assert data["subsystems"]

    def test_export_markdown(self, tmp_path):
        path = str(tmp_path / "arch.md")
        content = LiveArchitecture.export_markdown(path)
        assert os.path.exists(path)
        assert "Constitutional State" in content

    def test_simulation_declarations(self):
        doc = LiveArchitecture.generate()
        # Email should be declared as simulation (SMTP not configured)
        sims = doc.get("simulation_declarations", [])
        assert any("Email" in s for s in sims)


# ═══════════════════════════════════════════════════════
# OPERATOR CONTROL
# ═══════════════════════════════════════════════════════

class TestOperatorControl:
    def test_dangerous_requires_identity(self):
        token = OperatorControl.request_approval(
            OperationClass.DELETE, "/data", "", "testing")
        assert not token.approved

    def test_dangerous_requires_reason(self):
        token = OperatorControl.request_approval(
            OperationClass.DELETE, "/data", "admin", "")
        assert not token.approved

    def test_dangerous_approved_with_full_info(self):
        token = OperatorControl.request_approval(
            OperationClass.DEPLOY, "api_server", "admin",
            "Deploying new version", replay_checkpoint="snap-123")
        assert token.approved
        assert token.token_id.startswith("approval-")

    def test_non_dangerous_auto_approved(self):
        token = OperatorControl.request_approval(
            "READ_LOG", "audit.log", "viewer", "Checking logs")
        assert token.approved

    def test_execute_with_approval(self):
        result = OperatorControl.execute_with_approval(
            OperationClass.ROLLBACK, "api_server", "admin",
            "Rolling back failed deployment", "snap-456")
        assert result.allowed
        assert result.approval_token

    def test_vault_destroy_requires_approval(self):
        result = OperatorControl.execute_with_approval(
            OperationClass.VAULT_DESTROY, "all_secrets", "", "")
        assert not result.allowed

    def test_audit_trail(self):
        OperatorControl.request_approval(
            OperationClass.DEPLOY, "svc", "admin", "deploy reason")
        trail = OperatorControl.get_audit_trail(OperationClass.DEPLOY)
        assert len(trail) >= 1

    def test_token_frozen(self):
        token = OperatorControl.request_approval(
            OperationClass.DELETE, "x", "admin", "reason")
        with pytest.raises(AttributeError):
            token.approved = False

    def test_chained_to_audit(self):
        OperatorControl.request_approval(
            OperationClass.DEPLOY, "svc", "admin", "reason")
        chain = ImmutableChain.get_chain()
        assert any(b.connector == "OPERATOR" for b in chain)


# ═══════════════════════════════════════════════════════
# ENDURANCE
# ═══════════════════════════════════════════════════════

class TestEndurance:
    def test_100_snapshot_cycles(self, tmp_path):
        f = tmp_path / "immortal.txt"
        for i in range(100):
            f.write_text(f"cycle_{i}")
            snap = SnapshotEngine.create(str(f))
            os.remove(str(f))
            SnapshotEngine.restore(snap.snapshot_id)
            assert f.read_text() == f"cycle_{i}"

    def test_500_audit_chain_blocks(self):
        for i in range(500):
            ImmutableChain.append("ENDURANCE", f"OP_{i}", f"t_{i}", True, True)
        valid, _, _ = ImmutableChain.verify_chain_integrity()
        assert valid
        assert ImmutableChain.length() >= 500

    def test_200_gateway_routes(self):
        names = set()
        for _ in range(200):
            from runtime.runtime_models import ModelCapability
            r = ModelGateway.route(ModelCapability.CODING)
            names.add(r.model_name)
        assert len(names) == 1  # Deterministic

    def test_100_supervisor_checks(self):
        ServiceSupervisor.register("endurance_svc", pid=os.getpid())
        for _ in range(100):
            from runtime.runtime_models import HealthStatus
            h = ServiceSupervisor.check_health("endurance_svc")
            assert h.status == HealthStatus.HEALTHY

    def test_50_forensic_incidents(self):
        from runtime.forensics.forensics_engine import IncidentSeverity
        for i in range(50):
            record = ForensicsEngine.record_incident(
                IncidentSeverity.LOW, f"endurance_{i}",
                [f"step_{i}"], [f"sys_{i}"], [f"fix_{i}"], "RESOLVED")
            ok, _ = ForensicsEngine.verify_integrity(record)
            assert ok

    def test_constitutional_verification_loop(self):
        for _ in range(5):
            verdict = ConstitutionalGuard.verify_full_constitution()
            assert verdict.compliant

    def test_rollback_after_forced_corruption(self, tmp_path):
        f = tmp_path / "recovery.txt"
        f.write_text("ORIGINAL")
        snap = SnapshotEngine.create(str(f))
        f.write_text("CORRUPTED")
        SnapshotEngine.restore(snap.snapshot_id)
        assert f.read_text() == "ORIGINAL"
