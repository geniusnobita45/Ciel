"""Ciel — API Runtime (Phase 10). Real HTTP requests. Retry requires causal hypothesis."""
from __future__ import annotations
import urllib.request, urllib.error, json
from runtime.runtime_models import RuntimeExecution, RuntimeMode

class ApiRuntime:
    @staticmethod
    def execute(target: str, params: dict | None = None,
                mode: RuntimeMode = RuntimeMode.PRODUCTION) -> RuntimeExecution:
        params = params or {}
        method = params.get("method", "GET").upper()
        is_retry = params.get("is_retry", False)
        causal = params.get("causal_hypothesis", "")
        timeout = params.get("timeout", 10)
        if mode == RuntimeMode.SIMULATION:
            return RuntimeExecution(mode=RuntimeMode.SIMULATION, connector_type="API",
                action="API_REQUEST", target=target, executed=False, success=True,
                simulation_declared=True, rationale=f"SIMULATION: {method} → '{target}'.")
        if is_retry and not causal:
            return RuntimeExecution(mode=RuntimeMode.PRODUCTION, connector_type="API",
                action="API_REQUEST", target=target, executed=False, success=False,
                error="Retry without causal hypothesis.",
                rationale="LAW: Retry ≠ repeat. Must explain why retry can succeed.")
        try:
            req = urllib.request.Request(target, method=method)
            body = params.get("body")
            data = json.dumps(body).encode() if body else None
            for k, v in params.get("headers", {}).items():
                req.add_header(k, v)
            resp = urllib.request.urlopen(req, data=data, timeout=timeout)
            return RuntimeExecution(mode=RuntimeMode.PRODUCTION, connector_type="API",
                action="API_REQUEST", target=target, executed=True, success=True,
                pre_state={"method": method}, post_state={"status": resp.status, "method": method},
                rollback_reference=f"api_compensate_{method}_{target}" if method != "GET" else None,
                rationale=f"REAL: API {method} → '{target}'. Status: {resp.status}.")
        except (urllib.error.URLError, urllib.error.HTTPError, OSError) as e:
            return RuntimeExecution(mode=RuntimeMode.PRODUCTION, connector_type="API",
                action="API_REQUEST", target=target, executed=True, success=False,
                error=str(e)[:500], rationale=f"API request failed: {e}")
