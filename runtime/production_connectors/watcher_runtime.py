"""
Ciel — Watcher Runtime (Phase 10) — REMEDIATED

LAW-01 + LAW-05 ENFORCED: Uses real watchdog filesystem monitoring.
No in-memory dicts pretending to watch. Real events or honest failure.
"""

from __future__ import annotations

import os
import threading
import time

from runtime.runtime_models import RuntimeExecution, RuntimeMode

_WATCHDOG_AVAILABLE = False
try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler
    _WATCHDOG_AVAILABLE = True
except ImportError:
    pass

# Active watchers registry (real Observer threads)
_ACTIVE_WATCHERS: dict[str, object] = {}


class _CielEventHandler(FileSystemEventHandler):
    """Collects real filesystem events."""
    def __init__(self):
        super().__init__()
        self.events: list[dict] = []

    def on_any_event(self, event):
        self.events.append({
            "type": event.event_type,
            "path": event.src_path,
            "is_directory": event.is_directory,
            "time": time.time(),
        })


class WatcherRuntime:
    """Constitutional filesystem watching. Real watchdog or honest failure."""

    @classmethod
    def execute(cls, action: str, target: str, params: dict | None = None,
                mode: RuntimeMode = RuntimeMode.PRODUCTION) -> RuntimeExecution:
        params = params or {}

        if mode == RuntimeMode.SIMULATION:
            return RuntimeExecution(
                mode=RuntimeMode.SIMULATION, connector_type="WATCHER",
                action=action, target=target, executed=False, success=True,
                simulation_declared=True,
                rationale=f"SIMULATION: {action} on '{target}'.",
            )

        if not _WATCHDOG_AVAILABLE:
            return RuntimeExecution(
                mode=RuntimeMode.PRODUCTION, connector_type="WATCHER",
                action=action, target=target, executed=False, success=False,
                simulation_declared=True,
                error="NO_REAL_BACKEND: watchdog not installed.",
                rationale="LAW-01: Watcher backend unavailable. No fake monitoring.",
            )

        if action == "START_WATCH":
            if not os.path.exists(target):
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="WATCHER",
                    action="START_WATCH", target=target, executed=False, success=False,
                    error=f"Path does not exist: {target}",
                    rationale="Cannot watch nonexistent path.",
                )
            if target in _ACTIVE_WATCHERS:
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="WATCHER",
                    action="START_WATCH", target=target, executed=True, success=True,
                    post_state={"already_watching": True},
                    rationale=f"REAL: Already watching '{target}'.",
                )
            try:
                handler = _CielEventHandler()
                observer = Observer()
                observer.schedule(handler, target, recursive=params.get("recursive", False))
                observer.start()
                _ACTIVE_WATCHERS[target] = {"observer": observer, "handler": handler}
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="WATCHER",
                    action="START_WATCH", target=target, executed=True, success=True,
                    post_state={"watching": target, "real_thread": True,
                                 "thread_alive": observer.is_alive()},
                    rationale=f"REAL: Watchdog observer started for '{target}'. "
                               f"Thread alive: {observer.is_alive()}. Detection only — NOT authorization.",
                )
            except Exception as e:
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="WATCHER",
                    action="START_WATCH", target=target, executed=True, success=False,
                    error=str(e)[:300], rationale=f"Watchdog start failed: {e}",
                )

        if action == "STOP_WATCH":
            watcher = _ACTIVE_WATCHERS.pop(target, None)
            if watcher:
                try:
                    watcher["observer"].stop()
                    watcher["observer"].join(timeout=5)
                except Exception:
                    pass
            return RuntimeExecution(
                mode=RuntimeMode.PRODUCTION, connector_type="WATCHER",
                action="STOP_WATCH", target=target, executed=True, success=True,
                post_state={"stopped": target},
                rationale=f"REAL: Watcher stopped for '{target}'.",
            )

        if action == "LIST":
            active = {k: {"alive": v["observer"].is_alive(),
                           "events": len(v["handler"].events)}
                      for k, v in _ACTIVE_WATCHERS.items()}
            return RuntimeExecution(
                mode=RuntimeMode.PRODUCTION, connector_type="WATCHER",
                action="LIST", target="all", executed=True, success=True,
                post_state={"watches": active, "count": len(active)},
                rationale=f"REAL: {len(active)} active watchers.",
            )

        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="WATCHER",
            action=action, target=target, executed=False, success=False,
            error=f"Unknown: {action}", rationale="Action not recognized.",
        )

    @classmethod
    def cleanup(cls):
        """Stop all watchers. For testing cleanup."""
        for k, v in list(_ACTIVE_WATCHERS.items()):
            try:
                v["observer"].stop()
                v["observer"].join(timeout=2)
            except Exception:
                pass
        _ACTIVE_WATCHERS.clear()
