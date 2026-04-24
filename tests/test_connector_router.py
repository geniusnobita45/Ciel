"""Phase 8 Tests: Connector Router"""
import pytest
from connectors.connector_router import ConnectorRouter
from connectors.connector_models import (
    ConnectorAction, ConnectorRequest, ConnectorRiskLevel, ConnectorType,
)


def _req(ctype, action, target="t"):
    return ConnectorRequest(connector_type=ctype, action=action, target=target)


class TestRiskClassification:
    def test_read_only_actions(self):
        for action in (ConnectorAction.READ_METADATA, ConnectorAction.INSPECT_PROCESS,
                       ConnectorAction.INSPECT_ENVIRONMENT, ConnectorAction.NAVIGATE,
                       ConnectorAction.EXTRACT_DATA, ConnectorAction.CLASSIFY_EMAIL,
                       ConnectorAction.START_WATCH, ConnectorAction.STOP_WATCH,
                       ConnectorAction.BACKUP, ConnectorAction.MONITOR_STARTUP):
            c = ConnectorRouter.classify(_req(ConnectorType.FILESYSTEM, action))
            assert c.risk_level == ConnectorRiskLevel.READ_ONLY

    def test_reversible_mutation(self):
        for action in (ConnectorAction.MOVE, ConnectorAction.COPY,
                       ConnectorAction.RENAME, ConnectorAction.ORGANIZE,
                       ConnectorAction.ARCHIVE, ConnectorAction.FILL_FORM,
                       ConnectorAction.DRAFT_EMAIL, ConnectorAction.SCHEDULE_TASK,
                       ConnectorAction.CANCEL_TASK):
            c = ConnectorRouter.classify(_req(ConnectorType.FILESYSTEM, action))
            assert c.risk_level == ConnectorRiskLevel.REVERSIBLE_MUTATION

    def test_destructive_actions(self):
        for action in (ConnectorAction.QUARANTINE_DELETE,
                       ConnectorAction.TERMINATE_PROCESS,
                       ConnectorAction.EXECUTE_ALLOWLISTED):
            c = ConnectorRouter.classify(_req(ConnectorType.FILESYSTEM, action))
            assert c.risk_level == ConnectorRiskLevel.DESTRUCTIVE

    def test_external_mutation(self):
        for action in (ConnectorAction.SUBMIT_FORM, ConnectorAction.SEND_EMAIL,
                       ConnectorAction.UNSUBSCRIBE, ConnectorAction.API_REQUEST):
            c = ConnectorRouter.classify(_req(ConnectorType.BROWSER, action))
            assert c.risk_level == ConnectorRiskLevel.EXTERNAL_MUTATION

    def test_credential_access(self):
        for action in (ConnectorAction.RETRIEVE_SCOPED_TOKEN,
                       ConnectorAction.STORE_SECRET):
            c = ConnectorRouter.classify(_req(ConnectorType.VAULT, action))
            assert c.risk_level == ConnectorRiskLevel.CREDENTIAL_ACCESS


class TestRequirements:
    def test_destructive_requires_checkpoint(self):
        c = ConnectorRouter.classify(_req(ConnectorType.FILESYSTEM, ConnectorAction.QUARANTINE_DELETE))
        assert c.requires_checkpoint
        assert c.requires_rollback_declaration
        assert c.requires_replay_capture

    def test_read_only_minimal_requirements(self):
        c = ConnectorRouter.classify(_req(ConnectorType.FILESYSTEM, ConnectorAction.READ_METADATA))
        assert not c.requires_checkpoint
        assert not c.requires_rollback_declaration
        assert not c.requires_replay_capture
        assert not c.requires_permission

    def test_mutation_requires_permission(self):
        c = ConnectorRouter.classify(_req(ConnectorType.FILESYSTEM, ConnectorAction.MOVE))
        assert c.requires_permission


class TestClassificationProperties:
    def test_frozen(self):
        c = ConnectorRouter.classify(_req(ConnectorType.FILESYSTEM, ConnectorAction.MOVE))
        with pytest.raises(AttributeError):
            c.risk_level = ConnectorRiskLevel.READ_ONLY

    def test_has_rationale(self):
        c = ConnectorRouter.classify(_req(ConnectorType.FILESYSTEM, ConnectorAction.MOVE))
        assert c.rationale
