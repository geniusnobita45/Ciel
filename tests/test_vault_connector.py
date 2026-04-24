"""Phase 8 Tests: Vault Connector"""
import pytest
from connectors.vault_connector import VaultConnector
from connectors.connector_models import ConnectorAction, ConnectorRequest, ConnectorType


def _req(action, target="api_key_prod", params=None, operator=False):
    return ConnectorRequest(connector_type=ConnectorType.VAULT, action=action,
                            target=target, params=params or {}, operator_approved=operator)


class TestRetrieveToken:
    def test_scoped_token_returned(self):
        r = VaultConnector.execute(
            _req(ConnectorAction.RETRIEVE_SCOPED_TOKEN, params={"scope": "read_api"}))
        assert r.executed
        assert "tok_" in r.post_state.get("token_ref", "")

    def test_token_expires(self):
        r = VaultConnector.execute(
            _req(ConnectorAction.RETRIEVE_SCOPED_TOKEN, params={"scope": "read_api"}))
        assert r.post_state.get("expires") is True

    def test_no_scope_refused(self):
        r = VaultConnector.execute(
            _req(ConnectorAction.RETRIEVE_SCOPED_TOKEN, params={}))
        assert not r.executed
        assert "scope" in r.error.lower()

    def test_no_raw_credential(self):
        r = VaultConnector.execute(
            _req(ConnectorAction.RETRIEVE_SCOPED_TOKEN, params={"scope": "admin"}))
        # Verify no actual password/key in result
        result_str = str(r.post_state)
        assert "password" not in result_str.lower()
        assert "secret" not in result_str.lower()


class TestStoreSecret:
    def test_store_denied_without_operator(self):
        r = VaultConnector.execute(_req(ConnectorAction.STORE_SECRET))
        assert not r.executed

    def test_store_allowed_with_operator(self):
        r = VaultConnector.execute(_req(ConnectorAction.STORE_SECRET, operator=True))
        assert r.executed

    def test_no_credential_in_result(self):
        r = VaultConnector.execute(_req(ConnectorAction.STORE_SECRET, operator=True))
        result_str = str(r.post_state)
        assert "password" not in result_str.lower()


class TestCredentialLeakDetection:
    def test_detects_password_in_data(self):
        assert VaultConnector.check_credential_leak({"password": "hunter2"})

    def test_detects_api_key(self):
        assert VaultConnector.check_credential_leak("my api_key is xyz")

    def test_clean_data_passes(self):
        assert not VaultConnector.check_credential_leak({"name": "test", "value": 42})


class TestProperties:
    def test_frozen(self):
        r = VaultConnector.execute(
            _req(ConnectorAction.RETRIEVE_SCOPED_TOKEN, params={"scope": "test"}))
        with pytest.raises(AttributeError):
            r.executed = False
