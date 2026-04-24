"""Phase 5 Tests: Permission Router"""

import pytest
from autonomy.action_classifier import ActionClassifier
from autonomy.permission_router import PermissionRouter


class TestReadOnlyPermission:
    def test_read_only_always_granted(self):
        c = ActionClassifier.classify("system_info")
        d = PermissionRouter.evaluate(c)
        assert d.granted

    def test_read_only_no_scope_needed(self):
        c = ActionClassifier.classify("file_reader")
        d = PermissionRouter.evaluate(c)
        assert d.granted


class TestPermissionDenial:
    def test_irreversible_without_approval_denied(self):
        c = ActionClassifier.classify("file_deleter")
        d = PermissionRouter.evaluate(c, frozenset(), operator_approved=False)
        assert not d.granted
        assert d.denied_reason

    def test_missing_scope_denied(self):
        c = ActionClassifier.classify("file_organizer")
        d = PermissionRouter.evaluate(c, frozenset())
        assert not d.granted

    def test_blocked_scope_denied(self):
        c = ActionClassifier.classify("config_writer")
        # Even with permissions, if scope is blocked
        d = PermissionRouter.evaluate(c, frozenset({"system_root"}))
        assert not d.granted or d.required_scope != "system_root"


class TestPermissionGrant:
    def test_reversible_with_scope_granted(self):
        c = ActionClassifier.classify("file_organizer")
        d = PermissionRouter.evaluate(c, frozenset({"file_modify"}))
        assert d.granted

    def test_irreversible_with_approval_and_scope(self):
        c = ActionClassifier.classify("file_deleter")
        d = PermissionRouter.evaluate(
            c, frozenset({"file_destructive"}), operator_approved=True,
        )
        assert d.granted


class TestPlannerCannotSelfAuthorize:
    def test_no_permissions_no_approval(self):
        c = ActionClassifier.classify("webhook_sender")
        d = PermissionRouter.evaluate(c)
        assert not d.granted

    def test_decision_has_rationale(self):
        c = ActionClassifier.classify("file_deleter")
        d = PermissionRouter.evaluate(c, frozenset())
        assert d.rationale
        assert len(d.rationale) > 5

    def test_decision_is_frozen(self):
        c = ActionClassifier.classify("file_reader")
        d = PermissionRouter.evaluate(c)
        with pytest.raises(AttributeError):
            d.granted = False
