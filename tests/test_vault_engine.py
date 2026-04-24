"""Phase 10 Tests: Vault Engine — REMEDIATED. Real OS keyring."""
import pytest
from runtime.vault.vault_engine import VaultEngine

@pytest.fixture(autouse=True)
def clean():
    VaultEngine.clear_store()
    yield
    VaultEngine.clear_store()

class TestStore:
    def test_store_requires_operator(self):
        r = VaultEngine.store("api_key", "s3cr3t")
        assert not r.issued
    def test_store_with_operator(self):
        r = VaultEngine.store("api_key", "s3cr3t", operator_approved=True)
        assert r.issued and r.ref_id.startswith("vault-")
    def test_reference_never_contains_secret(self):
        r = VaultEngine.store("api_key", "SUPER_SECRET_VALUE_XYZ", operator_approved=True)
        assert "SUPER_SECRET_VALUE_XYZ" not in r.ref_id
        assert "SUPER_SECRET_VALUE_XYZ" not in r.rationale
        assert "SUPER_SECRET_VALUE_XYZ" not in str(r)

class TestRetrieve:
    def test_scoped_token(self):
        VaultEngine.store("db_pass", "hunter2", operator_approved=True)
        r = VaultEngine.retrieve("db_pass", scope="read_only")
        assert r.issued and r.ref_id.startswith("tok-")
        assert "hunter2" not in r.ref_id
        assert "hunter2" not in r.rationale
    def test_no_scope_denied(self):
        VaultEngine.store("db_pass", "x", operator_approved=True)
        r = VaultEngine.retrieve("db_pass")
        assert not r.issued
    def test_missing_key(self):
        r = VaultEngine.retrieve("nope", scope="s")
        assert not r.issued
    def test_ttl(self):
        VaultEngine.store("k", "v", operator_approved=True)
        r = VaultEngine.retrieve("k", scope="s", ttl=60)
        assert r.ttl_seconds == 60

class TestRevoke:
    def test_revoke(self):
        VaultEngine.store("k", "v", operator_approved=True)
        ref = VaultEngine.retrieve("k", scope="s")
        rev = VaultEngine.revoke(ref.ref_id)
        assert rev.revoked

class TestNoPlaintext:
    def test_no_importable_dict(self):
        """LAW-02: There must be no plaintext _VAULT_STORE dict."""
        import runtime.vault.vault_engine as mod
        assert not hasattr(mod, '_VAULT_STORE'), \
            "VIOLATION: Plaintext _VAULT_STORE dict still exists!"

class TestLeakDetection:
    def test_detect_password(self):
        has_leak, found = VaultEngine.check_leak({"password": "hunter2"})
        assert has_leak and "password" in found
    def test_detect_api_key(self):
        has_leak, found = VaultEngine.check_leak("This has an api_key inside")
        assert has_leak
    def test_clean_data(self):
        has_leak, _ = VaultEngine.check_leak({"name": "John", "age": 30})
        assert not has_leak

class TestProperties:
    def test_frozen_ref(self):
        r = VaultEngine.store("k", "v", operator_approved=True)
        with pytest.raises(AttributeError):
            r.issued = False
