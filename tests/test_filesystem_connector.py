"""Phase 8 Tests: Filesystem Connector"""
import pytest
from connectors.filesystem_connector import FilesystemConnector
from connectors.connector_models import ConnectorAction, ConnectorRequest, ConnectorType


def _req(action, target="test.txt", params=None, operator=False):
    return ConnectorRequest(connector_type=ConnectorType.FILESYSTEM, action=action,
                            target=target, params=params or {}, operator_approved=operator)


class TestQuarantineDelete:
    def test_quarantine_first(self):
        r = FilesystemConnector.execute(_req(ConnectorAction.QUARANTINE_DELETE))
        assert r.executed
        assert "quarantine" in r.rationale.lower()

    def test_permanent_denied_without_operator(self):
        r = FilesystemConnector.execute(
            _req(ConnectorAction.QUARANTINE_DELETE, params={"permanent": True}))
        assert not r.executed
        assert "operator" in r.error.lower()

    def test_permanent_allowed_with_operator(self):
        r = FilesystemConnector.execute(
            _req(ConnectorAction.QUARANTINE_DELETE, params={"permanent": True}, operator=True))
        assert r.executed

    def test_has_rollback_reference(self):
        r = FilesystemConnector.execute(_req(ConnectorAction.QUARANTINE_DELETE))
        assert r.rollback_reference


class TestMove:
    def test_moves(self):
        r = FilesystemConnector.execute(_req(ConnectorAction.MOVE, params={"destination": "new"}))
        assert r.executed
        assert r.rollback_reference

class TestCopy:
    def test_copies(self):
        r = FilesystemConnector.execute(_req(ConnectorAction.COPY, params={"destination": "new"}))
        assert r.executed

class TestRename:
    def test_renames(self):
        r = FilesystemConnector.execute(_req(ConnectorAction.RENAME, params={"new_name": "new"}))
        assert r.executed
        assert r.rollback_reference

class TestArchive:
    def test_archives(self):
        r = FilesystemConnector.execute(_req(ConnectorAction.ARCHIVE))
        assert r.executed

class TestBackup:
    def test_backups(self):
        r = FilesystemConnector.execute(_req(ConnectorAction.BACKUP))
        assert r.executed

class TestOrganize:
    def test_organizes(self):
        r = FilesystemConnector.execute(_req(ConnectorAction.ORGANIZE))
        assert r.executed

class TestReadMetadata:
    def test_reads(self):
        r = FilesystemConnector.execute(_req(ConnectorAction.READ_METADATA))
        assert r.executed
        assert "No mutation" in r.rationale

class TestProperties:
    def test_frozen(self):
        r = FilesystemConnector.execute(_req(ConnectorAction.MOVE, params={"destination": "x"}))
        with pytest.raises(AttributeError):
            r.executed = False

    def test_wrong_type_refused(self):
        r = FilesystemConnector.execute(ConnectorRequest(
            connector_type=ConnectorType.SHELL, action=ConnectorAction.MOVE, target="x"))
        assert not r.executed
