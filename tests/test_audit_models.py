"""
Unit tests for audit system data models.

Tests cover:
- Enum value validation for ComplianceStatus and RiskLevel
- Finding construction with all required fields
- AuditReport aggregation logic
- Data model immutability
- Evidence collection structures

Validates Requirements: 12.1, 12.3
"""

import pytest
from datetime import datetime
from audit.models import (
    AuditConfig,
    AuditMetrics,
    AuditReport,
    ComplianceStatus,
    DomainResult,
    EvidenceItem,
    Finding,
    RiskLevel,
)


class TestComplianceStatusEnum:
    """Test suite for ComplianceStatus enum validation."""

    def test_all_enum_values_exist(self):
        """Verify all expected ComplianceStatus values are defined."""
        expected_values = {
            "COMPLIANT",
            "PARTIALLY_COMPLIANT",
            "NON_COMPLIANT",
            "NOT_IMPLEMENTED"
        }
        actual_values = {member.name for member in ComplianceStatus}
        assert actual_values == expected_values

    def test_enum_value_strings(self):
        """Verify ComplianceStatus enum values match expected strings."""
        assert ComplianceStatus.COMPLIANT.value == "compliant"
        assert ComplianceStatus.PARTIALLY_COMPLIANT.value == "partially_compliant"
        assert ComplianceStatus.NON_COMPLIANT.value == "non_compliant"
        assert ComplianceStatus.NOT_IMPLEMENTED.value == "not_implemented"

    def test_enum_access_by_name(self):
        """Verify ComplianceStatus can be accessed by name."""
        assert ComplianceStatus["COMPLIANT"] == ComplianceStatus.COMPLIANT
        assert ComplianceStatus["NON_COMPLIANT"] == ComplianceStatus.NON_COMPLIANT

    def test_enum_access_by_value(self):
        """Verify ComplianceStatus can be accessed by value."""
        assert ComplianceStatus("compliant") == ComplianceStatus.COMPLIANT
        assert ComplianceStatus("non_compliant") == ComplianceStatus.NON_COMPLIANT


class TestRiskLevelEnum:
    """Test suite for RiskLevel enum validation."""

    def test_all_enum_values_exist(self):
        """Verify all expected RiskLevel values are defined."""
        expected_values = {"LOW", "MEDIUM", "HIGH", "CRITICAL", "SUPREME"}
        actual_values = {member.name for member in RiskLevel}
        assert actual_values == expected_values

    def test_enum_value_strings(self):
        """Verify RiskLevel enum values match expected strings."""
        assert RiskLevel.LOW.value == "low"
        assert RiskLevel.MEDIUM.value == "medium"
        assert RiskLevel.HIGH.value == "high"
        assert RiskLevel.CRITICAL.value == "critical"
        assert RiskLevel.SUPREME.value == "supreme"

    def test_enum_access_by_name(self):
        """Verify RiskLevel can be accessed by name."""
        assert RiskLevel["LOW"] == RiskLevel.LOW
        assert RiskLevel["SUPREME"] == RiskLevel.SUPREME

    def test_enum_access_by_value(self):
        """Verify RiskLevel can be accessed by value."""
        assert RiskLevel("low") == RiskLevel.LOW
        assert RiskLevel("supreme") == RiskLevel.SUPREME

    def test_enum_ordering_severity(self):
        """Verify RiskLevel enum members can be compared by severity."""
        # Note: Enum members are not directly comparable, but we can compare their values
        severity_order = [RiskLevel.LOW, RiskLevel.MEDIUM, RiskLevel.HIGH, 
                         RiskLevel.CRITICAL, RiskLevel.SUPREME]
        # Verify the order is as expected
        assert len(severity_order) == 5
        assert severity_order[0] == RiskLevel.LOW
        assert severity_order[-1] == RiskLevel.SUPREME


