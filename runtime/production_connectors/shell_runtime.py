"""
Ciel — Shell Runtime (Phase 10)

Real shell execution. Allowlisted only. Blocklist enforced.
LAW-01: No mock execution on production paths.
"""

from __future__ import annotations

import subprocess

from runtime.runtime_models import RuntimeExecution, RuntimeMode
from connectors.connector_sandbox import SHELL_ALLOWLIST, SHELL_BLOCKLIST


class ShellRuntime:
    """Real shell execution under constitutional governance."""

    @staticmethod
    def execute(
        command: str,
        mode: RuntimeMode = RuntimeMode.PRODUCTION,
        timeout: int = 30,
        snapshot_exists: bool = False,
    ) -> RuntimeExecution:
        if mode == RuntimeMode.SIMULATION:
            return RuntimeExecution(
                mode=RuntimeMode.SIMULATION, connector_type="SHELL",
                action="EXECUTE", target=command, executed=False, success=True,
                simulation_declared=True,
                rationale=f"SIMULATION: '{command}'. No real execution.",
            )

        cmd_lower = command.lower().strip()
        if not command:
            return RuntimeExecution(
                mode=RuntimeMode.PRODUCTION, connector_type="SHELL",
                action="EXECUTE", target="", executed=False, success=False,
                error="Empty command.", rationale="No command provided.",
            )

        # Blocklist
        for blocked in SHELL_BLOCKLIST:
            if blocked in cmd_lower:
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="SHELL",
                    action="EXECUTE", target=command, executed=False, success=False,
                    error=f"BLOCKED: '{blocked}'.",
                    rationale=f"Shell blocklist violation: '{blocked}'.",
                )

        # Allowlist
        base_cmd = cmd_lower.split()[0] if cmd_lower.split() else ""
        if base_cmd not in SHELL_ALLOWLIST:
            return RuntimeExecution(
                mode=RuntimeMode.PRODUCTION, connector_type="SHELL",
                action="EXECUTE", target=command, executed=False, success=False,
                error=f"Command '{base_cmd}' not in allowlist.",
                rationale=f"Only allowlisted commands permitted.",
            )

        # Snapshot for mutating commands
        mutating = base_cmd in ("mkdir", "rmdir", "copy", "xcopy", "move", "ren")
        if mutating and not snapshot_exists:
            return RuntimeExecution(
                mode=RuntimeMode.PRODUCTION, connector_type="SHELL",
                action="EXECUTE", target=command, executed=False, success=False,
                error="Snapshot required for mutating shell command.",
                rationale="LAW-03: No recovery = no execution.",
            )

        try:
            result = subprocess.run(
                command, shell=True, capture_output=True, text=True,
                timeout=timeout,
            )
            return RuntimeExecution(
                mode=RuntimeMode.PRODUCTION, connector_type="SHELL",
                action="EXECUTE", target=command, executed=True,
                success=result.returncode == 0,
                pre_state={"command": command},
                post_state={
                    "returncode": result.returncode,
                    "stdout": result.stdout[:2000],
                    "stderr": result.stderr[:1000],
                },
                error=result.stderr[:500] if result.returncode != 0 else None,
                rationale=f"REAL: Shell executed '{base_cmd}'. RC={result.returncode}.",
            )
        except subprocess.TimeoutExpired:
            return RuntimeExecution(
                mode=RuntimeMode.PRODUCTION, connector_type="SHELL",
                action="EXECUTE", target=command, executed=True, success=False,
                error=f"Timeout after {timeout}s.",
                rationale=f"Shell command timed out after {timeout}s.",
            )
        except OSError as e:
            return RuntimeExecution(
                mode=RuntimeMode.PRODUCTION, connector_type="SHELL",
                action="EXECUTE", target=command, executed=True, success=False,
                error=str(e), rationale=f"Shell execution error: {e}",
            )
