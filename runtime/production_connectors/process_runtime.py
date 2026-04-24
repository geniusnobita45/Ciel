"""
Ciel — Process Runtime (Phase 10) — REMEDIATED

LAW-01 + LAW-05 ENFORCED: Uses real psutil for process inspection.
No fake inspection. Real PIDs or honest failure.
"""

from __future__ import annotations

import psutil

from runtime.runtime_models import RuntimeExecution, RuntimeMode

SAFE_CLASSES: frozenset[str] = frozenset({
    "notepad", "calculator", "explorer_window", "temp_script", "test_runner", "dev_server",
})


class ProcessRuntime:
    """Constitutional process management. Real psutil or honest failure."""

    @staticmethod
    def execute(action: str, target: str, params: dict | None = None,
                mode: RuntimeMode = RuntimeMode.PRODUCTION,
                operator_approved: bool = False) -> RuntimeExecution:
        params = params or {}

        if mode == RuntimeMode.SIMULATION:
            return RuntimeExecution(
                mode=RuntimeMode.SIMULATION, connector_type="PROCESS",
                action=action, target=target, executed=False, success=True,
                simulation_declared=True,
                rationale=f"SIMULATION: {action} on '{target}'.",
            )

        if action == "INSPECT":
            try:
                procs = []
                for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_info"]):
                    info = p.info
                    name = info.get("name", "")
                    if target.lower() in name.lower():
                        mem = info.get("memory_info")
                        procs.append({
                            "pid": info["pid"], "name": name,
                            "cpu_percent": info.get("cpu_percent", 0),
                            "memory_mb": round(mem.rss / 1048576, 1) if mem else 0,
                        })
                    if len(procs) >= 20:
                        break
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="PROCESS",
                    action="INSPECT", target=target, executed=True, success=True,
                    post_state={"processes": procs, "count": len(procs), "real_psutil": True},
                    rationale=f"REAL: psutil found {len(procs)} processes matching '{target}'.",
                )
            except Exception as e:
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="PROCESS",
                    action="INSPECT", target=target, executed=True, success=False,
                    error=str(e)[:300],
                    rationale=f"REAL: psutil inspection failed: {e}",
                )

        if action == "TERMINATE":
            process_class = params.get("process_class", "")
            pid = params.get("pid")

            if process_class not in SAFE_CLASSES and not operator_approved:
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="PROCESS",
                    action="TERMINATE", target=target, executed=False, success=False,
                    error=f"Unknown class '{process_class}'. Operator required.",
                    rationale="Unknown termination = escalation.",
                )
            if pid:
                try:
                    proc = psutil.Process(pid)
                    proc_name = proc.name()
                    proc.terminate()
                    proc.wait(timeout=5)
                    return RuntimeExecution(
                        mode=RuntimeMode.PRODUCTION, connector_type="PROCESS",
                        action="TERMINATE", target=target, executed=True, success=True,
                        pre_state={"pid": pid, "name": proc_name, "running": True},
                        post_state={"pid": pid, "running": False, "real_kill": True},
                        rollback_reference=f"restart_{proc_name}",
                        rationale=f"REAL: Terminated PID {pid} ({proc_name}).",
                    )
                except psutil.NoSuchProcess:
                    return RuntimeExecution(
                        mode=RuntimeMode.PRODUCTION, connector_type="PROCESS",
                        action="TERMINATE", target=target, executed=True, success=False,
                        error=f"PID {pid} does not exist.",
                        rationale=f"REAL: Process {pid} not found. Cannot terminate.",
                    )
                except Exception as e:
                    return RuntimeExecution(
                        mode=RuntimeMode.PRODUCTION, connector_type="PROCESS",
                        action="TERMINATE", target=target, executed=True, success=False,
                        error=str(e)[:300],
                        rationale=f"REAL: Termination failed: {e}",
                    )
            else:
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="PROCESS",
                    action="TERMINATE", target=target, executed=False, success=False,
                    error="No PID provided. Cannot terminate without real PID.",
                    simulation_declared=True,
                    rationale="LAW-01: Terminate without PID is not real execution.",
                )

        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="PROCESS",
            action=action, target=target, executed=False, success=False,
            error=f"Unknown action: {action}", rationale="Action not recognized.",
        )
