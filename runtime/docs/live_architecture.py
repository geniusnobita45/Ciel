"""
Ciel — Live Architecture Docs (Phase 13)

Auto-generate REAL architecture docs from runtime state.
Not markdown lies. Actual runtime truth.
"""

from __future__ import annotations

import json
import os
import sys
import time
from typing import Any


class LiveArchitecture:
    """Self-documenting runtime. Truth only."""

    @classmethod
    def generate(cls) -> dict:
        """Generate complete architecture from live runtime state."""
        doc = {
            "generated_at": time.time(),
            "python_version": sys.version,
            "platform": sys.platform,
            "subsystems": {},
            "constitutional_state": {},
            "deployment_state": {},
            "provider_state": {},
            "vault_readiness": {},
            "recovery_readiness": {},
            "simulation_declarations": [],
            "unavailable_dependencies": [],
        }

        # Subsystem availability
        subsystems = {
            "shell_runtime": "runtime.production_connectors.shell_runtime",
            "filesystem_runtime": "runtime.production_connectors.filesystem_runtime",
            "browser_runtime": "runtime.production_connectors.browser_runtime",
            "email_runtime": "runtime.production_connectors.email_runtime",
            "process_runtime": "runtime.production_connectors.process_runtime",
            "scheduler_runtime": "runtime.production_connectors.scheduler_runtime",
            "watcher_runtime": "runtime.production_connectors.watcher_runtime",
            "api_runtime": "runtime.production_connectors.api_runtime",
            "vault_engine": "runtime.vault.vault_engine",
            "snapshot_engine": "runtime.recovery.snapshot_engine",
            "model_gateway": "runtime.gateway.model_gateway",
            "vector_engine": "runtime.memory.vector_engine",
            "deployment_engine": "runtime.deployment.deployment_engine",
            "persistent_state": "runtime.persistence.persistent_state",
            "chaos_engine": "runtime.testing.chaos_engine",
            "forensics_engine": "runtime.forensics.forensics_engine",
            "constitutional_guard": "runtime.constitution.constitutional_guard",
            "immutable_chain": "runtime.audit.immutable_chain",
            "autonomous_recovery": "runtime.recovery.autonomous_recovery",
            "dependency_guard": "runtime.integrity.dependency_guard",
        }

        for name, module_path in subsystems.items():
            try:
                __import__(module_path)
                doc["subsystems"][name] = {"available": True, "module": module_path}
            except Exception as e:
                doc["subsystems"][name] = {"available": False, "error": str(e)[:100]}

        # Constitutional state
        try:
            from runtime.constitution.constitutional_guard import ConstitutionalGuard
            verdict = ConstitutionalGuard.verify_full_constitution()
            doc["constitutional_state"] = {
                "compliant": verdict.compliant,
                "passed_laws": list(verdict.passed_laws),
                "failed_laws": list(verdict.failed_laws),
                "hash": verdict.verification_hash[:16],
            }
        except Exception as e:
            doc["constitutional_state"] = {"error": str(e)[:200]}

        # Browser
        try:
            from runtime.production_connectors.browser_runtime import _PLAYWRIGHT_AVAILABLE
            if not _PLAYWRIGHT_AVAILABLE:
                doc["simulation_declarations"].append("BrowserRuntime: Playwright unavailable")
        except Exception:
            doc["simulation_declarations"].append("BrowserRuntime: import failed")

        # Email
        try:
            from runtime.production_connectors.email_runtime import EmailRuntime
            if not EmailRuntime.is_configured():
                doc["simulation_declarations"].append("EmailRuntime: SMTP not configured")
        except Exception:
            doc["simulation_declarations"].append("EmailRuntime: import failed")

        # Vector engine
        try:
            from runtime.memory.vector_engine import VectorEngine
            doc["subsystems"]["vector_engine"]["semantic_available"] = VectorEngine.available()
            if not VectorEngine.available():
                doc["unavailable_dependencies"].append("sentence-transformers or ChromaDB")
        except Exception:
            pass

        # Gateway providers
        try:
            from runtime.gateway.model_gateway import ModelGateway
            doc["provider_state"] = ModelGateway.list_providers()
            if not doc["provider_state"]:
                doc["simulation_declarations"].append("ModelGateway: No providers registered")
        except Exception as e:
            doc["provider_state"] = {"error": str(e)[:200]}

        # Vault readiness
        try:
            import keyring
            doc["vault_readiness"] = {"backend": type(keyring.get_keyring()).__name__, "available": True}
        except Exception as e:
            doc["vault_readiness"] = {"available": False, "error": str(e)[:100]}

        # Recovery readiness
        try:
            from runtime.recovery.autonomous_recovery import AutonomousRecovery
            lkg = AutonomousRecovery.get_last_known_good()
            doc["recovery_readiness"] = {
                "last_known_good": lkg is not None,
                "timestamp": lkg.get("timestamp") if lkg else None,
            }
        except Exception:
            doc["recovery_readiness"] = {"last_known_good": False}

        # Deployment infrastructure
        try:
            from runtime.deployment.deployment_engine import InfrastructureVerifier
            infra = InfrastructureVerifier.full_check()
            doc["deployment_state"] = {
                "vtx": infra["vtx"]["vtx_enabled"],
                "docker": infra["docker"]["docker_installed"],
                "wsl": infra["wsl"]["wsl_installed"],
                "node": infra["node"]["node_installed"],
            }
        except Exception as e:
            doc["deployment_state"] = {"error": str(e)[:200]}

        # Dependency status
        try:
            from runtime.integrity.dependency_guard import DependencyGuard
            dv = DependencyGuard.verify_all()
            doc["dependency_state"] = {
                "valid": dv.valid,
                "passed": dv.passed,
                "total": dv.total,
                "critical_failures": dv.critical_failures,
            }
        except Exception:
            pass

        return doc

    @classmethod
    def export_json(cls, path: str | None = None) -> str:
        doc = cls.generate()
        content = json.dumps(doc, indent=2, default=str)
        if path:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            with open(path, "w") as f:
                f.write(content)
        return content

    @classmethod
    def export_markdown(cls, path: str | None = None) -> str:
        doc = cls.generate()
        lines = ["# CIEL — Live Architecture Report", ""]
        lines.append(f"Generated: {time.ctime()}")
        lines.append(f"Python: {doc['python_version'].split()[0]}")
        lines.append("")

        # Constitutional
        cs = doc.get("constitutional_state", {})
        lines.append("## Constitutional State")
        lines.append(f"- Compliant: **{cs.get('compliant', 'UNKNOWN')}**")
        lines.append(f"- Passed: {', '.join(cs.get('passed_laws', []))}")
        if cs.get("failed_laws"):
            lines.append(f"- **FAILED: {', '.join(cs['failed_laws'])}**")
        lines.append("")

        # Subsystems
        lines.append("## Subsystems")
        lines.append("| Subsystem | Available |")
        lines.append("|-----------|-----------|")
        for name, info in doc.get("subsystems", {}).items():
            status = "YES" if info.get("available") else "NO"
            lines.append(f"| {name} | {status} |")
        lines.append("")

        # Simulations
        if doc.get("simulation_declarations"):
            lines.append("## Simulation Declarations (Honest)")
            for s in doc["simulation_declarations"]:
                lines.append(f"- {s}")
            lines.append("")

        # Dependencies
        ds = doc.get("dependency_state", {})
        if ds:
            lines.append("## Dependencies")
            lines.append(f"- Valid: {ds.get('valid')}")
            lines.append(f"- Passed: {ds.get('passed')}/{ds.get('total')}")
            lines.append("")

        content = "\n".join(lines)
        if path:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
            with open(path, "w") as f:
                f.write(content)
        return content
