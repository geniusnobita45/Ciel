"""
Unit tests for DomainValidator abstract base class.

Tests cover:
- Abstract method enforcement
- Finding creation helper method
- Recommendation generation patterns
- Mock validator for testing abstract interface
- Helper method functionality

Validates Requirements: 12.3
"""

import pytest
from audit.models import ComplianceStatus, DomainResult, Finding, RiskLevel
from audit.validators.base import DomainValidator


class MockDomainValidator(DomainValidator):
    """
    Concrete implementation of DomainValidator for testing.
    
    This mock validator implements all abstract methods to enable
    testing of the base class functionality.
    """

    def __init__(self, domain_name="test_domain", requirements=None):
        self._domain_name = domain_name
        self._requirements = requirements if requirements is not None else ["1.1", "1.2", "1.3"]

    def validate(self, evidence) -> DomainResult:
        """Mock validation that creates test findings."""
        findings = [
            self._create_finding(
                requirement_id="1.1",
                status=ComplianceStatus.COMPLIANT,
                risk_level=RiskLevel.LOW,
                message="Test finding",
                evidence_refs=["test:evidence"],
            )
        ]

        return DomainResult(
            domain_name=self._domain_name,
            findings=findings,
            evidence=[],
            metrics={"test": "metrics"},
        )

    def get_domain_name(self) -> str:
        """Return configured domain name."""
        return self._domain_name

    def get_requirements(self) -> list:
        """Return configured requirements."""
        return self._requirements


class TestDomainValidatorAbstractMethods:
    """Test suite for DomainValidator abstract method enforcement."""

    def test_cannot_instantiate_abstract_base_class(self):
        """Verify DomainValidator cannot be instantiated directly."""
        with pytest.raises(TypeError) as exc_info:
            DomainValidator()

        assert "Can't instantiate abstract class" in str(exc_info.value)

    def test_concrete_implementation_requires_validate(self):
        """Verify concrete implementations must implement validate method."""

        class IncompleteValidator(DomainValidator):
            def get_domain_name(self):
                return "test"

            def get_requirements(self):
                return []

        with pytest.raises(TypeError) as exc_info:
            IncompleteValidator()

        assert "Can't instantiate abstract class" in str(exc_info.value)

    def test_concrete_implementation_requires_get_domain_name(self):
        """Verify concrete implementations must implement get_domain_name method."""

        class IncompleteValidator(DomainValidator):
            def validate(self, evidence):
                pass

            def get_requirements(self):
                return []

        with pytest.raises(TypeError) as exc_info:
            IncompleteValidator()

        assert "Can't instantiate abstract class" in str(exc_info.value)

    def test_concrete_implementation_requires_get_requirements(self):
        """Verify concrete implementations must implement get_requirements method."""

        class IncompleteValidator(DomainValidator):
            def validate(self, evidence):
                pass

            def get_domain_name(self):
                return "test"

        with pytest.raises(TypeError) as exc_info:
            IncompleteValidator()

        assert "Can't instantiate abstract class" in str(exc_info.value)

    def test_complete_concrete_implementation_can_be_instantiated(self):
        """Verify complete concrete implementations can be instantiated."""
        validator = MockDomainValidator()

        assert validator is not None
        assert isinstance(validator, DomainValidator)
        assert validator.get_domain_name() == "test_domain"


class TestDomainValidatorGetters:
    """Test suite for DomainValidator getter methods."""

    def test_get_domain_name_returns_string(self):
        """Verify get_domain_name returns a string identifier."""
        validator = MockDomainValidator(domain_name="constitutional_compliance")

        domain_name = validator.get_domain_name()

        assert isinstance(domain_name, str)
        assert domain_name == "constitutional_compliance"

    def test_get_requirements_returns_list(self):
        """Verify get_requirements returns a list of requirement IDs."""
        requirements = ["1.1", "1.2", "1.3", "1.4"]
        validator = MockDomainValidator(requirements=requirements)

        result = validator.get_requirements()

        assert isinstance(result, list)
        assert result == requirements

    def test_get_requirements_returns_empty_list_for_no_requirements(self):
        """Verify get_requirements returns empty list when no requirements exist."""
        validator = MockDomainValidator(requirements=[])

        result = validator.get_requirements()

        assert isinstance(result, list)
        assert len(result) == 0


