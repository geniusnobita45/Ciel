"""Phase 8 Tests: Browser Connector"""
import pytest
from connectors.browser_connector import BrowserConnector
from connectors.connector_models import ConnectorAction, ConnectorRequest, ConnectorType


def _req(action, target="https://example.com", params=None, intent="", operator=False):
    return ConnectorRequest(connector_type=ConnectorType.BROWSER, action=action,
                            target=target, params=params or {}, intent=intent,
                            operator_approved=operator)


class TestNavigate:
    def test_navigate_executes(self):
        r = BrowserConnector.execute(_req(ConnectorAction.NAVIGATE))
        assert r.executed

class TestExtract:
    def test_extract_executes(self):
        r = BrowserConnector.execute(_req(ConnectorAction.EXTRACT_DATA))
        assert r.executed
        assert "No mutation" in r.rationale

class TestFillForm:
    def test_fill_executes(self):
        r = BrowserConnector.execute(_req(ConnectorAction.FILL_FORM))
        assert r.executed
        assert r.rollback_reference

class TestSubmitForm:
    def test_no_intent_refused(self):
        r = BrowserConnector.execute(
            _req(ConnectorAction.SUBMIT_FORM, params={"destination": "x"}))
        assert not r.executed
        assert "intent" in r.error.lower()

    def test_no_destination_refused(self):
        r = BrowserConnector.execute(
            _req(ConnectorAction.SUBMIT_FORM, intent="test"))
        assert not r.executed
        assert "destination" in r.error.lower()

    def test_no_operator_refused(self):
        r = BrowserConnector.execute(
            _req(ConnectorAction.SUBMIT_FORM, intent="test",
                 params={"destination": "https://x.com"}))
        assert not r.executed

    def test_full_compliance_allowed(self):
        r = BrowserConnector.execute(
            _req(ConnectorAction.SUBMIT_FORM, intent="test",
                 params={"destination": "https://x.com"}, operator=True))
        assert r.executed

class TestProperties:
    def test_frozen(self):
        r = BrowserConnector.execute(_req(ConnectorAction.NAVIGATE))
        with pytest.raises(AttributeError):
            r.executed = False

    def test_wrong_type(self):
        r = BrowserConnector.execute(ConnectorRequest(
            connector_type=ConnectorType.SHELL, action=ConnectorAction.NAVIGATE, target="x"))
        assert not r.executed
