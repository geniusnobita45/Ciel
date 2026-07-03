"""
Evidence collection service for the comprehensive architecture audit system.

This module provides the EvidenceCollector class which gathers and organizes
audit evidence including file paths, code references, test results, and
configuration data. Evidence is categorized by domain for efficient retrieval
during audit report generation.
"""

from typing import Dict, List, Tuple
from ..models import EvidenceItem


class EvidenceCollector:
    """
    Gathers and organizes audit evidence to support findings with concrete references.
    
    The EvidenceCollector stores evidence items in memory, categorized by domain,
    enabling validators to collect evidence during their checks and later retrieve
    domain-specific evidence for report generation.
    
    All evidence is stored with context and metadata for traceability and
    human-readable explanations in audit reports.
    """
    
    def __init__(self):
        """Initialize the evidence collector with empty storage."""
        self._evidence: List[EvidenceItem] = []
        self._evidence_by_domain: Dict[str, List[EvidenceItem]] = {}
    
    def collect_file_evidence(self, file_path: str, context: str, domain: str = "general") -> EvidenceItem:
        """
        Collect evidence about a file's existence, content, or properties.
        
        Args:
            file_path: Path to the file being referenced as evidence
            context: Human-readable explanation of why this file is evidence
            domain: The audit domain this evidence belongs to (default: "general")
        
        Returns:
            EvidenceItem: The created evidence item
        
        Example:
            >>> collector = EvidenceCollector()
            >>> evidence = collector.collect_file_evidence(
            ...     "autonomy/action_classifier.py",
            ...     "Contains risk class definitions",
            ...     "autonomy"
            ... )
        """
        evidence = EvidenceItem(
            evidence_type="file",
            reference=file_path,
            context=context,
            domain=domain,
            metadata={"file_path": file_path}
        )
        
        self._add_evidence(evidence)
        return evidence
    
    def collect_code_evidence(
        self, 
        file_path: str, 
        line_range: Tuple[int, int], 
        context: str,
        domain: str = "general"
    ) -> EvidenceItem:
        """
        Collect evidence about specific code within a file.
        
        Args:
            file_path: Path to the file containing the code
            line_range: Tuple of (start_line, end_line) for the code section
            context: Human-readable explanation of what this code demonstrates
            domain: The audit domain this evidence belongs to (default: "general")
        
        Returns:
            EvidenceItem: The created evidence item
        
        Example:
            >>> collector = EvidenceCollector()
            >>> evidence = collector.collect_code_evidence(
            ...     "memory/retrieval.py",
            ...     (45, 67),
            ...     "RetrievalEngine contains no write methods",
            ...     "memory"
            ... )
        """
        start_line, end_line = line_range
        reference = f"{file_path}:{start_line}-{end_line}"
        
        evidence = EvidenceItem(
            evidence_type="code",
            reference=reference,
            context=context,
            domain=domain,
            metadata={
                "file_path": file_path,
                "start_line": start_line,
                "end_line": end_line,
                "line_range": line_range
            }
        )
        
        self._add_evidence(evidence)
        return evidence
    
    def collect_test_evidence(
        self, 
        test_ref: str, 
        result: bool, 
        context: str,
        domain: str = "general"
    ) -> EvidenceItem:
        """
        Collect evidence about test execution results.
        
        Args:
            test_ref: Reference to the test (e.g., "tests/test_autonomy.py::test_risk_classes")
            result: Whether the test passed (True) or failed (False)
            context: Human-readable explanation of what this test validates
            domain: The audit domain this evidence belongs to (default: "general")
        
        Returns:
            EvidenceItem: The created evidence item
        
        Example:
            >>> collector = EvidenceCollector()
            >>> evidence = collector.collect_test_evidence(
            ...     "tests/test_invariants.py::test_inv_02_enforcement",
            ...     True,
            ...     "INV-02 enforcement test passes",
            ...     "constitutional"
            ... )
        """
        evidence = EvidenceItem(
            evidence_type="test",
            reference=test_ref,
            context=context,
            domain=domain,
            metadata={
                "test_ref": test_ref,
                "result": result,
                "status": "passed" if result else "failed"
            }
        )
        
        self._add_evidence(evidence)
        return evidence
    
    def get_evidence_for_domain(self, domain: str) -> List[EvidenceItem]:
        """
        Retrieve all evidence items for a specific audit domain.
        
        Args:
            domain: The audit domain to retrieve evidence for
        
        Returns:
            List[EvidenceItem]: All evidence items for the specified domain,
                               or empty list if no evidence exists for that domain
        
        Example:
            >>> collector = EvidenceCollector()
            >>> collector.collect_file_evidence("autonomy/gate.py", "...", "autonomy")
            >>> collector.collect_test_evidence("tests/test_gate.py::...", True, "...", "autonomy")
            >>> autonomy_evidence = collector.get_evidence_for_domain("autonomy")
            >>> len(autonomy_evidence)
            2
        """
        return self._evidence_by_domain.get(domain, [])
    
    def get_all_evidence(self) -> List[EvidenceItem]:
        """
        Retrieve all evidence items across all domains.
        
        Returns:
            List[EvidenceItem]: All evidence items collected
        """
        return self._evidence.copy()
    
    def get_evidence_count(self) -> int:
        """
        Get the total number of evidence items collected.
        
        Returns:
            int: Total count of evidence items
        """
        return len(self._evidence)
    
    def get_domains(self) -> List[str]:
        """
        Get a list of all domains that have collected evidence.
        
        Returns:
            List[str]: List of domain names with evidence
        """
        return list(self._evidence_by_domain.keys())
    
    def clear(self):
        """
        Clear all collected evidence.
        
        Useful for resetting the collector between audit runs.
        """
        self._evidence.clear()
        self._evidence_by_domain.clear()
    
    def _add_evidence(self, evidence: EvidenceItem):
        """
        Internal method to add evidence to both the main list and domain index.
        
        Args:
            evidence: The evidence item to add
        """
        self._evidence.append(evidence)
        
        # Add to domain index
        if evidence.domain not in self._evidence_by_domain:
            self._evidence_by_domain[evidence.domain] = []
        
        self._evidence_by_domain[evidence.domain].append(evidence)