class TestCreateFindingHelper:
    """Test suite for _create_finding helper method."""

    def test_create_finding_with_all_required_fields(self):
        """Test _create_finding creates Finding with all required fields."""
        validator = MockDomainValidator()

        finding = validator._create_finding(
            requirement_id="1.1",
            status=ComplianceStatus.NON_COMPLIANT,
            risk_level=RiskLevel.SUPREME,
            message="Test violation",
            evidence_refs=["file:test.py"],
        )

        assert isinstance(finding, Finding)
        assert finding.requirement_id == "1.1"
        assert finding.compliance_status == ComplianceStatus.NON_COMPLIANT
        assert finding.risk_level == RiskLevel.SUPREME
        assert finding.message == "Test violation"
        assert finding.evidence_references == ["file:test.py"]

    def test_create_finding_with_constitutional_reference(self):
        """Test _create_finding includes optional constitutional reference."""
        validator = MockDomainValidator()

        finding = validator._create_finding(
            requirement_id="1.2",
            status=ComplianceStatus.COMPLIANT,
            risk_level=RiskLevel.LOW,
            message="Test compliance",
            evidence_refs=["test:passed"],
            constitutional_ref="Constitution Section 2, INV-03",
        )

        assert finding.constitutional_reference == "Constitution Section 2, INV-03"

    def test_create_finding_generates_recommendations_automatically(self):
        """Test _create_finding automatically generates recommendations."""
        validator = MockDomainValidator()

        finding = validator._create_finding(
            requirement_id="2.1",
            status=ComplianceStatus.NON_COMPLIANT,
            risk_level=RiskLevel.CRITICAL,
            message="Missing implementation",
            evidence_refs=["code:missing"],
        )

        assert isinstance(finding.recommendations, list)
        assert len(finding.recommendations) > 0

    def test_create_finding_with_multiple_evidence_references(self):
        """Test _create_finding handles multiple evidence references."""
        validator = MockDomainValidator()
        evidence_refs = [
            "file:autonomy/action_classifier.py",
            "test:test_action_classifier.py",
            "code:action_classifier.py:45-60",
        ]

        finding = validator._create_finding(
            requirement_id="2.2",
            status=ComplianceStatus.COMPLIANT,
            risk_level=RiskLevel.LOW,
            message="Complete implementation",
            evidence_refs=evidence_refs,
        )

        assert finding.evidence_references == evidence_refs
        assert len(finding.evidence_references) == 3


