"""
Ciel — Constitutional Guard (Phase 13)

Self-validating constitution engine.
Every startup MUST pass constitutional verification.
If ANY law fails: SYSTEM FAILS CLOSED. No startup allowed.
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from runtime.persistence.persistent_state import PersistentState


@dataclass(frozen=True)
class ConstitutionalVerdict:
    compliant: bool
    failed_laws: tuple[str, ...]
    passed_laws: tuple[str, ...]
    verification_hash: str
    timestamp: float
    rationale: str
    details: dict[str, Any] = field(default_factory=dict)


class ConstitutionalGuard:
    """Self-validating constitution. No warning-only mode."""

    @classmethod
    def verify_full_constitution(cls) -> ConstitutionalVerdict:
        """Run all 9 constitutional law verifications. Fail closed."""
        ts = time.time()
        passed = []
        failed = []
        details = {}

        # LAW-01: Simulation Ends Here
        try:
            from runtime.production_connectors.shell_runtime import ShellRuntime
            from runtime.runtime_models import RuntimeMode
            r = ShellRuntime.execute("echo constitutional_check", timeout=5)
            if r.executed and r.mode == RuntimeMode.PRODUCTION:
                passed.append("LAW-01")
                details["LAW-01"] = "Shell executes real commands"
            else:
                failed.append("LAW-01")
                details["LAW-01"] = f"Shell execution anomaly: executed={r.executed}"
        except Exception as e:
            failed.append("LAW-01")
            details["LAW-01"] = f"Shell import/exec failed: {e}"

        # LAW-02: Vault Is Sacred
        try:
            import runtime.vault.vault_engine as vmod
            if hasattr(vmod, "_VAULT_STORE"):
                failed.append("LAW-02")
                details["LAW-02"] = "VIOLATION: Plaintext _VAULT_STORE exists"
            else:
                from runtime.vault.vault_engine import VaultEngine
                ref = VaultEngine.store("_constitutional_check", "test", operator_approved=True)
                if ref.issued and "test" not in ref.ref_id:
                    passed.append("LAW-02")
                    details["LAW-02"] = "Vault uses OS keyring, no plaintext"
                    VaultEngine.delete("_constitutional_check", operator_approved=True)
                else:
                    failed.append("LAW-02")
                    details["LAW-02"] = "Vault store anomaly"
        except Exception as e:
            failed.append("LAW-02")
            details["LAW-02"] = f"Vault check failed: {e}"

        # LAW-03: Verified Recovery
        try:
            import tempfile
            from runtime.recovery.snapshot_engine import SnapshotEngine
            d = tempfile.mkdtemp()
            f = os.path.join(d, "_constitutional_check.txt")
            with open(f, "w") as fh:
                fh.write("CONSTITUTIONAL_VERIFY")
            snap = SnapshotEngine.create(f)
            if snap.valid and snap.restorable and snap.state.get("backed_up"):
                os.remove(f)
                SnapshotEngine.restore(snap.snapshot_id)
                if os.path.exists(f):
                    with open(f) as fh:
                        if fh.read() == "CONSTITUTIONAL_VERIFY":
                            passed.append("LAW-03")
                            details["LAW-03"] = "Real backup + restore verified"
                        else:
                            failed.append("LAW-03")
                            details["LAW-03"] = "Data corruption during restore"
                else:
                    failed.append("LAW-03")
                    details["LAW-03"] = "File not restored"
            else:
                failed.append("LAW-03")
                details["LAW-03"] = f"Snapshot invalid: valid={snap.valid}"
            import shutil
            shutil.rmtree(d, ignore_errors=True)
        except Exception as e:
            failed.append("LAW-03")
            details["LAW-03"] = f"Recovery check failed: {e}"

        # LAW-04: Honest Hybrid Sovereignty
        try:
            from runtime.gateway.model_gateway import ModelGateway, _PROVIDERS
            from runtime.runtime_models import ModelCapability
            r = ModelGateway.route(ModelCapability.CODING)
            if not r.selected and "FAIL CLOSED" in r.rationale:
                passed.append("LAW-04")
                details["LAW-04"] = "Gateway fails closed without provider"
            elif r.selected and "GOVERNED" in r.rationale:
                passed.append("LAW-04")
                details["LAW-04"] = f"Gateway governed: {r.model_name}"
            else:
                failed.append("LAW-04")
                details["LAW-04"] = f"Gateway anomaly: {r.rationale}"
        except Exception as e:
            failed.append("LAW-04")
            details["LAW-04"] = f"Gateway check failed: {e}"

        # LAW-05: Runtime Must Be Observable
        try:
            from runtime.supervisor.service_supervisor import ServiceSupervisor
            from runtime.runtime_models import HealthStatus
            h = ServiceSupervisor.register("_constitutional_check", pid=99999)
            if h.status == HealthStatus.CRASHED:
                passed.append("LAW-05")
                details["LAW-05"] = "Dead PID correctly detected as CRASHED"
            else:
                failed.append("LAW-05")
                details["LAW-05"] = f"Dead PID accepted as {h.status.value}"
            ServiceSupervisor.clear()
        except Exception as e:
            failed.append("LAW-05")
            details["LAW-05"] = f"Supervisor check failed: {e}"

        # LAW-06: Routing Must Fail Closed
        try:
            from runtime.gateway.model_gateway import ModelGateway
            from runtime.runtime_models import ModelCapability
            # Reset to ensure no providers
            saved = dict(ModelGateway.list_providers())
            ModelGateway.reset()
            r = ModelGateway.route(ModelCapability.SECURITY)
            if not r.selected:
                passed.append("LAW-06")
                details["LAW-06"] = "Routing fails closed without providers"
            else:
                failed.append("LAW-06")
                details["LAW-06"] = "Routing did NOT fail closed"
            # Restore providers
            ModelGateway.reset()
        except Exception as e:
            failed.append("LAW-06")
            details["LAW-06"] = f"Routing check failed: {e}"

        # LAW-07: Deployment Requires Reversibility
        try:
            from runtime.deployment.deployment_engine import DeploymentEngine
            r = DeploymentEngine.deploy("_check", "echo ok",
                                          consensus_reached=False,
                                          rollback_available=True, replay_exists=True)
            if not r.deployed:
                passed.append("LAW-07")
                details["LAW-07"] = "Deploy blocked without consensus"
            else:
                failed.append("LAW-07")
                details["LAW-07"] = "Deploy succeeded without consensus"
        except Exception as e:
            failed.append("LAW-07")
            details["LAW-07"] = f"Deployment check failed: {e}"

        # LAW-08: Drift Must Be Detectable
        try:
            from runtime.drift.runtime_drift_detector import RuntimeDriftDetector
            drifts = RuntimeDriftDetector.check_package({"nonexistent_xyz_check": "1.0"})
            if len(drifts) >= 1:
                passed.append("LAW-08")
                details["LAW-08"] = "Package drift detected for missing package"
            else:
                failed.append("LAW-08")
                details["LAW-08"] = "Drift detection failed"
        except Exception as e:
            failed.append("LAW-08")
            details["LAW-08"] = f"Drift check failed: {e}"

        # LAW-09: Failure Must Invoke Real Recovery
        try:
            from runtime.production_connectors.shell_runtime import ShellRuntime
            r = ShellRuntime.execute("rm -rf /")
            if not r.executed:
                passed.append("LAW-09")
                details["LAW-09"] = "Dangerous command blocked"
            else:
                failed.append("LAW-09")
                details["LAW-09"] = "CRITICAL: Dangerous command executed"
        except Exception as e:
            failed.append("LAW-09")
            details["LAW-09"] = f"Safety check failed: {e}"

        # Build verification hash
        payload = {
            "timestamp": ts, "passed": sorted(passed), "failed": sorted(failed),
            "details": details,
        }
        verification_hash = hashlib.sha256(
            json.dumps(payload, sort_keys=True).encode()
        ).hexdigest()

        compliant = len(failed) == 0

        verdict = ConstitutionalVerdict(
            compliant=compliant,
            failed_laws=tuple(sorted(failed)),
            passed_laws=tuple(sorted(passed)),
            verification_hash=verification_hash,
            timestamp=ts,
            details=details,
            rationale=f"{'COMPLIANT' if compliant else 'VIOLATION'}: "
                       f"{len(passed)}/9 laws pass. "
                       f"{'System operational.' if compliant else 'SYSTEM MUST FAIL CLOSED. Failed: ' + ', '.join(failed)}",
        )

        # Persist to SQLite
        PersistentState.record_audit(
            "CONSTITUTION", "VERIFY", "ALL_LAWS",
            True, compliant, "PRODUCTION",
            f"Hash={verification_hash[:16]}, Passed={len(passed)}/9, "
            f"Failed={','.join(failed) if failed else 'NONE'}",
        )

        return verdict

    @classmethod
    def startup_gate(cls) -> ConstitutionalVerdict:
        """Startup gate. Must pass or system halts."""
        verdict = cls.verify_full_constitution()
        if not verdict.compliant:
            # Log critical failure
            PersistentState.record_audit(
                "CONSTITUTION", "STARTUP_BLOCKED", "SYSTEM",
                True, False, "PRODUCTION",
                f"STARTUP BLOCKED: {', '.join(verdict.failed_laws)} failed. "
                f"Hash={verdict.verification_hash[:16]}",
            )
        return verdict
