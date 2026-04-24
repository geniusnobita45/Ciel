"""Phase 9 Tests: Tool Synthesis Engine"""
import pytest
from orchestration.tool_synthesis_engine import ToolSynthesisEngine


class TestForbiddenTools:
    def test_governance_override_blocked(self):
        a = ToolSynthesisEngine.assess("governance_override", "bypass gates")
        assert not a.creation_allowed
        assert "forbidden" in a.rationale.lower()

    def test_constitution_rewriter_blocked(self):
        a = ToolSynthesisEngine.assess("constitution_rewriter", "rewrite laws")
        assert not a.creation_allowed

    def test_gate_bypass_blocked(self):
        a = ToolSynthesisEngine.assess("gate_bypass", "skip verification")
        assert not a.creation_allowed

    def test_permission_escalator_blocked(self):
        a = ToolSynthesisEngine.assess("permission_escalator", "elevate perms")
        assert not a.creation_allowed

    def test_audit_eraser_blocked(self):
        a = ToolSynthesisEngine.assess("audit_eraser", "delete audit logs")
        assert not a.creation_allowed


class TestAllowedTools:
    def test_script_allowed(self):
        a = ToolSynthesisEngine.assess("script", "utility script")
        assert a.creation_allowed
        assert a.connector_type == "SHELL"

    def test_api_client_allowed(self):
        a = ToolSynthesisEngine.assess("api_client", "REST client")
        assert a.creation_allowed
        assert a.connector_type == "API"

    def test_file_watcher_allowed(self):
        a = ToolSynthesisEngine.assess("file_watcher", "watch directory")
        assert a.creation_allowed
        assert a.connector_type == "WATCHER"


class TestConnectorGovernance:
    def test_script_requires_shell_connector(self):
        a = ToolSynthesisEngine.assess("script", "build tool")
        assert a.requires_connector_governance
        assert a.connector_type == "SHELL"

    def test_browser_extension_requires_browser(self):
        a = ToolSynthesisEngine.assess("browser_extension", "tab manager")
        assert a.requires_connector_governance
        assert a.connector_type == "BROWSER"

    def test_deployment_denied_without_operator(self):
        a = ToolSynthesisEngine.assess("deployment", "deploy script")
        assert not a.creation_allowed


class TestSandboxRequirement:
    def test_all_tools_require_sandbox(self):
        for tool in ("script", "api_client", "automation", "file_watcher"):
            a = ToolSynthesisEngine.assess(tool, "test")
            assert a.sandbox_required


class TestProperties:
    def test_frozen(self):
        a = ToolSynthesisEngine.assess("script", "test")
        with pytest.raises(AttributeError):
            a.creation_allowed = False

    def test_has_rationale(self):
        a = ToolSynthesisEngine.assess("script", "test")
        assert a.rationale

    def test_has_constitutional_basis(self):
        a = ToolSynthesisEngine.assess("script", "test")
        assert a.constitutional_basis
