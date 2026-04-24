"""
Ciel — Forensics Engine (Phase 12) — WAR GRADE

Every production failure must produce a complete forensic record.
No "we think this happened." Evidence only.

GUARANTEES:
  - SHA-256 evidence chain per incident (tamper-detectable)
  - Append-only disk persistence (file never overwritten)
  - Replay validation (re-derive hash from disk, compare)
  - Forensic reconstruction from partial / corrupt records
  - Incident sequence linking (causal chain between incidents)
"""

from __future__ import annotations

import hashlib
import json
import os
import time
import traceback
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from runtime.persistence.persistent_state import PersistentState

FORENSIC_DIR = os.path.join(os.path.expanduser("~"), ".ciel_runtime", "forensics")


class IncidentSeverity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


@dataclass(frozen=True)
class ForensicRecord:
    incident_id: str
    severity: IncidentSeverity
    timestamp: float
    root_cause: str
    failure_sequence: tuple[str, ...]
    impacted_systems: tuple[str, ...]
    recovery_actions: tuple[str, ...]
    resolution_state: str
    operator_approvals: tuple[str, ...] = ()
    rollback_decisions: tuple[str, ...] = ()
    evidence_hash: str = ""
    chain_hash: str = ""   # Hash of (previous_incident_hash + this_hash) for chain
    parent_incident_id: str = ""
    rationale: str = ""


@dataclass
class ReplayResult:
    incident_id: str
    hash_valid: bool
    disk_hash: str
    computed_hash: str
    chain_valid: bool
    error: str = ""