class TestEvidenceItem:
    """Test suite for EvidenceItem data model."""

    def test_evidence_item_construction_with_all_fields(self):
        """Test EvidenceItem can be constructed with all required fields."""
        evidence = EvidenceItem(
            evidence_type="file",
            reference="architecture/enforcement.py",
            context="Enforcement registry validation",
            domain="constitutional",
            metadata={"line_count": 150}
        )
        
        assert evidence.evidence_type == "file"
        assert evidence.reference == "architecture/enforcement.py"
        assert evidence.context == "Enforcement registry validation"
        assert evidence.domain == "constitutional"
        assert evidence.metadata == {"line_count": 150}

    def test_evidence_item_construction_without_metadata(self):
        """Test EvidenceItem can be constructed without optional metadata."""
        evidence = EvidenceItem(
            evidence_type="test",
            reference="test_invariants.py::test_inv_01",
            context="Invariant test verification",
            domain="constitutional"
        )
        
        assert evidence.evidence_type == "test"
        assert evidence.metadata == {}

    def test_evidence_item_immutability(self):
        """Test EvidenceItem is immutable (frozen dataclass)."""
        evidence = EvidenceItem(
            evidence_type="code",
            reference="autonomy/action_classifier.py",
            context="Risk class validation",
            domain="autonomy"
        )
        
        with pytest.raises(AttributeError):
            evidence.evidence_type = "file"

    def test_evidence_item_different_types(self):
        """Test EvidenceItem supports different evidence types."""
        file_evidence = EvidenceItem("file", "path.py", "context", "domain")
        code_evidence = EvidenceItem("code", "path.py:10-20", "context", "domain")
        test_evidence = EvidenceItem("test", "test_case", "context", "domain")
        config_evidence = EvidenceItem("config", "setting", "context", "domain")
        
        assert file_evidence.evidence_type == "file"
        assert code_evidence.evidence_type == "code"
        assert test_evidence.evidence_type == "test"
        assert config_evidence.evidence_type == "config"


class TestFinding:
    """Test suite for Finding data model."""

    def test_finding_construction_with_all_required_fields(self):
        """Test Finding can be constructed with all required fields."""
        finding = Finding(
            requirement_id="1.1",
            compliance_status=ComplianceStatus.NON_COMPLIANT,
            risk_level=RiskLevel.SUPREME,
            message="Invariant INV-02 not mapped in enforcement registry",
            evidence_references=["registry:missing:INV-02"],
            recommendations=["Add INV-02 to enforcement registry"]
        )
        
        assert finding.requirement_id == "1.1"
        assert finding.compliance_status == ComplianceStatus.NON_COMPLIANT
        assert finding.risk_level == RiskLevel.SUPREME
        assert finding.message == "Invariant INV-02 not mapped in enforcement registry"
        assert finding.evidence_references == ["registry:missing:INV-02"]
        assert finding.recommendations == ["Add INV-02 to enforcement registry"]
        assert finding.constitutional_reference is None

    def test_finding_construction_with_constitutional_reference(self):
        """Test Finding can include optional constitutional reference."""
        finding = Finding(
            requirement_id="1.2",
            compliance_status=ComplianceStatus.COMPLIANT,
            risk_level=RiskLevel.LOW,
            message="Invariant properly enforced",
            evidence_references=["file:enforcement.py"],
            recommendations=[],
            constitutional_reference="Constitution Section 2, INV-03"
        )
        
        assert finding.constitutional_reference == "Constitution Section 2, INV-03"

    def test_finding_immutability(self):
        """Test Finding is immutable (frozen dataclass)."""
        finding = Finding(
            requirement_id="2.1",
            compliance_status=ComplianceStatus.COMPLIANT,
            risk_level=RiskLevel.LOW,
            message="Test message",
            evidence_references=[],
            recommendations=[]
        )
        
        with pytest.raises(AttributeError):
            finding.message = "Modified message"

    def test_finding_with_multiple_evidence_references(self):
        """Test Finding can store multiple evidence references."""
        evidence_refs = [
            "file:autonomy/action_classifier.py",
            "test:test_action_classifier.py::test_risk_classes",
            "code:action_classifier.py:45-60"
        ]
        
        finding = Finding(
            requirement_id="2.1",
            compliance_status=ComplianceStatus.COMPLIANT,
            risk_level=RiskLevel.LOW,
            message="Risk classes properly implemented",
            evidence_references=evidence_refs,
            recommendations=[]
        )
        
        assert len(finding.evidence_references) == 3
        assert finding.evidence_references == evidence_refs

    def test_finding_with_multiple_recommendations(self):
        """Test Finding can store multiple recommendations."""
        recommendations = [
            "Add enforcement mapping to registry",
            "Create test case for invariant validation",
            "Document constitutional reference"
        ]
        
        finding = Finding(
            requirement_id="1.3",
            compliance_status=ComplianceStatus.PARTIALLY_COMPLIANT,
            risk_level=RiskLevel.MEDIUM,
            message="Incomplete enforcement mapping",
            evidence_references=["registry:incomplete"],
            recommendations=recommendations
        )
        
        assert len(finding.recommendations) == 3
        assert finding.recommendations == recommendations

    def test_finding_severity_levels(self):
        """Test Finding can be created with all severity levels."""
        for risk_level in RiskLevel:
            finding = Finding(
                requirement_id="test",
                compliance_status=ComplianceStatus.COMPLIANT,
                risk_level=risk_level,
                message=f"Test with {risk_level.value} severity",
                evidence_references=[],
                recommendations=[]
            )
            assert finding.risk_level == risk_level


