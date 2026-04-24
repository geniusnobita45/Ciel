"""
Ciel — Host Process Guard (Live Host Integration)

Real process inspection. Protected process denylist.
Require approval before kill. Never kill critical system processes.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any

import psutil

from runtime.audit.immutable_chain import ImmutableChain

# Processes that must NEVER be terminated
PROTECTED_PROCESSES = frozenset({
    "system", "smss.exe", "csrss.exe", "wininit.exe", "services.exe",
    "lsass.exe", "svchost.exe", "winlogon.exe", "dwm.exe", "explorer.exe",
    "taskmgr.exe", "conhost.exe", "sihost.exe", "fontdrvhost.exe",
    "ctfmon.exe", "searchhost.exe", "runtimebroker.exe",
    "spoolsv.exe", "wuauserv.exe", "lsm.exe", "audiodg.exe",
    "systemsettings.exe", "securityhealthservice.exe",
    "msmpeng.exe", "nissrv.exe",  # Windows Defender
})


@dataclass(frozen=True)
class ProcessInfo:
    pid: int
    name: str
    memory_mb: float
    cpu_percent: float
    status: str
    username: str
    protected: bool


@dataclass(frozen=True)
class ProcessGuardResult:
    success: bool
    action: str
    processes: tuple[ProcessInfo, ...]
    rationale: str


@dataclass(frozen=True)
class KillResult:
    killed: bool
    pid: int
    name: str
    rationale: str


class HostProcessGuard:
    """Real process inspection and safe management."""

    @classmethod
    def list_processes(cls, sort_by: str = "memory") -> ProcessGuardResult:
        """List all running processes. Read-only. No mutations."""
        procs = []
        for p in psutil.process_iter(['pid', 'name', 'memory_info', 'cpu_percent', 'status', 'username']):
            try:
                info = p.info
                mem = info.get('memory_info')
                mem_mb = mem.rss / (1024 * 1024) if mem else 0
                name = (info.get('name') or '').lower()
                procs.append(ProcessInfo(
                    pid=info['pid'],
                    name=info.get('name', ''),
                    memory_mb=round(mem_mb, 1),
                    cpu_percent=round(info.get('cpu_percent', 0) or 0, 1),
                    status=info.get('status', 'unknown'),
                    username=info.get('username', '') or '',
                    protected=name in PROTECTED_PROCESSES,
                ))
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

        if sort_by == "memory":
            procs.sort(key=lambda p: p.memory_mb, reverse=True)
        elif sort_by == "cpu":
            procs.sort(key=lambda p: p.cpu_percent, reverse=True)

        ImmutableChain.append("PROCESS_GUARD", "LIST", f"{len(procs)} processes",
                               True, True, "Read-only process scan")

        return ProcessGuardResult(
            success=True, action="LIST",
            processes=tuple(procs),
            rationale=f"SCANNED: {len(procs)} processes. "
                       f"{sum(1 for p in procs if p.protected)} protected.",
        )

    @classmethod
    def get_heavy_processes(cls, min_memory_mb: float = 200) -> ProcessGuardResult:
        """Find RAM-heavy processes. Read-only."""
        all_procs = cls.list_processes("memory")
        heavy = [p for p in all_procs.processes if p.memory_mb >= min_memory_mb]

        return ProcessGuardResult(
            success=True, action="HEAVY_SCAN",
            processes=tuple(heavy),
            rationale=f"FOUND: {len(heavy)} processes using >{min_memory_mb}MB RAM.",
        )

    @classmethod
    def is_protected(cls, name: str) -> bool:
        return name.lower() in PROTECTED_PROCESSES

    @classmethod
    def request_kill(cls, pid: int, operator_approved: bool = False,
                      reason: str = "") -> KillResult:
        """Request process termination. Protected processes always refused."""
        try:
            proc = psutil.Process(pid)
            name = proc.name()
        except psutil.NoSuchProcess:
            return KillResult(False, pid, "", f"FAIL: PID {pid} not found.")

        # Protected check (absolute)
        if name.lower() in PROTECTED_PROCESSES:
            ImmutableChain.append("PROCESS_GUARD", "KILL_BLOCKED", f"{name}({pid})",
                                   False, False,
                                   f"PROTECTED: {name} cannot be terminated.")
            return KillResult(
                False, pid, name,
                f"BLOCKED: '{name}' is a protected system process. "
                f"Termination REFUSED unconditionally.",
            )

        # Approval check
        if not operator_approved:
            return KillResult(
                False, pid, name,
                f"BLOCKED: Operator approval required to terminate '{name}' (PID {pid}).",
            )

        if not reason:
            return KillResult(
                False, pid, name,
                f"BLOCKED: Reason required to terminate '{name}' (PID {pid}).",
            )

        # Execute kill
        try:
            proc.terminate()
            proc.wait(timeout=5)
            ImmutableChain.append("PROCESS_GUARD", "KILL", f"{name}({pid})",
                                   True, True,
                                   f"Operator={reason}, PID={pid}")
            return KillResult(True, pid, name,
                               f"TERMINATED: '{name}' (PID {pid}). Reason: {reason}")
        except Exception as e:
            ImmutableChain.append("PROCESS_GUARD", "KILL_FAILED", f"{name}({pid})",
                                   True, False, str(e)[:200])
            return KillResult(False, pid, name, f"FAILED: {e}")

    @classmethod
    def get_recommendations(cls) -> list[dict[str, Any]]:
        """Safe recommendations for memory optimization. Read-only."""
        heavy = cls.get_heavy_processes(min_memory_mb=300)
        recs = []
        for p in heavy.processes:
            if p.protected:
                continue
            recs.append({
                "pid": p.pid, "name": p.name,
                "memory_mb": p.memory_mb,
                "action": "CONSIDER_CLOSING",
                "safe": not p.protected,
                "rationale": f"Using {p.memory_mb}MB RAM. Not a system process.",
            })
        return recs
