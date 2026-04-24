"""Phase 10 Tests: Production Audit"""
import pytest
from runtime.production_audit import ProductionAudit
from runtime.runtime_models import RuntimeExecution, RuntimeMode

def _exec(action="TEST", connector="SHELL", mode=RuntimeMode.PRODUCTION,
           executed=True, success=True):
    return RuntimeExecution(mode=mode, connector_type=connector, action=action,
                             target="test", executed=executed, success=success, rationale="test")

class TestRecord:
    def test_creates_record(self):
        a = ProductionAudit.record(_exec())
        assert a.action == "TEST" and a.connector == "SHELL"
    def test_with_references(self):
        a = ProductionAudit.record(_exec(), snapshot_reference="snap-1",
                                     vault_reference="tok-1", model_route="coding")
        assert a.snapshot_reference == "snap-1"
        assert a.vault_reference == "tok-1"
        assert a.model_route == "coding"

class TestCompleteness:
    def test_complete(self):
        a = ProductionAudit.record(_exec())
        ok, missing = ProductionAudit.validate_completeness(a)
        assert ok
    def test_simulation_executed_contradiction(self):
        a = ProductionAudit.record(_exec(mode=RuntimeMode.SIMULATION, executed=True))
        ok, missing = ProductionAudit.validate_completeness(a)
        assert not ok
    def test_missing_action(self):
        a = ProductionAudit.record(_exec(action=""))
        ok, missing = ProductionAudit.validate_completeness(a)
        assert not ok

class TestSimulationLeak:
    def test_production_valid(self):
        a = ProductionAudit.record(_exec())
        ok, msg = ProductionAudit.verify_no_simulation_leak(a)
        assert ok
    def test_simulation_leak(self):
        a = ProductionAudit.record(_exec(mode=RuntimeMode.SIMULATION, executed=True))
        ok, msg = ProductionAudit.verify_no_simulation_leak(a)
        assert not ok and "LAW-01" in msg
    def test_production_blocked_valid(self):
        a = ProductionAudit.record(_exec(executed=False))
        ok, msg = ProductionAudit.verify_no_simulation_leak(a)
        assert ok

class TestProperties:
    def test_frozen(self):
        a = ProductionAudit.record(_exec())
        with pytest.raises(AttributeError):
            a.action = "hacked"
    def test_has_rationale(self):
        a = ProductionAudit.record(_exec())
        assert a.rationale
