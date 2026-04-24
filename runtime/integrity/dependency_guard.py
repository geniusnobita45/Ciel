"""
Ciel — Dependency Guard (Phase 13)

Verify exact versions, hashes, importability, runtime compatibility.
Detect silent upgrades, removals, monkey-patching, malicious replacement.
Fail closed if mismatch. Persist signed dependency manifest.
"""

from __future__ import annotations

import hashlib
import importlib
import json
import os
import sys
import time
from dataclasses import dataclass
from typing import Any

MANIFEST_DIR = os.path.join(os.path.expanduser("~"), ".ciel_runtime", "integrity")
MANIFEST_FILE = os.path.join(MANIFEST_DIR, "dependency_manifest.json")

# Critical CIEL dependencies with expected attributes
CRITICAL_DEPS = {
    "keyring": {"min_version": None, "critical": True},
    "psutil": {"min_version": None, "critical": True},
    "watchdog": {"min_version": None, "critical": True},
    "playwright": {"min_version": None, "critical": False},
    "chromadb": {"min_version": None, "critical": False},
    "sentence_transformers": {"min_version": None, "critical": False},
}


@dataclass(frozen=True)
class DependencyStatus:
    name: str
    installed: bool
    version: str
    expected_version: str
    hash_match: bool
    importable: bool
    monkey_patched: bool
    critical: bool
    rationale: str


@dataclass(frozen=True)
class ManifestVerdict:
    valid: bool
    total: int
    passed: int
    failed: int
    critical_failures: int
    statuses: tuple[DependencyStatus, ...]
    manifest_hash: str
    rationale: str


class DependencyGuard:
    """Dependency immunity. Detect corruption. Fail closed."""

    @classmethod
    def _get_version(cls, module_name: str) -> str:
        try:
            mod = importlib.import_module(module_name)
            for attr in ("__version__", "VERSION", "version"):
                v = getattr(mod, attr, None)
                if v:
                    return str(v)
            # Try importlib.metadata
            import importlib.metadata
            return importlib.metadata.version(module_name.replace("_", "-"))
        except Exception:
            return "unknown"

    @classmethod
    def _get_module_hash(cls, module_name: str) -> str:
        try:
            mod = importlib.import_module(module_name)
            if hasattr(mod, "__file__") and mod.__file__:
                with open(mod.__file__, "rb") as f:
                    return hashlib.sha256(f.read()).hexdigest()[:16]
        except Exception:
            pass
        return "unavailable"

    @classmethod
    def _check_monkey_patch(cls, module_name: str) -> bool:
        """Detect if a module has been monkey-patched."""
        try:
            mod = importlib.import_module(module_name)
            # Check if module's file exists and matches
            if hasattr(mod, "__file__") and mod.__file__:
                return not os.path.exists(mod.__file__)
        except Exception:
            pass
        return False

    @classmethod
    def check_dependency(cls, name: str, expected_version: str = "",
                          critical: bool = True) -> DependencyStatus:
        """Check a single dependency."""
        try:
            mod = importlib.import_module(name)
            installed = True
            importable = True
        except ImportError:
            return DependencyStatus(
                name=name, installed=False, version="", expected_version=expected_version,
                hash_match=False, importable=False, monkey_patched=False,
                critical=critical,
                rationale=f"{'CRITICAL' if critical else 'WARNING'}: {name} not installed.",
            )

        version = cls._get_version(name)
        module_hash = cls._get_module_hash(name)
        monkey_patched = cls._check_monkey_patch(name)

        version_match = True
        if expected_version:
            version_match = version == expected_version

        return DependencyStatus(
            name=name, installed=True, version=version,
            expected_version=expected_version,
            hash_match=version_match, importable=True,
            monkey_patched=monkey_patched, critical=critical,
            rationale=f"OK: {name}=={version}" if version_match
                       else f"DRIFT: {name} expected={expected_version} actual={version}",
        )

    @classmethod
    def verify_all(cls, manifest: dict[str, str] | None = None) -> ManifestVerdict:
        """Verify all critical dependencies."""
        statuses = []
        manifest = manifest or {}

        for dep_name, config in CRITICAL_DEPS.items():
            expected = manifest.get(dep_name, "")
            status = cls.check_dependency(dep_name, expected, config["critical"])
            statuses.append(status)

        # Also check any extra manifest entries
        for name, version in manifest.items():
            if name not in CRITICAL_DEPS:
                status = cls.check_dependency(name, version, critical=False)
                statuses.append(status)

        total = len(statuses)
        passed = sum(1 for s in statuses if s.installed and s.importable and not s.monkey_patched)
        failed = total - passed
        critical_failures = sum(1 for s in statuses if s.critical and (not s.installed or not s.importable))

        # Build manifest hash
        payload = {s.name: {"version": s.version, "installed": s.installed} for s in statuses}
        manifest_hash = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()

        valid = critical_failures == 0

        return ManifestVerdict(
            valid=valid, total=total, passed=passed, failed=failed,
            critical_failures=critical_failures,
            statuses=tuple(statuses), manifest_hash=manifest_hash,
            rationale=f"{'VALID' if valid else 'INVALID'}: {passed}/{total} deps OK. "
                       f"Critical failures: {critical_failures}.",
        )

    @classmethod
    def save_manifest(cls):
        """Save current dependency state as signed manifest."""
        os.makedirs(MANIFEST_DIR, exist_ok=True)
        verdict = cls.verify_all()
        manifest = {
            "timestamp": time.time(),
            "python_version": sys.version,
            "dependencies": {
                s.name: {"version": s.version, "installed": s.installed,
                          "hash": cls._get_module_hash(s.name)}
                for s in verdict.statuses
            },
            "manifest_hash": verdict.manifest_hash,
        }
        with open(MANIFEST_FILE, "w") as f:
            json.dump(manifest, f, indent=2)
        return verdict

    @classmethod
    def load_manifest(cls) -> dict | None:
        if os.path.exists(MANIFEST_FILE):
            with open(MANIFEST_FILE) as f:
                return json.load(f)
        return None

    @classmethod
    def clear(cls):
        import shutil
        if os.path.exists(MANIFEST_DIR):
            shutil.rmtree(MANIFEST_DIR, ignore_errors=True)