class TestGenerateRecommendationsHelper:
    """Test suite for _generate_recommendations helper method."""

    def test_generate_recommendations_for_non_compliant_supreme_risk(self):
        """Test recommendations for NON_COMPLIANT with SUPREME risk."""
        validator = MockDomainValidator()

        recommendations = validator._generate_recommendations(
            requirement_id="1.1",
            status=ComplianceStatus.NON_COMPLIANT,
            risk_level=RiskLevel.SUPREME,
            message="Constitutional invariant violation",
        )

        assert isinstance(recommendations, list)
        assert len(recommendations) > 0
        # Should mention addressing non-compliance
        assert any("1.1" in rec for rec in recommendations)
        # Should mention SUPREME severity
        assert any("SUPREME" in rec for rec in recommendations)
        # Should mention constitutional context
        assert any("constitutional" in rec.lower() for rec in recommendations)

    def test_generate_recommendations_for_non_compliant_critical_risk(self):
        """Test recommendations for NON_COMPLIANT with CRITICAL risk."""
        validator = MockDomainValidator()

        recommendations = validator._generate_recommendations(
            requirement_id="2.1",
            status=ComplianceStatus.NON_COMPLIANT,
            risk_level=RiskLevel.CRITICAL,
            message="Critical safety issue",
        )

        assert isinstance(recommendations, list)
        assert len(recommendations) > 0
        # Should mention CRITICAL severity
        assert any("CRITICAL" in rec for rec in recommendations)

    def test_generate_recommendations_for_non_compliant_high_risk(self):
        """Test recommendations for NON_COMPLIANT with HIGH risk."""
        validator = MockDomainValidator()

        recommendations = validator._generate_recommendations(
            requirement_id="3.1",
            status=ComplianceStatus.NON_COMPLIANT,
            risk_level=RiskLevel.HIGH,
            message="High priority issue",
        )

        assert isinstance(recommendations, list)
        assert len(recommendations) > 0
        # Should mention HIGH risk
        assert any("HIGH" in rec for rec in recommendations)

    def test_generate_recommendations_for_partially_compliant(self):
        """Test recommendations for PARTIALLY_COMPLIANT status."""
        validator = MockDomainValidator()

        recommendations = validator._generate_recommendations(
            requirement_id="4.1",
            status=ComplianceStatus.PARTIALLY_COMPLIANT,
            risk_level=RiskLevel.MEDIUM,
            message="Incomplete implementation",
        )

        assert isinstance(recommendations, list)
        assert len(recommendations) > 0
        # Should mention completing implementation
        assert any("complete" in rec.lower() for rec in recommendations)
        # Should mention partial implementation
        assert any("partial" in rec.lower() for rec in recommendations)

    def test_generate_recommendations_for_not_implemented(self):
        """Test recommendations for NOT_IMPLEMENTED status."""
        validator = MockDomainValidator()

        recommendations = validator._generate_recommendations(
            requirement_id="5.1",
            status=ComplianceStatus.NOT_IMPLEMENTED,
            risk_level=RiskLevel.MEDIUM,
            message="Feature not implemented",
        )

        assert isinstance(recommendations, list)
        assert len(recommendations) > 0
        # Should mention implementing the requirement
        assert any("implement" in rec.lower() for rec in recommendations)
        # Should mention creating plan
        assert any("plan" in rec.lower() for rec in recommendations)

    def test_generate_recommendations_for_compliant(self):
        """Test recommendations for COMPLIANT status."""
        validator = MockDomainValidator()

        recommendations = validator._generate_recommendations(
            requirement_id="6.1",
            status=ComplianceStatus.COMPLIANT,
            risk_level=RiskLevel.LOW,
            message="Requirement satisfied",
        )

        assert isinstance(recommendations, list)
        assert len(recommendations) > 0
        # Should provide maintenance guidance
        assert any("maintain" in rec.lower() for rec in recommendations)

    def test_generate_recommendations_always_returns_list(self):
        """Test _generate_recommendations always returns a list."""
        validator = MockDomainValidator()

        for status in ComplianceStatus:
            for risk_level in RiskLevel:
                recommendations = validator._generate_recommendations(
                    requirement_id="test",
                    status=status,
                    risk_level=risk_level,
                    message="test message",
                )

                assert isinstance(recommendations, list)

    def test_generate_recommendations_never_returns_empty_list(self):
        """Test _generate_recommendations always provides at least one recommendation."""
        validator = MockDomainValidator()

        for status in ComplianceStatus:
            for risk_level in RiskLevel:
                recommendations = validator._generate_recommendations(
                    requirement_id="test",
                    status=status,
                    risk_level=risk_level,
                    message="test message",
                )

                assert len(recommendations) > 0


