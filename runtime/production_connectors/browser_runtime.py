"""
Ciel — Browser Runtime (Phase 10) — REMEDIATED

LAW-01 ENFORCED: No fake execution. If no real browser backend exists,
executed=False, simulation_declared=True. Period.

Real execution requires Playwright. If unavailable, declare simulation.
"""

from __future__ import annotations

from runtime.runtime_models import RuntimeExecution, RuntimeMode

# Probe for real browser backend at import time
_PLAYWRIGHT_AVAILABLE = False
try:
    from playwright.sync_api import sync_playwright
    _PLAYWRIGHT_AVAILABLE = True
except ImportError:
    pass


def _no_backend(action: str, target: str, reason: str) -> RuntimeExecution:
    """LAW-01: No real browser backend. Declare simulation. No fake execution."""
    return RuntimeExecution(
        mode=RuntimeMode.PRODUCTION, connector_type="BROWSER",
        action=action, target=target, executed=False, success=False,
        simulation_declared=True,
        error=f"NO_REAL_BACKEND: {reason}",
        rationale=f"LAW-01: Browser backend unavailable. {reason}. "
                   f"executed=False. simulation_declared=True. No lies.",
    )


class BrowserRuntime:
    """Constitutional browser execution. Real or nothing."""

    @staticmethod
    def execute(action: str, target: str, params: dict | None = None,
                mode: RuntimeMode = RuntimeMode.PRODUCTION,
                intent: str = "", operator_approved: bool = False) -> RuntimeExecution:
        params = params or {}

        if mode == RuntimeMode.SIMULATION:
            return RuntimeExecution(
                mode=RuntimeMode.SIMULATION, connector_type="BROWSER",
                action=action, target=target, executed=False, success=True,
                simulation_declared=True,
                rationale=f"SIMULATION: {action} on '{target}'. No real execution.",
            )

        if not _PLAYWRIGHT_AVAILABLE:
            return _no_backend(action, target, "Playwright not installed")

        # --- REAL EXECUTION PATHS (only reached if Playwright exists) ---
        if action == "NAVIGATE":
            try:
                with sync_playwright() as p:
                    browser = p.chromium.launch(headless=True)
                    page = browser.new_page()
                    page.goto(target, timeout=15000)
                    title = page.title()
                    browser.close()
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="BROWSER",
                    action="NAVIGATE", target=target, executed=True, success=True,
                    post_state={"url": target, "title": title},
                    rationale=f"REAL: Navigated to '{target}'. Title: '{title}'.",
                )
            except Exception as e:
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="BROWSER",
                    action="NAVIGATE", target=target, executed=True, success=False,
                    error=str(e)[:300],
                    rationale=f"REAL: Navigation failed: {e}",
                )

        if action == "EXTRACT_DATA":
            try:
                with sync_playwright() as p:
                    browser = p.chromium.launch(headless=True)
                    page = browser.new_page()
                    page.goto(target, timeout=15000)
                    text = page.inner_text("body")[:2000]
                    browser.close()
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="BROWSER",
                    action="EXTRACT_DATA", target=target, executed=True, success=True,
                    post_state={"extracted_length": len(text)},
                    rationale=f"REAL: Extracted {len(text)} chars from '{target}'.",
                )
            except Exception as e:
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="BROWSER",
                    action="EXTRACT_DATA", target=target, executed=True, success=False,
                    error=str(e)[:300],
                    rationale=f"REAL: Extraction failed: {e}",
                )

        if action == "FILL_FORM":
            return _no_backend(action, target,
                               "Form filling requires page-specific selectors — not implemented yet")

        if action == "SUBMIT_FORM":
            dest = params.get("destination", "")
            if not intent:
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="BROWSER",
                    action="SUBMIT_FORM", target=target, executed=False, success=False,
                    error="No intent.", rationale="Form submission requires intent.",
                )
            if not dest:
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="BROWSER",
                    action="SUBMIT_FORM", target=target, executed=False, success=False,
                    error="No destination.", rationale="Form submission requires destination.",
                )
            if not operator_approved:
                return RuntimeExecution(
                    mode=RuntimeMode.PRODUCTION, connector_type="BROWSER",
                    action="SUBMIT_FORM", target=target, executed=False, success=False,
                    error="Operator approval required.",
                    rationale="External mutation requires operator.",
                )
            return _no_backend(action, target,
                               "Form submission requires page-specific selectors — not implemented yet")

        return RuntimeExecution(
            mode=RuntimeMode.PRODUCTION, connector_type="BROWSER",
            action=action, target=target, executed=False, success=False,
            error=f"Unknown: {action}", rationale="Action not recognized.",
        )