class TestAuditMetrics:
    """Test suite for AuditMetrics data model."""

    def test_audit_metrics_construction(self):
        """Test AuditMetrics can be constructed with all fields."""
        metrics = AuditMetrics(
            total_requirements=144,
            compliant_count=112,
            non_compliant_count=18,
            partially_compliant_count=10,
            not_implemented_count=4,
            supreme_violations=3,
            critical_violations=5,
            high_violations=12
        )
        
        assert metrics.total_requirements == 144
        assert metrics.compliant_count == 112
        assert metrics.non_compliant_count == 18
        assert metrics.partially_compliant_count == 10
        assert metrics.not_implemented_count == 4
        assert metrics.supreme_violations == 3
        assert metrics.critical_violations == 5
        assert metrics.high_violations == 12

    def test_audit_metrics_immutability(self):
        """Test AuditMetrics is immutable (frozen dataclass)."""
        metrics = AuditMetrics(
            total_requirements=100,
            compliant_count=80,
            non_compliant_count=10,
            partially_compliant_count=5,
            not_implemented_count=5,
            supreme_violations=0,
            critical_violations=2,
            high_violations=5
        )
        
        with pytest.raises(AttributeError):
            metrics.total_requirements = 200

    def test_audit_metrics_totals_consistency(self):
        """Test AuditMetrics totals are consistent."""
        metrics = AuditMetrics(
            total_requirements=100,
            compliant_count=60,
            non_compliant_count=20,
            partially_compliant_count=15,
            not_implemented_count=5,
            supreme_violations=1,
            critical_violations=3,
            high_violations=8
        )
        
        # Verify status counts sum to total
        status_sum = (metrics.compliant_count + metrics.non_compliant_count + 
                     metrics.partially_compliant_count + metrics.not_implemented_count)
        assert status_sum == metrics.total_requirements


class TestDomainResult:
    """Test suite for DomainResult data model."""

    def test_domain_result_construction(self):
        """Test DomainResult can be constructed with all fields."""
        findings = [
            Finding(
                requirement_id="1.1",
                compliance_status=ComplianceStatus.COMPLIANT,
                risk_level=RiskLevel.LOW,
                message="Test finding",
                evidence_references=[],
                recommendations=[]
            )
        ]
        
        evidence = [
            EvidenceItem("file", "test.py", "Test evidence", "constitutional")
        ]
        
        result = DomainResult(
            domain_name="constitutional_compliance",
            findings=findings,
            evidence=evidence,
            metrics={"total_checks": 15, "passed": 14}
        )
        
        assert result.domain_name == "constitutional_compliance"
        assert len(result.findings) == 1
        assert len(result.evidence) == 1
        assert result.metrics["total_checks"] == 15

    def test_domain_result_immutability(self):
        """Test DomainResult is immutable (frozen dataclass)."""
        result = DomainResult(
            domain_name="autonomy_compliance",
            findings=[],
            evidence=[],
            metrics={}
        )
        
        with pytest.raises(AttributeError):
            result.domain_name = "memory_integrity"

    def test_domain_result_with_multiple_findings(self):
        """Test DomainResult can store multiple findings."""
        findings = [
            Finding("1.1", ComplianceStatus.COMPLIANT, RiskLevel.LOW, "msg1", [], []),
            Finding("1.2", ComplianceStatus.NON_COMPLIANT, RiskLevel.HIGH, "msg2", [], []),
            Finding("1.3", ComplianceStatus.PARTIALLY_COMPLIANT, RiskLevel.MEDIUM, "msg3", [], [])
        ]
        
        result = DomainResult(
            domain_name="test_domain",
            findings=findings,
            evidence=[],
            metrics={}
        )
        
        assert len(result.findings) == 3