class TestDomainValidatorValidateMethod:
    """Test suite for validate method integration."""

    def test_validate_returns_domain_result(self):
        """Test validate method returns DomainResult."""
        validator = MockDomainValidator()

        result = validator.validate(evidence=None)

        assert isinstance(result, DomainResult)

    def test_validate_domain_result_has_correct_domain_name(self):
        """Test validate returns DomainResult with correct domain name."""
        validator = MockDomainValidator(domain_name="constitutional_compliance")

        result = validator.validate(evidence=None)

        assert result.domain_name == "constitutional_compliance"

    def test_validate_domain_result_contains_findings(self):
        """Test validate returns DomainResult with findings list."""
        validator = MockDomainValidator()

        result = validator.validate(evidence=None)

        assert hasattr(result, "findings")
        assert isinstance(result.findings, list)

    def test_validate_domain_result_contains_evidence(self):
        """Test validate returns DomainResult with evidence list."""
        validator = MockDomainValidator()

        result = validator.validate(evidence=None)

        assert hasattr(result, "evidence")
        assert isinstance(result.evidence, list)

    def test_validate_domain_result_contains_metrics(self):
        """Test validate returns DomainResult with metrics dict."""
        validator = MockDomainValidator()

        result = validator.validate(evidence=None)

        assert hasattr(result, "metrics")
        assert isinstance(result.metrics, dict)

    def test_validate_findings_use_create_finding_helper(self):
        """Test validate creates findings using _create_finding helper."""
        validator = MockDomainValidator()

        result = validator.validate(evidence=None)

        # Findings should be properly structured with recommendations
        for finding in result.findings:
            assert isinstance(finding, Finding)
            assert isinstance(finding.recommendations, list)
            assert len(finding.recommendations) > 0


class TestDomainValidatorIntegration:
    """Integration tests for DomainValidator functionality."""

    def test_validator_workflow_end_to_end(self):
        """Test complete validator workflow from instantiation to validation."""
        # Create validator
        validator = MockDomainValidator(
            domain_name="test_compliance", requirements=["1.1", "1.2"]
        )

        # Verify configuration
        assert validator.get_domain_name() == "test_compliance"
        assert validator.get_requirements() == ["1.1", "1.2"]

        # Run validation
        result = validator.validate(evidence=None)

        # Verify result structure
        assert isinstance(result, DomainResult)
        assert result.domain_name == "test_compliance"
        assert len(result.findings) > 0

    def test_multiple_validators_with_different_configurations(self):
        """Test multiple validator instances can coexist with different configs."""
        validator1 = MockDomainValidator(
            domain_name="constitutional", requirements=["1.1", "1.2", "1.3"]
        )

        validator2 = MockDomainValidator(
            domain_name="autonomy", requirements=["2.1", "2.2"]
        )

        # Verify independence
        assert validator1.get_domain_name() != validator2.get_domain_name()
        assert validator1.get_requirements() != validator2.get_requirements()

        # Verify both can validate
        result1 = validator1.validate(evidence=None)
        result2 = validator2.validate(evidence=None)

        assert result1.domain_name == "constitutional"
        assert result2.domain_name == "autonomy"

    def test_finding_creation_consistency_across_validators(self):
        """Test _create_finding produces consistent results across validator instances."""
        validator1 = MockDomainValidator(domain_name="validator1")
        validator2 = MockDomainValidator(domain_name="validator2")

        finding1 = validator1._create_finding(
            requirement_id="1.1",
            status=ComplianceStatus.NON_COMPLIANT,
            risk_level=RiskLevel.CRITICAL,
            message="Test issue",
            evidence_refs=["test:ref"],
        )

        finding2 = validator2._create_finding(
            requirement_id="1.1",
            status=ComplianceStatus.NON_COMPLIANT,
            risk_level=RiskLevel.CRITICAL,
            message="Test issue",
            evidence_refs=["test:ref"],
        )

        # Findings should have same structure and content
        assert finding1.requirement_id == finding2.requirement_id
        assert finding1.compliance_status == finding2.compliance_status
        assert finding1.risk_level == finding2.risk_level
        assert finding1.message == finding2.message
        assert finding1.evidence_references == finding2.evidence_references
