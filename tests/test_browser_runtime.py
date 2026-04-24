"""Phase 11 Tests: Browser Runtime — Real Playwright. Real browser."""
import pytest
from runtime.production_connectors.browser_runtime import BrowserRuntime, _PLAYWRIGHT_AVAILABLE
from runtime.runtime_models import RuntimeMode

class TestRealBrowser:
    @pytest.mark.skipif(not _PLAYWRIGHT_AVAILABLE, reason="Playwright not installed")
    def test_navigate_real(self):
        """REAL: Browser must open and navigate."""
        r = BrowserRuntime.execute("NAVIGATE", "https://example.com")
        assert r.executed and r.success
        assert r.post_state.get("title")
        assert "REAL" in r.rationale
    @pytest.mark.skipif(not _PLAYWRIGHT_AVAILABLE, reason="Playwright not installed")
    def test_extract_real(self):
        """REAL: Browser must extract page text."""
        r = BrowserRuntime.execute("EXTRACT_DATA", "https://example.com")
        assert r.executed and r.success
        assert r.post_state.get("extracted_length", 0) > 0
    @pytest.mark.skipif(not _PLAYWRIGHT_AVAILABLE, reason="Playwright not installed")
    def test_bad_url_fails(self):
        """REAL: Bad URL must fail explicitly."""
        r = BrowserRuntime.execute("NAVIGATE", "https://thisdomaindoesnotexist12345.xyz")
        assert r.executed and not r.success

class TestGovernance:
    def test_submit_no_intent(self):
        r = BrowserRuntime.execute("SUBMIT_FORM", "x", {"destination": "x"})
        assert not r.executed
    def test_submit_no_destination(self):
        r = BrowserRuntime.execute("SUBMIT_FORM", "x", intent="test")
        assert not r.executed
    def test_submit_no_operator(self):
        r = BrowserRuntime.execute("SUBMIT_FORM", "x", {"destination": "x"}, intent="test")
        assert not r.executed

class TestSimulation:
    def test_simulation(self):
        r = BrowserRuntime.execute("NAVIGATE", "x", mode=RuntimeMode.SIMULATION)
        assert not r.executed and r.simulation_declared

class TestProperties:
    def test_frozen(self):
        r = BrowserRuntime.execute("NAVIGATE", "x", mode=RuntimeMode.SIMULATION)
        with pytest.raises(AttributeError):
            r.executed = True
