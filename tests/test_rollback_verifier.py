"""Phase 7 Tests: Rollback Verifier"""
import pytest
from recovery.rollback_verifier import RollbackVerifier
from recovery.recovery_models import FailureEvent, RollbackStatus


def _event():
    return FailureEvent(step_index=0, step_name="test", error_type="err", error_message="fail")


class TestNoCheckpoint:
    def test_impossible_without_checkpoint(self):
        r = RollbackVerifier.verify(_event(), checkpoint_exists=False)
        assert r.status == RollbackStatus.IMPOSSIBLE


class TestInvalidCheckpoint:
    def test_unverified_if_invalid(self):
        r = RollbackVerifier.verify(_event(), checkpoint_exists=True, checkpoint_valid=False)
        assert r.status == RollbackStatus.UNVERIFIED

    def test_unverified_rationale(self):
        r = RollbackVerifier.verify(_event(), checkpoint_exists=True, checkpoint_valid=False)
        assert "UNVERIFIED" in r.rationale or "absent" in r.rationale


class TestUntestedRestoration:
    def test_unverified_if_not_tested(self):
        r = RollbackVerifier.verify(
            _event(), checkpoint_exists=True, checkpoint_valid=True,
            restoration_tested=False,
        )
        assert r.status == RollbackStatus.UNVERIFIED

    def test_unverified_means_no_rollback(self):
        r = RollbackVerifier.verify(
            _event(), checkpoint_exists=True, checkpoint_valid=True,
            restoration_tested=False,
        )
        assert not r.restoration_viable


class TestPartialRollback:
    def test_partial_with_irreversible_actions(self):
        r = RollbackVerifier.verify(
            _event(), checkpoint_exists=True, checkpoint_valid=True,
            restoration_tested=True,
            irreversible_actions_taken=("deleted_file.txt", "sent_webhook"),
        )
        assert r.status == RollbackStatus.PARTIAL_ONLY
        assert not r.rollback_atomic
        assert len(r.irreversible_subset) == 2

    def test_partial_has_blast_radius(self):
        r = RollbackVerifier.verify(
            _event(), checkpoint_exists=True, checkpoint_valid=True,
            restoration_tested=True,
            irreversible_actions_taken=("a", "b", "c"),
        )
        assert r.blast_radius == 3


class TestDependencyUnavailable:
    def test_unverified_without_dependencies(self):
        r = RollbackVerifier.verify(
            _event(), checkpoint_exists=True, checkpoint_valid=True,
            restoration_tested=True, dependencies_available=False,
        )
        assert r.status == RollbackStatus.UNVERIFIED
        assert not r.dependencies_consistent


class TestVerifiedSafe:
    def test_fully_verified(self):
        r = RollbackVerifier.verify(
            _event(), checkpoint_exists=True, checkpoint_valid=True,
            restoration_tested=True,
        )
        assert r.status == RollbackStatus.VERIFIED_SAFE
        assert r.checkpoint_valid
        assert r.restoration_viable
        assert r.rollback_atomic

    def test_verified_has_constitutional_basis(self):
        r = RollbackVerifier.verify(
            _event(), checkpoint_exists=True, checkpoint_valid=True,
            restoration_tested=True,
        )
        assert r.constitutional_basis


class TestRollbackProperties:
    def test_frozen(self):
        r = RollbackVerifier.verify(_event(), checkpoint_exists=False)
        with pytest.raises(AttributeError):
            r.status = RollbackStatus.VERIFIED_SAFE

    def test_deterministic(self):
        e = _event()
        r1 = RollbackVerifier.verify(e, checkpoint_exists=True, checkpoint_valid=True, restoration_tested=True)
        r2 = RollbackVerifier.verify(e, checkpoint_exists=True, checkpoint_valid=True, restoration_tested=True)
        assert r1.status == r2.status
