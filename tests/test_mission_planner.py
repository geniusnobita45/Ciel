"""Phase 9 Tests: Mission Planner"""
import pytest
from orchestration.mission_planner import MissionPlanner
from orchestration.orchestration_models import RiskLevel


class TestMissionAnalysis:
    def test_crm_objective(self):
        p = MissionPlanner.analyze("Build me a local CRM with FastAPI + SQLite + React frontend")
        assert "api_layer" in p.modules
        assert "database_layer" in p.modules
        assert "frontend" in p.modules
        assert "fastapi" in p.dependencies

    def test_cli_tool(self):
        p = MissionPlanner.analyze("Build a cli tool for file management")
        assert p.architecture_style == "Command-Line Tool"

    def test_web_app(self):
        p = MissionPlanner.analyze("Create a web application dashboard")
        assert p.architecture_style == "Full-Stack Web Application"

    def test_simple_library(self):
        p = MissionPlanner.analyze("Create a library for text processing")
        assert p.architecture_style == "Python Library/Package"


class TestRiskAssessment:
    def test_production_is_high(self):
        p = MissionPlanner.analyze("Deploy to production server")
        assert p.risk_level in (RiskLevel.HIGH, RiskLevel.CRITICAL)

    def test_database_migration_is_critical(self):
        p = MissionPlanner.analyze("Run database migration on production")
        assert p.risk_level == RiskLevel.CRITICAL

    def test_simple_build_is_medium(self):
        p = MissionPlanner.analyze("Build a calculator app")
        assert p.risk_level == RiskLevel.MEDIUM

    def test_read_task_is_low(self):
        p = MissionPlanner.analyze("Analyze this codebase")
        assert p.risk_level == RiskLevel.LOW


class TestDebateRequirement:
    def test_high_risk_requires_debate(self):
        p = MissionPlanner.analyze("Deploy security patch to production")
        assert p.requires_debate

    def test_low_risk_no_debate(self):
        p = MissionPlanner.analyze("Analyze this codebase")
        assert not p.requires_debate


class TestPlanProperties:
    def test_frozen(self):
        p = MissionPlanner.analyze("Build an API")
        with pytest.raises(AttributeError):
            p.objective = "hacked"

    def test_has_rationale(self):
        p = MissionPlanner.analyze("Build an API")
        assert p.rationale

    def test_has_constitutional_basis(self):
        p = MissionPlanner.analyze("Build an API")
        assert p.constitutional_basis

    def test_deterministic(self):
        p1 = MissionPlanner.analyze("Build an API")
        p2 = MissionPlanner.analyze("Build an API")
        assert p1.modules == p2.modules
        assert p1.risk_level == p2.risk_level

    def test_has_constraints(self):
        p = MissionPlanner.analyze("Build an API")
        assert len(p.constraints) > 0
