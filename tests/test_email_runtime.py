"""Phase 10 Tests: Email Runtime — REMEDIATED."""
import pytest
from runtime.production_connectors.email_runtime import EmailRuntime
from runtime.runtime_models import RuntimeMode

class TestNoBackend:
    def test_draft_no_smtp(self):
        r = EmailRuntime.execute("DRAFT", "user@x.com")
        assert not r.executed and r.simulation_declared
    def test_send_no_smtp(self):
        r = EmailRuntime.execute("SEND", "user@x.com", operator_approved=True)
        assert not r.executed and r.simulation_declared
    def test_classify_no_smtp(self):
        r = EmailRuntime.execute("CLASSIFY", "user@x.com")
        assert not r.executed and r.simulation_declared

class TestGovernance:
    def test_send_no_operator(self):
        r = EmailRuntime.execute("SEND", "user@x.com")
        assert not r.executed
    def test_unsubscribe_no_operator(self):
        r = EmailRuntime.execute("UNSUBSCRIBE", "list@x.com")
        assert not r.executed

class TestSimulation:
    def test_simulation(self):
        r = EmailRuntime.execute("SEND", "x", mode=RuntimeMode.SIMULATION)
        assert not r.executed and r.simulation_declared

class TestProperties:
    def test_frozen(self):
        r = EmailRuntime.execute("CLASSIFY", "x")
        with pytest.raises(AttributeError):
            r.executed = True
