"""Phase 10 Tests: Model Router — REMEDIATED. Fail closed."""
import pytest
from runtime.models.model_router import ModelRouter
from runtime.runtime_models import ModelCapability, ModelRoute

class TestFailClosed:
    def test_no_ollama_not_selected(self):
        """Without Ollama running, router must fail closed."""
        r = ModelRouter.route(ModelCapability.CODING)
        # On this machine, Ollama is not installed, so selected must be False
        assert not r.selected or "verified" in r.rationale.lower()
    def test_all_capabilities_governed(self):
        for cap in ModelCapability:
            r = ModelRouter.route(cap)
            assert r.audit_reason  # Every route must have audit reason

class TestDiscovery:
    def test_discover_returns_list(self):
        models = ModelRouter.discover_models()
        assert isinstance(models, list)

class TestLocalFirst:
    def test_local_model(self):
        assert ModelRouter.is_local("llama3:8b")
    def test_remote_gpt(self):
        assert not ModelRouter.is_local("gpt-4o")
    def test_remote_claude(self):
        assert not ModelRouter.is_local("claude-3-opus")
    def test_remote_gemini(self):
        assert not ModelRouter.is_local("gemini-pro")

class TestValidation:
    def test_remote_route_invalid(self):
        r = ModelRoute(capability=ModelCapability.CODING, model_name="gpt-4o",
                        selected=True, audit_reason="test")
        ok, msg = ModelRouter.validate_route(r)
        assert not ok and "LAW-04" in msg
    def test_unselected_invalid(self):
        r = ModelRoute(capability=ModelCapability.CODING, model_name="x",
                        selected=False, audit_reason="test")
        ok, msg = ModelRouter.validate_route(r)
        assert not ok

class TestAuditability:
    def test_config_auditable(self):
        config = ModelRouter.get_config()
        assert "CODING" in config

class TestProperties:
    def test_frozen(self):
        r = ModelRouter.route(ModelCapability.CODING)
        with pytest.raises(AttributeError):
            r.selected = True
    def test_deterministic(self):
        r1 = ModelRouter.route(ModelCapability.CODING)
        r2 = ModelRouter.route(ModelCapability.CODING)
        assert r1.model_name == r2.model_name