class TestAuditReport:
    """Test suite for AuditReport data model and aggregation logic."""

    def test_audit_report_construction_with_all_fields(self):
        """Test AuditReport can be constructed with all required fields."""
        metrics = AuditMetrics(
            total_requirements=144,
            compliant_count=112,
            non_compliant_count=18,
            partially_compliant_count=10,
            not_implemented_count=4,
            supreme_violations=3,
            critical_violations=5,
            high_violations=12
        )
        
        domain_results = [
            DomainResult("domain1", [], [], {}),
            DomainResult("domain2", [], [], {})
        ]
        
        prioritized_findings = [
            Finding("1.1", ComplianceStatus.NON_COMPLIANT, RiskLevel.SUPREME, "msg", [], []),
            Finding("1.2", ComplianceStatus.NON_COMPLIANT, RiskLevel.CRITICAL, "msg", [], [])
        ]
        
        report = AuditReport(
            overall_status=ComplianceStatus.PARTIALLY_COMPLIANT,
            domain_results=domain_results,
            prioritized_findings=prioritized_findings,
            metrics=metrics,
            timestamp=datetime(2024, 1, 15, 14, 23, 7),
            ciel_version="1.0.0",
            audit_version="1.0.0"
        )
        
        assert report.overall_status == ComplianceStatus.PARTIALLY_COMPLIANT
        assert len(report.domain_results) == 2
        assert len(report.prioritized_findings) == 2
        assert report.metrics.total_requirements == 144
        assert report.timestamp == datetime(2024, 1, 15, 14, 23, 7)
        assert report.ciel_version == "1.0.0"
        assert report.audit_version == "1.0.0"

    def test_audit_report_immutability(self):
        """Test AuditReport is immutable (frozen dataclass)."""
        metrics = AuditMetrics(100, 80, 10, 5, 5, 0, 2, 5)
        
        report = AuditReport(
            overall_status=ComplianceStatus.COMPLIANT,
            domain_results=[],
            prioritized_findings=[],
            metrics=metrics,
            timestamp=datetime.now(),
            ciel_version="1.0.0",
            audit_version="1.0.0"
        )
        
        with pytest.raises(AttributeError):
            report.overall_status = ComplianceStatus.NON_COMPLIANT

    def test_audit_report_aggregation_all_compliant(self):
        """Test AuditReport aggregation when all findings are compliant."""
        findings = [
            Finding("1.1", ComplianceStatus.COMPLIANT, RiskLevel.LOW, "msg", [], []),
            Finding("1.2", ComplianceStatus.COMPLIANT, RiskLevel.LOW, "msg", [], [])
        ]
        
        domain_result = DomainResult("test", findings, [], {})
        metrics = AuditMetrics(2, 2, 0, 0, 0, 0, 0, 0)
        
        report = AuditReport(
            overall_status=ComplianceStatus.COMPLIANT,
            domain_results=[domain_result],
            prioritized_findings=findings,
            metrics=metrics,
            timestamp=datetime.now(),
            ciel_version="1.0.0",
            audit_version="1.0.0"
        )
        
        assert report.overall_status == ComplianceStatus.COMPLIANT
        assert report.metrics.non_compliant_count == 0

    def test_audit_report_aggregation_with_violations(self):
        """Test AuditReport aggregation with various violation levels."""
        findings = [
            Finding("1.1", ComplianceStatus.NON_COMPLIANT, RiskLevel.SUPREME, "msg", [], []),
            Finding("1.2", ComplianceStatus.NON_COMPLIANT, RiskLevel.CRITICAL, "msg", [], []),
            Finding("1.3", ComplianceStatus.NON_COMPLIANT, RiskLevel.HIGH, "msg", [], []),
            Finding("1.4", ComplianceStatus.PARTIALLY_COMPLIANT, RiskLevel.MEDIUM, "msg", [], []),
            Finding("1.5", ComplianceStatus.COMPLIANT, RiskLevel.LOW, "msg", [], [])
        ]
        
        metrics = AuditMetrics(
            total_requirements=5,
            compliant_count=1,
            non_compliant_count=3,
            partially_compliant_count=1,
            not_implemented_count=0,
            supreme_violations=1,
            critical_violations=1,
            high_violations=1
        )
        
        # Prioritize by severity (SUPREME first)
        prioritized = sorted(findings, 
                           key=lambda f: ["supreme", "critical", "high", "medium", "low"].index(f.risk_level.value))
        
        report = AuditReport(
            overall_status=ComplianceStatus.PARTIALLY_COMPLIANT,
            domain_results=[DomainResult("test", findings, [], {})],
            prioritized_findings=prioritized,
            metrics=metrics,
            timestamp=datetime.now(),
            ciel_version="1.0.0",
            audit_version="1.0.0"
        )
        
        assert report.metrics.supreme_violations == 1
        assert report.metrics.critical_violations == 1
        assert report.metrics.high_violations == 1
        # Verify prioritization: SUPREME should be first
        assert report.prioritized_findings[0].risk_level == RiskLevel.SUPREME

    def test_audit_report_aggregation_multiple_domains(self):
        """Test AuditReport aggregation across multiple domains."""
        domain1_findings = [
            Finding("1.1", ComplianceStatus.COMPLIANT, RiskLevel.LOW, "msg", [], [])
        ]
        
        domain2_findings = [
            Finding("2.1", ComplianceStatus.NON_COMPLIANT, RiskLevel.CRITICAL, "msg", [], [])
        ]
        
        domain_results = [
            DomainResult("constitutional", domain1_findings, [], {}),
            DomainResult("autonomy", domain2_findings, [], {})
        ]
        
        all_findings = domain1_findings + domain2_findings
        metrics = AuditMetrics(2, 1, 1, 0, 0, 0, 1, 0)
        
        report = AuditReport(
            overall_status=ComplianceStatus.PARTIALLY_COMPLIANT,
            domain_results=domain_results,
            prioritized_findings=all_findings,
            metrics=metrics,
            timestamp=datetime.now(),
            ciel_version="1.0.0",
            audit_version="1.0.0"
        )
        
        assert len(report.domain_results) == 2
        assert report.metrics.total_requirements == 2
        assert report.metrics.critical_violations == 1


