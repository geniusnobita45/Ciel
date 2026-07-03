"""
Core data models and enums for the comprehensive architecture audit system.

This module defines immutable data structures representing audit findings, reports,
compliance status, risk levels, and evidence collection. All models are designed for
deterministic, reproducible validation with comprehensive coverage of constitutional
and architectural constraints.
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple


class ComplianceStatus(Enum):
    """Enumeration of compliance status values for audit findings."""
    COMPLIANT = "compliant"
    PARTIALLY_COMPLIANT = "partially_compliant"
    NON_COMPLIANT = "non_compliant"
    NOT_IMPLEMENTED = "not_implemented"


class RiskLevel(Enum):
    """Enumeration of risk severity levels for audit findings."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"
    SUPREME = "supreme"


@dataclass(frozen=True)
class EvidenceItem:
    """
    Represents a single piece of evidence supporting an audit finding.
    
    Evidence can be file-based, code-based, test results, or configuration data.
    All evidence items are immutable and include context for traceability.
    """
    evidence_type: str  # "file", "code", "test", "config"
    reference: str  # File path, test reference, or identifier
    context: str  # Human-readable explanation of the evidence
    domain: str  # Domain this evidence belongs to
    metadata: Dict[str, Any] = field(default_factory=dict)  # Additional structured data


@dataclass(frozen=True)
class Finding:
    """
    Represents a single audit finding for a specific requirement.
    
    Findings include compliance status, risk severity, evidence references,
    and actionable remediation recommendations.
    """
    requirement_id: str
    compliance_status: ComplianceStatus
    risk_level: RiskLevel
    message: str
    evidence_references: List[str]
    recommendations: List[str]
    constitutional_reference: Optional[str] = None  # e.g., "Constitution Section 2, INV-03"


@dataclass(frozen=True)
class AuditMetrics:
    """
    Aggregated quantitative metrics for an audit report.
    
    Provides high-level statistics on compliance status and violation severity
    distribution across all audited requirements.
    """
    total_requirements: int
    compliant_count: int
    non_compliant_count: int
    partially_compliant_count: int
    not_implemented_count: int
    supreme_violations: int
    critical_violations: int
    high_violations: int


@dataclass(frozen=True)
class DomainResult:
    """
    Audit results for a specific domain (e.g., constitutional compliance, autonomy layer).
    
    Contains all findings, evidence, and metrics for a single validation domain.
    """
    domain_name: str
    findings: List[Finding]
    evidence: List[EvidenceItem]
    metrics: Dict[str, Any]


@dataclass(frozen=True)
class AuditReport:
    """
    Comprehensive audit report aggregating results from all domains.
    
    Represents the complete output of an architecture audit execution,
    including overall status, prioritized findings, metrics, and metadata.
    """
    overall_status: ComplianceStatus
    domain_results: List[DomainResult]
    prioritized_findings: List[Finding]
    metrics: AuditMetrics
    timestamp: datetime
    ciel_version: str
    audit_version: str


@dataclass(frozen=True)
class AuditConfig:
    """
    Configuration parameters for audit execution.
    
    Specifies which domains to audit, output formats, verbosity,
    and other execution options.
    """
    enabled_domains: List[str] = field(default_factory=lambda: ["all"])
    output_format: str = "markdown"  # "markdown" or "json"
    output_file: Optional[str] = None
    verbose: bool = False
    fail_on_violations: bool = False
    minimum_compliance_threshold: Optional[ComplianceStatus] = None
