"""Phase 10 Tests: API Runtime"""
import pytest
from runtime.production_connectors.api_runtime import ApiRuntime
from runtime.runtime_models import RuntimeMode

class TestRetryGovernance:
    def test_retry_without_hypothesis(self):
        r = ApiRuntime.execute("https://example.com", {"method": "POST", "is_retry": True})
        assert not r.executed
    def test_retry_with_hypothesis(self):
        r = ApiRuntime.execute("https://example.com", {"method": "POST", "is_retry": True,
            "causal_hypothesis": "Server restarted"})
        assert r.executed
class TestSimulation:
    def test_simulation(self):
        r = ApiRuntime.execute("https://x.com", mode=RuntimeMode.SIMULATION)
        assert not r.executed and r.simulation_declared
class TestRealRequest:
    def test_invalid_url(self):
        r = ApiRuntime.execute("https://this-does-not-exist-xyz-12345.com", {"timeout": 2})
        assert r.executed and not r.success
class TestProperties:
    def test_frozen(self):
        r = ApiRuntime.execute("x", mode=RuntimeMode.SIMULATION)
        with pytest.raises(AttributeError):
            r.executed = False