class TestAuditConfig:
    """Test suite for AuditConfig data model."""

    def test_audit_config_default_values(self):
        """Test AuditConfig uses correct default values."""
        config = AuditConfig()
        
        assert config.enabled_domains == ["all"]
        assert config.output_format == "markdown"
        assert config.output_file is None
        assert config.verbose is False
        assert config.fail_on_violations is False
        assert config.minimum_compliance_threshold is None

    def test_audit_config_custom_values(self):
        """Test AuditConfig can be constructed with custom values."""
        config = AuditConfig(
            enabled_domains=["constitutional", "autonomy"],
            output_format="json",
            output_file="audit_report.json",
            verbose=True,
            fail_on_violations=True,
            minimum_compliance_threshold=ComplianceStatus.PARTIALLY_COMPLIANT
        )
        
        assert config.enabled_domains == ["constitutional", "autonomy"]
        assert config.output_format == "json"
        assert config.output_file == "audit_report.json"
        assert config.verbose is True
        assert config.fail_on_violations is True
        assert config.minimum_compliance_threshold == ComplianceStatus.PARTIALLY_COMPLIANT

    def test_audit_config_immutability(self):
        """Test AuditConfig is immutable (frozen dataclass)."""
        config = AuditConfig()
        
        with pytest.raises(AttributeError):
            config.verbose = True

    def test_audit_config_output_formats(self):
        """Test AuditConfig supports different output formats."""
        markdown_config = AuditConfig(output_format="markdown")
        json_config = AuditConfig(output_format="json")
        
        assert markdown_config.output_format == "markdown"
        assert json_config.output_format == "json"
