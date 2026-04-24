"""Phase 8 Tests: Email Connector"""
import pytest
from connectors.email_connector import EmailConnector
from connectors.connector_models import ConnectorAction, ConnectorRequest, ConnectorType


def _req(action, target="user@example.com", operator=False):
    return ConnectorRequest(connector_type=ConnectorType.EMAIL, action=action,
                            target=target, operator_approved=operator)


class TestClassify:
    def test_classify_executes(self):
        r = EmailConnector.execute(_req(ConnectorAction.CLASSIFY_EMAIL))
        assert r.executed

class TestDraft:
    def test_draft_executes(self):
        r = EmailConnector.execute(_req(ConnectorAction.DRAFT_EMAIL))
        assert r.executed
        assert r.rollback_reference

class TestSend:
    def test_send_denied_without_operator(self):
        r = EmailConnector.execute(_req(ConnectorAction.SEND_EMAIL))
        assert not r.executed
        assert "operator" in r.error.lower()

    def test_send_allowed_with_operator(self):
        r = EmailConnector.execute(_req(ConnectorAction.SEND_EMAIL, operator=True))
        assert r.executed

    def test_send_is_irreversible(self):
        r = EmailConnector.execute(_req(ConnectorAction.SEND_EMAIL, operator=True))
        assert r.post_state.get("irreversible")

class TestUnsubscribe:
    def test_unsubscribe_denied_without_operator(self):
        r = EmailConnector.execute(_req(ConnectorAction.UNSUBSCRIBE))
        assert not r.executed

    def test_unsubscribe_with_operator(self):
        r = EmailConnector.execute(_req(ConnectorAction.UNSUBSCRIBE, operator=True))
        assert r.executed

class TestProperties:
    def test_frozen(self):
        r = EmailConnector.execute(_req(ConnectorAction.CLASSIFY_EMAIL))
        with pytest.raises(AttributeError):
            r.executed = False
