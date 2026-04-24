"""
Ciel — Scheduler Runtime (Phase 10) — REMEDIATED

LAW-01 + LAW-05 ENFORCED: No in-memory-only scheduling.
Uses real Windows Task Scheduler (schtasks) or declares simulation.
"""

from __future__ import annotations

import subprocess

from runtime.runtime_models import RuntimeExecution, RuntimeMode


class SchedulerRuntime:
    """Constitutional scheduling. Real schtasks.exe or honest failure."""

    @classmethod
    def execute(cls, action: str, target: str, params: dict | None = None,
                mode: RuntimeMode = RuntimeMode.PRODUCTION) -> RuntimeExecution:
        params = params or {}

        if mode == RuntimeMode.SIMULATION:
            return RuntimeExecution(
                mode=RuntimeMode.SIMULATION, connector_type="SCHEDULER",
                action=action, target=target, executed=False, success=True,
                simulation_declared=True,
                rationale=f"SIMULATION: {action} '{target}'.",
            )

        if action == "SCHEDULE":
            schedule = params.get("schedule", "")
            visible = params.get("visible", True)
            command = params.get("command", "")

            if not visible:
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="SCHEDULER",
                    action="SCHEDULE", target=target, executed=False, success=False,
                    error="Invisible scheduling forbidden.",
                    rationale="LAW-05: Every task must be visible.",
                )
            if not schedule:
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="SCHEDULER",
                    action="SCHEDULE", target=target, executed=False, success=False,
                    error="No schedule provided.", rationale="Schedule required.",
                )
            if not command:
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="SCHEDULER",
                    action="SCHEDULE", target=target, executed=False, success=False,
                    simulation_declared=True,
                    error="No command provided. Cannot create real OS task without command.",
                    rationale="LAW-01: Real scheduling requires a real command to execute.",
                )
            # Real schtasks creation
            try:
                freq_map = {"daily": "DAILY", "hourly": "HOURLY", "weekly": "WEEKLY",
                            "once": "ONCE", "minute": "MINUTE"}
                sc = freq_map.get(schedule.lower(), "DAILY")
                schtask_cmd = f'schtasks /Create /TN "CIEL_{target}" /TR "{command}" /SC {sc} /F'
                result = subprocess.run(schtask_cmd, shell=True, capture_output=True,
                                         text=True, timeout=15)
                if result.returncode == 0:
                    return RuntimeExecution(
                        mode=RuntimeMode.PRODUCTION, connector_type="SCHEDULER",
                        action="SCHEDULE", target=target, executed=True, success=True,
                        post_state={"task_name": f"CIEL_{target}", "schedule": sc,
                                     "command": command, "real_os_task": True},
                        rollback_reference=f"schtasks /Delete /TN CIEL_{target} /F",
                        rationale=f"REAL: OS task 'CIEL_{target}' created. Schedule: {sc}.",
                    )
                else:
                    return RuntimeExecution(
                        mode=RuntimeMode.PRODUCTION, connector_type="SCHEDULER",
                        action="SCHEDULE", target=target, executed=True, success=False,
                        error=result.stderr[:300],
                        rationale=f"REAL: schtasks failed: {result.stderr[:200]}",
                    )
            except (subprocess.TimeoutExpired, OSError) as e:
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="SCHEDULER",
                    action="SCHEDULE", target=target, executed=True, success=False,
                    error=str(e)[:300], rationale=f"Real scheduling error: {e}",
                )

        if action == "CANCEL":
            try:
                result = subprocess.run(
                    f'schtasks /Delete /TN "CIEL_{target}" /F',
                    shell=True, capture_output=True, text=True, timeout=15,
                )
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="SCHEDULER",
                    action="CANCEL", target=target, executed=True,
                    success=result.returncode == 0,
                    post_state={"cancelled": target, "real_os_task": True},
                    error=result.stderr[:200] if result.returncode != 0 else None,
                    rationale=f"REAL: schtasks delete CIEL_{target}. RC={result.returncode}.",
                )
            except (subprocess.TimeoutExpired, OSError) as e:
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="SCHEDULER",
                    action="CANCEL", target=target, executed=True, success=False,
                    error=str(e)[:300], rationale=f"Cancel error: {e}",
                )

        if action == "LIST":
            try:
                result = subprocess.run(
                    'schtasks /Query /FO CSV /NH | findstr CIEL_',
                    shell=True, capture_output=True, text=True, timeout=15,
                )
                tasks = [line.strip() for line in result.stdout.strip().split("\n") if line.strip()]
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="SCHEDULER",
                    action="LIST", target="all", executed=True, success=True,
                    post_state={"tasks": tasks, "count": len(tasks), "real_os_query": True},
                    rationale=f"REAL: Found {len(tasks)} CIEL tasks in OS scheduler.",
                )
            except (subprocess.TimeoutExpired, OSError) as e:
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="SCHEDULER",
                    action="LIST", target="all", executed=True, success=False,
                    error=str(e)[:300], rationale=f"List error: {e}",
                )

        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="SCHEDULER",
            action=action, target=target, executed=False, success=False,
            error=f"Unknown: {action}", rationale="Action not recognized.",
        )