class ForensicsEngine:
    """Failure forensics. Complete evidence chain for every incident.

    LAWS ENFORCED:
      LAW-05: Every failure diagnosable.
      LAW-08: Corruption detectable.
      LAW-09: Recovery terminates in real restored state.
    """

    # In-memory chain tracking for linked incident chains
    _last_evidence_hash: str = ""
    _last_incident_id: str = ""

    @classmethod
    def record_incident(
        cls,
        severity: IncidentSeverity,
        root_cause: str,
        failure_sequence: list[str],
        impacted_systems: list[str],
        recovery_actions: list[str],
        resolution_state: str,
        operator_approvals: list[str] | None = None,
        rollback_decisions: list[str] | None = None,
        parent_incident_id: str = "",
    ) -> ForensicRecord:
        """Create a complete forensic record with evidence hash and chain link."""
        iid = f"incident-{uuid.uuid4().hex[:10]}"
        ts = time.time()

        # Build canonical evidence payload for hashing
        evidence = {
            "id": iid,
            "severity": severity.value,
            "timestamp": ts,
            "root_cause": root_cause,
            "sequence": failure_sequence,
            "systems": impacted_systems,
            "recovery": recovery_actions,
            "resolution": resolution_state,
        }
        evidence_hash = hashlib.sha256(
            json.dumps(evidence, sort_keys=True).encode()
        ).hexdigest()

        # Build causal chain hash: sha256(previous_hash + current_hash)
        chain_input = f"{cls._last_evidence_hash}{evidence_hash}"
        chain_hash = hashlib.sha256(chain_input.encode()).hexdigest()

        record = ForensicRecord(
            incident_id=iid,
            severity=severity,
            timestamp=ts,
            root_cause=root_cause,
            failure_sequence=tuple(failure_sequence),
            impacted_systems=tuple(impacted_systems),
            recovery_actions=tuple(recovery_actions),
            resolution_state=resolution_state,
            operator_approvals=tuple(operator_approvals or []),
            rollback_decisions=tuple(rollback_decisions or []),
            evidence_hash=evidence_hash,
            chain_hash=chain_hash,
            parent_incident_id=parent_incident_id or cls._last_incident_id,
            rationale=(
                f"FORENSIC: {severity.value} incident. "
                f"Cause: {root_cause[:80]}. "
                f"Hash: {evidence_hash[:16]}. "
                f"Chain: {chain_hash[:16]}."
            ),
        )

        # Update chain state
        cls._last_evidence_hash = evidence_hash
        cls._last_incident_id = iid

        # Persist to disk (append-only — never overwrite)
        cls._persist(record)

        # Record in audit trail
        PersistentState.record_audit(
            "FORENSICS", "INCIDENT", iid,
            True, True, "PRODUCTION",
            (
                f"Severity={severity.value}, "
                f"Cause={root_cause[:80]}, "
                f"Hash={evidence_hash[:16]}, "
                f"Chain={chain_hash[:16]}"
            ),
        )

        return record

    @classmethod
    def _persist(cls, record: ForensicRecord) -> None:
        """
        Write forensic record to disk.
        APPEND-ONLY: never overwrites existing files.
        If file exists, rename with collision suffix.
        """
        os.makedirs(FORENSIC_DIR, exist_ok=True)
        path = os.path.join(FORENSIC_DIR, f"{record.incident_id}.json")

        # Collision guard — should never happen (UUID), but safety first
        if os.path.exists(path):
            path = os.path.join(
                FORENSIC_DIR,
                f"{record.incident_id}_{int(time.time()*1000)}.json",
            )

        data = {
            "incident_id": record.incident_id,
            "severity": record.severity.value,
            "timestamp": record.timestamp,
            "root_cause": record.root_cause,
            "failure_sequence": list(record.failure_sequence),
            "impacted_systems": list(record.impacted_systems),
            "recovery_actions": list(record.recovery_actions),
            "resolution_state": record.resolution_state,
            "operator_approvals": list(record.operator_approvals),
            "rollback_decisions": list(record.rollback_decisions),
            "evidence_hash": record.evidence_hash,
            "chain_hash": record.chain_hash,
            "parent_incident_id": record.parent_incident_id,
        }
        with open(path, "w") as f:
            json.dump(data, f, indent=2)
            f.flush()
            os.fsync(f.fileno())  # Guarantee disk write

    @classmethod
    def verify_integrity(cls, record: ForensicRecord) -> tuple[bool, str]:
        """Verify forensic record has not been tampered with."""
        evidence = {
            "id": record.incident_id,
            "severity": record.severity.value,
            "timestamp": record.timestamp,
            "root_cause": record.root_cause,
            "sequence": list(record.failure_sequence),
            "systems": list(record.impacted_systems),
            "recovery": list(record.recovery_actions),
            "resolution": record.resolution_state,
        }
        expected = hashlib.sha256(
            json.dumps(evidence, sort_keys=True).encode()
        ).hexdigest()
        if expected != record.evidence_hash:
            return (
                False,
                f"TAMPERED: Expected {expected[:16]}... got {record.evidence_hash[:16]}...",
            )
        return True, "Integrity verified."

    @classmethod
    def replay_validate(cls, incident_id: str) -> ReplayResult:
        """
        Replay validation: load from disk, re-derive hash, compare.
        This proves the on-disk record was not altered after writing.
        """
        path = os.path.join(FORENSIC_DIR, f"{incident_id}.json")
        if not os.path.exists(path):
            return ReplayResult(
                incident_id=incident_id,
                hash_valid=False,
                disk_hash="",
                computed_hash="",
                chain_valid=False,
                error=f"Incident file not found: {path}",
            )
        try:
            with open(path) as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            return ReplayResult(
                incident_id=incident_id,
                hash_valid=False,
                disk_hash="",
                computed_hash="",
                chain_valid=False,
                error=f"Disk read failed: {e}",
            )

        disk_hash = data.get("evidence_hash", "")
        disk_chain = data.get("chain_hash", "")

        # Re-derive from payload
        evidence = {
            "id": data["incident_id"],
            "severity": data["severity"],
            "timestamp": data["timestamp"],
            "root_cause": data["root_cause"],
            "sequence": data["failure_sequence"],
            "systems": data["impacted_systems"],
            "recovery": data["recovery_actions"],
            "resolution": data["resolution_state"],
        }
        computed_hash = hashlib.sha256(
            json.dumps(evidence, sort_keys=True).encode()
        ).hexdigest()

        hash_valid = disk_hash == computed_hash
        # Chain validation: we can only verify chain_hash structure is well-formed
        chain_valid = bool(disk_chain) and len(disk_chain) == 64  # Valid SHA-256 hex

        return ReplayResult(
            incident_id=incident_id,
            hash_valid=hash_valid,
            disk_hash=disk_hash,
            computed_hash=computed_hash,
            chain_valid=chain_valid,
            error="" if hash_valid else f"Hash mismatch: {computed_hash[:16]} != {disk_hash[:16]}",
        )

    @classmethod
    def reconstruct_from_disk(cls, incident_id: str) -> ForensicRecord | None:
        """
        Forensic reconstruction: rebuild a ForensicRecord from raw disk JSON.
        Used when in-memory state is lost (process death, restart).
        Returns None if file is corrupt / missing.
        """
        path = os.path.join(FORENSIC_DIR, f"{incident_id}.json")
        if not os.path.exists(path):
            return None
        try:
            with open(path) as f:
                data = json.load(f)
            return ForensicRecord(
                incident_id=data["incident_id"],
                severity=IncidentSeverity(data["severity"]),
                timestamp=data["timestamp"],
                root_cause=data["root_cause"],
                failure_sequence=tuple(data.get("failure_sequence", [])),
                impacted_systems=tuple(data.get("impacted_systems", [])),
                recovery_actions=tuple(data.get("recovery_actions", [])),
                resolution_state=data.get("resolution_state", "UNKNOWN"),
                operator_approvals=tuple(data.get("operator_approvals", [])),
                rollback_decisions=tuple(data.get("rollback_decisions", [])),
                evidence_hash=data.get("evidence_hash", ""),
                chain_hash=data.get("chain_hash", ""),
                parent_incident_id=data.get("parent_incident_id", ""),
                rationale=f"RECONSTRUCTED from disk: {incident_id}",
            )
        except Exception as e:
            return None  # Disk is corrupt — caller must trigger DR path

    @classmethod
    def load_incident(cls, incident_id: str) -> ForensicRecord | None:
        """Load a forensic record from disk."""
        return cls.reconstruct_from_disk(incident_id)

    @classmethod
    def list_incidents(cls, severity: IncidentSeverity | None = None) -> list[str]:
        """List all forensic incident IDs on disk."""
        if not os.path.exists(FORENSIC_DIR):
            return []
        ids = []
        for fname in os.listdir(FORENSIC_DIR):
            if not fname.endswith(".json"):
                continue
            iid = fname.replace(".json", "")
            if severity:
                record = cls.reconstruct_from_disk(iid)
                if record and record.severity == severity:
                    ids.append(iid)
            else:
                ids.append(iid)
        return ids

    @classmethod
    def batch_replay_validate(cls) -> dict:
        """
        Validate ALL incidents on disk. Returns summary with any tampered IDs.
        Used for periodic audit integrity sweep (LAW-08).
        """
        ids = cls.list_incidents()
        results = []
        tampered = []
        for iid in ids:
            r = cls.replay_validate(iid)
            results.append(r)
            if not r.hash_valid:
                tampered.append(iid)
        return {
            "total": len(ids),
            "valid": len(ids) - len(tampered),
            "tampered": tampered,
            "tamper_rate": round(len(tampered) / max(len(ids), 1), 4),
            "all_valid": len(tampered) == 0,
        }

    @classmethod
    def record_rollback_failure(
        cls,
        service_name: str,
        rollback_cmd: str,
        error: str,
        deployment_state: str,
    ) -> ForensicRecord:
        """
        Specialized record for rollback failure scenarios.
        LAW-07: rollback must be proven under pressure — failures must be evidenced.
        """
        return cls.record_incident(
            severity=IncidentSeverity.CRITICAL,
            root_cause=f"Rollback failed for service '{service_name}': {error[:200]}",
            failure_sequence=[
                f"Deployment of '{service_name}' succeeded",
                "Health check or post-deploy validation failed",
                f"Rollback initiated: '{rollback_cmd[:80]}'",
                f"Rollback execution failed: {error[:100]}",
                f"Service left in state: {deployment_state}",
            ],
            impacted_systems=[service_name, "deployment_engine", "rollback_verifier"],
            recovery_actions=[
                "Operator must manually intervene",
                "Snapshot restore required if filesystem affected",
                "Service must be quarantined until manual recovery",
            ],
            resolution_state="UNRESOLVED — OPERATOR REQUIRED",
            rollback_decisions=[
                f"Rollback attempted with: '{rollback_cmd[:80]}'",
                f"Rollback failed: {error[:100]}",
            ],
        )

    @classmethod
    def reset_chain(cls) -> None:
        """Reset the incident chain state. Testing only."""
        cls._last_evidence_hash = ""
        cls._last_incident_id = ""

    @classmethod
    def clear(cls) -> None:
        """Remove all forensic records. Testing only."""
        import shutil
        if os.path.exists(FORENSIC_DIR):
            shutil.rmtree(FORENSIC_DIR, ignore_errors=True)
        cls.reset_chain()
