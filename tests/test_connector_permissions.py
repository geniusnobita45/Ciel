"""Phase 8 Tests: Connector Permissions"""
import pytest
from connectors.connector_permissions import ConnectorPermissions
from connectors.connector_models import (
    ConnectorAction, ConnectorClassification, ConnectorRiskLevel, ConnectorType,
)


def _cls(risk=ConnectorRiskLevel.REVERSIBLE_MUTATION, action=ConnectorAction.MOVE):
    return ConnectorClassification(
        connector_type=ConnectorType.FILESYSTEM, action=action,
        risk_level=risk, requires_checkpoint=False,
        requires_rollback_declaration=False, requires_replay_capture=False,
        requires_permission=True, rationale="test",
    )


class TestReadOnly:
    def test_always_granted(self):
        p = ConnectorPermissions.validate(_cls(ConnectorRiskLevel.READ_ONLY))
        assert p.granted

    def test_no_scope_needed(self):
        p = ConnectorPermissions.validate(_cls(ConnectorRiskLevel.READ_ONLY), frozenset())
        assert p.granted


class TestScopeValidation:
    def test_write_scope_required(self):
        p = ConnectorPermissions.validate(_cls(), frozenset({"write"}))
        assert p.granted

    def test_missing_scope_denied(self):
        p = ConnectorPermissions.validate(_cls(), frozenset({"read"}))
        assert not p.granted

    def test_destructive_scope(self):
        p = ConnectorPermissions.validate(
            _cls(ConnectorRiskLevel.DESTRUCTIVE), frozenset({"destructive"}),
        )
        assert p.granted

    def test_vault_scope(self):
        p = ConnectorPermissions.validate(
            _cls(ConnectorRiskLevel.CREDENTIAL_ACCESS, ConnectorAction.RETRIEVE_SCOPED_TOKEN),
            frozenset({"vault"}),
        )
        assert p.granted


class TestOperatorRequired:
    def test_send_email_needs_operator(self):
        p = ConnectorPermissions.validate(
            _cls(ConnectorRiskLevel.EXTERNAL_MUTATION, ConnectorAction.SEND_EMAIL),
            frozenset({"external"}),
        )
        assert not p.granted

    def test_send_email_with_operator(self):
        p = ConnectorPermissions.validate(
            _cls(ConnectorRiskLevel.EXTERNAL_MUTATION, ConnectorAction.SEND_EMAIL),
            frozenset({"external"}), operator_approved=True,
        )
        assert p.granted

    def test_submit_form_needs_operator(self):
        p = ConnectorPermissions.validate(
            _cls(ConnectorRiskLevel.EXTERNAL_MUTATION, ConnectorAction.SUBMIT_FORM),
            frozenset({"external"}),
        )
        assert not p.granted

    def test_terminate_process_needs_operator(self):
        p = ConnectorPermissions.validate(
            _cls(ConnectorRiskLevel.DESTRUCTIVE, ConnectorAction.TERMINATE_PROCESS),
            frozenset({"destructive"}),
        )
        assert not p.granted

    def test_shell_execute_needs_operator(self):
        p = ConnectorPermissions.validate(
            _cls(ConnectorRiskLevel.DESTRUCTIVE, ConnectorAction.EXECUTE_ALLOWLISTED),
            frozenset({"destructive"}),
        )
        assert not p.granted


class TestPermissionProperties:
    def test_frozen(self):
        p = ConnectorPermissions.validate(_cls(), frozenset({"write"}))
        with pytest.raises(AttributeError):
            p.granted = False

    def test_has_rationale(self):
        p = ConnectorPermissions.validate(_cls(), frozenset({"write"}))
        assert p.rationale

    def test_denied_has_reason(self):
        p = ConnectorPermissions.validate(_cls(), frozenset())
        assert p.denied_reason
