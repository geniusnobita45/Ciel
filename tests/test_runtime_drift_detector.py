"""Phase 10 Tests: Runtime Drift Detector"""
import pytest, sys
from runtime.drift.runtime_drift_detector import RuntimeDriftDetector
from runtime.runtime_models import DriftSeverity, DriftType

class TestPackageDrift:
    def test_installed_matches(self):
        drifts = RuntimeDriftDetector.check_package({"pytest": pytest.__version__})
        assert len(drifts) == 0
    def test_version_mismatch(self):
        drifts = RuntimeDriftDetector.check_package({"pytest": "0.0.1"})
        assert len(drifts) == 1 and drifts[0].drift_type == DriftType.PACKAGE
    def test_missing_package(self):
        drifts = RuntimeDriftDetector.check_package({"nonexistent_xyz_123": "1.0"})
        assert len(drifts) == 1 and drifts[0].severity == DriftSeverity.CRITICAL
    def test_major_drift_critical(self):
        drifts = RuntimeDriftDetector.check_package({"pytest": "999.0.0"})
        assert any(d.severity == DriftSeverity.CRITICAL for d in drifts)

class TestEnvironment:
    def test_matching_var(self):
        import os
        os.environ["TEST_DRIFT_VAR"] = "expected"
        drifts = RuntimeDriftDetector.check_environment({"TEST_DRIFT_VAR": "expected"})
        assert len(drifts) == 0
        del os.environ["TEST_DRIFT_VAR"]
    def test_mismatched_var(self):
        drifts = RuntimeDriftDetector.check_environment({"NONEXISTENT_VAR": "value"})
        assert len(drifts) == 1

class TestPythonVersion:
    def test_current_version(self):
        v = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
        drifts = RuntimeDriftDetector.check_python_version(v)
        assert len(drifts) == 0
    def test_wrong_version(self):
        drifts = RuntimeDriftDetector.check_python_version("2.7.0")
        assert len(drifts) == 1 and drifts[0].escalation_required

class TestModelAvailability:
    def test_all_available(self):
        drifts = RuntimeDriftDetector.check_model_availability(["m1"], ["m1", "m2"])
        assert len(drifts) == 0
    def test_missing_model(self):
        drifts = RuntimeDriftDetector.check_model_availability(["m1"], ["m2"])
        assert len(drifts) == 1 and drifts[0].escalation_required

class TestPermissions:
    def test_writable(self, tmp_path):
        drifts = RuntimeDriftDetector.check_permissions([str(tmp_path)])
        assert len(drifts) == 0

class TestAggregate:
    def test_no_drift(self):
        esc, msg = RuntimeDriftDetector.aggregate([])
        assert not esc
    def test_escalation(self):
        from runtime.runtime_models import DriftEvent
        events = [DriftEvent(DriftType.PACKAGE, DriftSeverity.CRITICAL,
                              "pkg drift", "1.0", "2.0", escalation_required=True)]
        esc, msg = RuntimeDriftDetector.aggregate(events)
        assert esc
    def test_non_escalation(self):
        from runtime.runtime_models import DriftEvent
        events = [DriftEvent(DriftType.ENVIRONMENT, DriftSeverity.WARNING,
                              "env drift", "x", "y", escalation_required=False)]
        esc, _ = RuntimeDriftDetector.aggregate(events)
        assert not esc

class TestProperties:
    def test_frozen_event(self):
        from runtime.runtime_models import DriftEvent
        e = DriftEvent(DriftType.PACKAGE, DriftSeverity.WARNING, "x", "1", "2")
        with pytest.raises(AttributeError):
            e.severity = DriftSeverity.FATAL
