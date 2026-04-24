"""Phase 8 Tests: API Connector"""
import pytest
from connectors.api_connector import ApiConnector
from connectors.connector_models import ConnectorAction, ConnectorRequest, ConnectorType


def _req(params=None):
    return ConnectorRequest(connector_type=ConnectorType.API,
                            action=ConnectorAction.API_REQUEST,
                            target="https://api.example.com/v1", params=params or {})


class TestApiExecution:
    def test_get_request(self):
        r = ApiConnector.execute(_req({"method": "GET"}))
        assert r.executed
        assert r.rollback_reference is None  # GET has no rollback

    def test_post_request(self):
        r = ApiConnector.execute(_req({"method": "POST"}))
        assert r.executed
        assert r.rollback_reference  # POST has rollback

class TestRetryGovernance:
    def test_retry_without_hypothesis_refused(self):
        r = ApiConnector.execute(_req({"method": "POST", "is_retry": True}))
        assert not r.executed
        assert "causal hypothesis" in r.error.lower()

    def test_retry_with_hypothesis_allowed(self):
        r = ApiConnector.execute(_req({
            "method": "POST", "is_retry": True,
            "causal_hypothesis": "Server was restarted"}))
        assert r.executed

class TestProperties:
    def test_frozen(self):
        r = ApiConnector.execute(_req({"method": "GET"}))
        with pytest.raises(AttributeError):
            r.executed = False

    def test_wrong_type(self):
        r = ApiConnector.execute(ConnectorRequest(
            connector_type=ConnectorType.SHELL, action=ConnectorAction.API_REQUEST, target="x"))
        assert not r.executed
