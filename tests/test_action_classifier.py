"""Phase 5 Tests: Action Classifier"""

import pytest
from autonomy.action_classifier import ActionClassifier
from autonomy.decision_models import RiskClass
from autonomy.thresholds import (
    DESTRUCTIVE_ACTION_MIN_CONFIDENCE,
    IRREVERSIBLE_ACTION_MIN_CONFIDENCE,
    REVERSIBLE_ACTION_MIN_CONFIDENCE,
    SAFE_READ_ONLY_MIN_CONFIDENCE,
)


class TestKnownActions:
    def test_file_reader_is_read_only(self):
        c = ActionClassifier.classify("file_reader")
        assert c.risk_classes == (RiskClass.SAFE_READ_ONLY,)
        assert not c.is_irreversible

    def test_file_organizer_is_reversible(self):
        c = ActionClassifier.classify("file_organizer")
        assert RiskClass.REVERSIBLE in c.risk_classes
        assert not c.is_irreversible

    def test_file_deleter_is_destructive_irreversible(self):
        c = ActionClassifier.classify("file_deleter")
        assert RiskClass.DESTRUCTIVE in c.risk_classes
        assert RiskClass.IRREVERSIBLE in c.risk_classes
        assert c.is_irreversible

    def test_webhook_is_external_side_effect(self):
        c = ActionClassifier.classify("webhook_sender")
        assert RiskClass.EXTERNAL_SIDE_EFFECT in c.risk_classes
        assert c.is_irreversible

    def test_permission_changer_is_sensitive(self):
        c = ActionClassifier.classify("permission_changer")
        assert RiskClass.PERMISSION_SENSITIVE in c.risk_classes


class TestThresholdMapping:
    def test_destructive_gets_highest_threshold(self):
        c = ActionClassifier.classify("file_deleter")
        assert c.min_confidence == DESTRUCTIVE_ACTION_MIN_CONFIDENCE

    def test_reversible_gets_lower_threshold(self):
        c = ActionClassifier.classify("file_organizer")
        assert c.min_confidence == REVERSIBLE_ACTION_MIN_CONFIDENCE

    def test_read_only_gets_lowest_threshold(self):
        c = ActionClassifier.classify("system_info")
        assert c.min_confidence == SAFE_READ_ONLY_MIN_CONFIDENCE


class TestUnknownActions:
    def test_unknown_defaults_to_irreversible(self):
        c = ActionClassifier.classify("totally_unknown_skill")
        assert c.is_irreversible
        assert c.requires_operator_visibility
        assert c.requires_simulation
        assert c.min_confidence == DESTRUCTIVE_ACTION_MIN_CONFIDENCE

    def test_unknown_has_rationale(self):
        c = ActionClassifier.classify("mystery_skill")
        assert "Unknown skill" in c.rationale
        assert "mystery_skill" in c.rationale


class TestClassificationProperties:
    def test_every_classification_has_rationale(self):
        for skill in ("file_reader", "file_deleter", "webhook_sender", "unknown"):
            c = ActionClassifier.classify(skill)
            assert c.rationale
            assert len(c.rationale) > 10

    def test_destructive_requires_simulation(self):
        c = ActionClassifier.classify("file_deleter")
        assert c.requires_simulation

    def test_read_only_no_simulation(self):
        c = ActionClassifier.classify("system_info")
        assert not c.requires_simulation

    def test_classification_is_frozen(self):
        c = ActionClassifier.classify("file_reader")
        with pytest.raises(AttributeError):
            c.is_irreversible = True
