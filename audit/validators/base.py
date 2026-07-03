"""
Abstract base class for all domain validators.

This module defines the DomainValidator ABC that all 11 domain-specific validators
must implement. It provides common interfaces for validation, reporting, and helper
methods for consistent Finding creation and recommendation generation.
"""

from abc import ABC, abstractmethod
from typing import List

from ..models import (
    ComplianceStatus,
    DomainResult,
    Finding,
    RiskLevel,
)


class DomainValidator(ABC):
    """
    Abstract base class for domain-specific validators.
    
    All 11 domain validators (Constitutional, Autonomy, Memory, Execution, 
    Connector, Agent, Learning, Correction, Production, Documentation, TestCoverage)
    extend this base class and implement the abstract methods for their specific
    validation logic.
    """

    @abstractmethod
    def validate(self, evidence) -> DomainResult:
        """
        Perform domain-specific validation and return results.
        
        Args:
            evidence: EvidenceCollector instance for gathering validation evidence
            
        Returns:
            DomainResult containing findings, evidence, and metrics for this domain
        """
        pass

    @abstractmethod
    def get_domain_name(self) -> str:
        """
        Return the domain name for reporting.
        
        Returns:
            String identifier for this domain (e.g., "constitutional_compliance")
        """
        pass

    @abstractmethod
    def get_requirements(self) -> List[str]:
        """
        Return the requirement IDs this domain validates.
        
        Returns:
            List of requirement IDs (e.g., ["1.1", "1.2", "1.3"])
        """
        pass

    def _create_finding(
        self,
        requirement_id: str,
        status: ComplianceStatus,
        risk_level: RiskLevel,
        message: str,
        evidence_refs: List[str],
        constitutional_ref: str = None,
    ) -> Finding:
        """
        Create a Finding with consistent structure and generated recommendations.
        
        This helper method ensures all findings across domains follow the same
        structure and include appropriate remediation recommendations based on
        the compliance status and risk level.
        
        Args:
            requirement_id: The requirement being validated (e.g., "1.1")
            status: ComplianceStatus enum value
            risk_level: RiskLevel enum value indicating severity
            message: Human-readable description of the finding
            evidence_refs: List of evidence references supporting this finding
            constitutional_ref: Optional reference to constitutional section
            
        Returns:
            Finding instance with generated recommendations
        """
        recommendations = self._generate_recommendations(
            requirement_id, status, risk_level, message
        )

        return Finding(
            requirement_id=requirement_id,
            compliance_status=status,
            risk_level=risk_level,
            message=message,
            evidence_references=evidence_refs,
            recommendations=recommendations,
            constitutional_reference=constitutional_ref,
        )

    def _generate_recommendations(
        self,
        requirement_id: str,
        status: ComplianceStatus,
        risk_level: RiskLevel,
        message: str,
    ) -> List[str]:
        """
        Generate remediation recommendations based on finding details.
        
        This helper provides context-appropriate recommendations based on the
        compliance status and risk level. Specific validators can override this
        method to provide more targeted recommendations.
        
        Args:
            requirement_id: The requirement being validated
            status: ComplianceStatus enum value
            risk_level: RiskLevel enum value
            message: The finding message for context
            
        Returns:
            List of actionable remediation recommendations
        """
        recommendations = []

        # Status-specific recommendations
        if status == ComplianceStatus.NON_COMPLIANT:
            recommendations.append(
                f"Address non-compliance for requirement {requirement_id} immediately"
            )

            # Risk-based urgency
            if risk_level == RiskLevel.SUPREME:
                recommendations.append(
                    "SUPREME risk: This violates a constitutional invariant. "
                    "Resolution required before any production deployment."
                )
            elif risk_level == RiskLevel.CRITICAL:
                recommendations.append(
                    "CRITICAL risk: This represents a significant safety or "
                    "correctness issue requiring urgent resolution."
                )
            elif risk_level == RiskLevel.HIGH:
                recommendations.append(
                    "HIGH risk: Address this issue in the current development cycle."
                )

        elif status == ComplianceStatus.PARTIALLY_COMPLIANT:
            recommendations.append(
                f"Complete implementation for requirement {requirement_id}"
            )
            recommendations.append(
                "Review partial implementation and identify missing components"
            )

        elif status == ComplianceStatus.NOT_IMPLEMENTED:
            recommendations.append(
                f"Implement requirement {requirement_id} according to specification"
            )
            recommendations.append(
                "Create implementation plan with test coverage requirements"
            )

        # If no recommendations generated (COMPLIANT status), provide general guidance
        if not recommendations and status == ComplianceStatus.COMPLIANT:
            recommendations.append("Maintain current implementation and test coverage")

        return recommendations
