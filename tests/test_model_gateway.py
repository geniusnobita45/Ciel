"""Phase 11 Tests: Constitutional Remote Model Gateway"""
import pytest
from runtime.gateway.model_gateway import ModelGateway, ModelProvider, _PROVIDERS
from runtime.runtime_models import ModelCapability
from runtime.persistence.persistent_state import PersistentState

@pytest.fixture(autouse=True)
def clean():
    ModelGateway.reset()
    PersistentState.clear()
    yield
    ModelGateway.reset()
    PersistentState.clear()

class TestFailClosed:
    def test_no_provider_not_selected(self):
        r = ModelGateway.route(ModelCapability.CODING)
        assert not r.selected
        assert "FAIL CLOSED" in r.rationale
    def test_all_capabilities_fail_closed(self):
        for cap in ModelCapability:
            r = ModelGateway.route(cap)
            assert not r.selected
            assert r.audit_reason

class TestProviderRegistration:
    def test_register(self):
        p = ModelProvider("openai", "https://api.openai.com", "openai_key",
                           ["gpt-4o", "gpt-4o-mini"])
        assert ModelGateway.register_provider(p)
        assert "openai" in ModelGateway.list_providers()
    def test_register_no_key(self):
        p = ModelProvider("bad", "url", "", ["model"])
        assert not ModelGateway.register_provider(p)
    def test_route_with_provider(self):
        p = ModelProvider("openai", "https://api.openai.com", "openai_key",
                           ["gpt-4o", "gpt-4o-mini"])
        ModelGateway.register_provider(p)
        r = ModelGateway.route(ModelCapability.CODING)
        assert r.selected
        assert "GOVERNED" in r.rationale

class TestRedaction:
    def test_redact_password(self):
        prompt = "Use password=hunter2 to connect"
        redacted, found = ModelGateway.redact_prompt(prompt)
        assert "password" in found
        assert "hunter2" not in redacted
    def test_redact_api_key(self):
        prompt = "The api_key=sk-12345 is needed"
        redacted, found = ModelGateway.redact_prompt(prompt)
        assert "api_key" in found
        assert "sk-12345" not in redacted
    def test_clean_prompt(self):
        prompt = "Write a function to sort a list"
        redacted, found = ModelGateway.redact_prompt(prompt)
        assert len(found) == 0
        assert redacted == prompt

class TestCostGovernance:
    def test_initial_cost_zero(self):
        assert ModelGateway.get_session_cost() == 0.0
    def test_set_limit(self):
        ModelGateway.set_cost_limit(5.0)
        # No assertion needed — just verify no crash

class TestExecuteFailClosed:
    def test_no_provider(self):
        result = ModelGateway.execute(ModelCapability.CODING, "Write hello world")
        assert not result["success"]
        assert result.get("simulation_declared")

class TestRoutingTable:
    def test_get_routing_table(self):
        table = ModelGateway.get_routing_table()
        assert "CODING" in table
        assert "SECURITY" in table
        assert "FALLBACK" in table

class TestAuditTrail:
    def test_execution_audited(self):
        ModelGateway.execute(ModelCapability.CODING, "test prompt")
        log = PersistentState.get_audit_log()
        assert len(log) >= 1
        assert log[0]["connector"] == "MODEL_GATEWAY"
