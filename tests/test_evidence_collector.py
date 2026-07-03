"""
Unit tests for EvidenceCollector class.

Tests evidence collection methods, domain-based filtering, and storage functionality.
"""

import pytest
from audit.infrastructure.evidence_collector import EvidenceCollector
from audit.models import EvidenceItem


class TestFileEvidence:
    """Test file evidence collection."""
    
    def test_collect_file_evidence_creates_item(self):
        """Test that collecting file evidence creates an EvidenceItem."""
        collector = EvidenceCollector()
        evidence = collector.collect_file_evidence(
            "autonomy/action_classifier.py",
            "Contains risk class definitions",
            "autonomy"
        )
        
        assert isinstance(evidence, EvidenceItem)
        assert evidence.evidence_type == "file"
        assert evidence.reference == "autonomy/action_classifier.py"
        assert evidence.context == "Contains risk class definitions"
        assert evidence.domain == "autonomy"
        assert evidence.metadata["file_path"] == "autonomy/action_classifier.py"
    
    def test_file_evidence_stored_in_collector(self):
        """Test that file evidence is stored in the collector."""
        collector = EvidenceCollector()
        collector.collect_file_evidence(
            "memory/retrieval.py",
            "Memory retrieval implementation",
            "memory"
        )
        
        all_evidence = collector.get_all_evidence()
        assert len(all_evidence) == 1
        assert all_evidence[0].reference == "memory/retrieval.py"
    
    def test_file_evidence_default_domain(self):
        """Test that file evidence uses default domain if not specified."""
        collector = EvidenceCollector()
        evidence = collector.collect_file_evidence(
            "config/settings.py",
            "Configuration file"
        )
        
        assert evidence.domain == "general"


class TestCodeEvidence:
    """Test code evidence collection."""
    
    def test_collect_code_evidence_creates_item(self):
        """Test that collecting code evidence creates an EvidenceItem."""
        collector = EvidenceCollector()
        evidence = collector.collect_code_evidence(
            "autonomy/execution_gate.py",
            (45, 67),
            "ExecutionGate sequence validation",
            "autonomy"
        )
        
        assert isinstance(evidence, EvidenceItem)
        assert evidence.evidence_type == "code"
        assert evidence.reference == "autonomy/execution_gate.py:45-67"
        assert evidence.context == "ExecutionGate sequence validation"
        assert evidence.domain == "autonomy"
        assert evidence.metadata["file_path"] == "autonomy/execution_gate.py"
        assert evidence.metadata["start_line"] == 45
        assert evidence.metadata["end_line"] == 67
        assert evidence.metadata["line_range"] == (45, 67)
    
    def test_code_evidence_line_range_in_reference(self):
        """Test that code evidence reference includes line range."""
        collector = EvidenceCollector()
        evidence = collector.collect_code_evidence(
            "memory/write_gate.py",
            (100, 150),
            "Write gate preconditions",
            "memory"
        )
        
        assert "100-150" in evidence.reference
        assert evidence.reference.startswith("memory/write_gate.py:")
    
    def test_code_evidence_stored_in_collector(self):
        """Test that code evidence is stored in the collector."""
        collector = EvidenceCollector()
        collector.collect_code_evidence(
            "connectors/base.py",
            (10, 20),
            "Base interface definition",
            "connector"
        )
        
        all_evidence = collector.get_all_evidence()
        assert len(all_evidence) == 1
        assert all_evidence[0].evidence_type == "code"


class TestTestEvidence:
    """Test test evidence collection."""
    
    def test_collect_test_evidence_creates_item(self):
        """Test that collecting test evidence creates an EvidenceItem."""
        collector = EvidenceCollector()
        evidence = collector.collect_test_evidence(
            "tests/test_invariants.py::test_inv_02_enforcement",
            True,
            "INV-02 enforcement test passes",
            "constitutional"
        )
        
        assert isinstance(evidence, EvidenceItem)
        assert evidence.evidence_type == "test"
        assert evidence.reference == "tests/test_invariants.py::test_inv_02_enforcement"
        assert evidence.context == "INV-02 enforcement test passes"
        assert evidence.domain == "constitutional"
        assert evidence.metadata["test_ref"] == "tests/test_invariants.py::test_inv_02_enforcement"
        assert evidence.metadata["result"] is True
        assert evidence.metadata["status"] == "passed"
    
    def test_test_evidence_failed_result(self):
        """Test that failed test evidence has correct status."""
        collector = EvidenceCollector()
        evidence = collector.collect_test_evidence(
            "tests/test_memory.py::test_write_gate",
            False,
            "Write gate test failed",
            "memory"
        )
        
        assert evidence.metadata["result"] is False
        assert evidence.metadata["status"] == "failed"
    
    def test_test_evidence_stored_in_collector(self):
        """Test that test evidence is stored in the collector."""
        collector = EvidenceCollector()
        collector.collect_test_evidence(
            "tests/test_autonomy.py::test_risk_classes",
            True,
            "Risk class test passes",
            "autonomy"
        )
        
        all_evidence = collector.get_all_evidence()
        assert len(all_evidence) == 1
        assert all_evidence[0].evidence_type == "test"


class TestDomainFiltering:
    """Test domain-based evidence filtering."""
    
    def test_get_evidence_for_domain_filters_correctly(self):
        """Test that getting evidence by domain returns only that domain's evidence."""
        collector = EvidenceCollector()
        
        # Collect evidence for multiple domains
        collector.collect_file_evidence("autonomy/gate.py", "Gate file", "autonomy")
        collector.collect_file_evidence("memory/store.py", "Memory file", "memory")
        collector.collect_test_evidence("tests/test_autonomy.py::test_1", True, "Test 1", "autonomy")
        collector.collect_code_evidence("autonomy/classifier.py", (1, 10), "Code", "autonomy")
        
        # Get autonomy evidence
        autonomy_evidence = collector.get_evidence_for_domain("autonomy")
        
        assert len(autonomy_evidence) == 3
        for evidence in autonomy_evidence:
            assert evidence.domain == "autonomy"
    
    def test_get_evidence_for_domain_returns_empty_for_unknown(self):
        """Test that getting evidence for unknown domain returns empty list."""
        collector = EvidenceCollector()
        collector.collect_file_evidence("file.py", "Context", "domain1")
        
        unknown_evidence = collector.get_evidence_for_domain("unknown_domain")
        assert len(unknown_evidence) == 0
        assert unknown_evidence == []
    
    def test_multiple_domains_independent(self):
        """Test that evidence for different domains is stored independently."""
        collector = EvidenceCollector()
        
        collector.collect_file_evidence("file1.py", "Context 1", "domain1")
        collector.collect_file_evidence("file2.py", "Context 2", "domain2")
        collector.collect_file_evidence("file3.py", "Context 3", "domain1")
        
        domain1_evidence = collector.get_evidence_for_domain("domain1")
        domain2_evidence = collector.get_evidence_for_domain("domain2")
        
        assert len(domain1_evidence) == 2
        assert len(domain2_evidence) == 1


class TestCollectorMethods:
    """Test collector utility methods."""
    
    def test_get_all_evidence_returns_all_items(self):
        """Test that get_all_evidence returns all collected evidence."""
        collector = EvidenceCollector()
        
        collector.collect_file_evidence("file1.py", "Context 1", "domain1")
        collector.collect_code_evidence("file2.py", (1, 10), "Context 2", "domain2")
        collector.collect_test_evidence("test1", True, "Context 3", "domain3")
        
        all_evidence = collector.get_all_evidence()
        assert len(all_evidence) == 3
    
    def test_get_evidence_count(self):
        """Test that get_evidence_count returns correct count."""
        collector = EvidenceCollector()
        
        assert collector.get_evidence_count() == 0
        
        collector.collect_file_evidence("file1.py", "Context", "domain1")
        assert collector.get_evidence_count() == 1
        
        collector.collect_file_evidence("file2.py", "Context", "domain1")
        collector.collect_test_evidence("test1", True, "Context", "domain2")
        assert collector.get_evidence_count() == 3
    
    def test_get_domains(self):
        """Test that get_domains returns list of domains with evidence."""
        collector = EvidenceCollector()
        
        collector.collect_file_evidence("file1.py", "Context", "autonomy")
        collector.collect_file_evidence("file2.py", "Context", "memory")
        collector.collect_file_evidence("file3.py", "Context", "autonomy")
        
        domains = collector.get_domains()
        assert len(domains) == 2
        assert "autonomy" in domains
        assert "memory" in domains
    
    def test_clear_removes_all_evidence(self):
        """Test that clear removes all collected evidence."""
        collector = EvidenceCollector()
        
        collector.collect_file_evidence("file1.py", "Context", "domain1")
        collector.collect_code_evidence("file2.py", (1, 10), "Context", "domain2")
        collector.collect_test_evidence("test1", True, "Context", "domain3")
        
        assert collector.get_evidence_count() == 3
        
        collector.clear()
        
        assert collector.get_evidence_count() == 0
        assert len(collector.get_all_evidence()) == 0
        assert len(collector.get_domains()) == 0


class TestEvidenceImmutability:
    """Test that evidence items are immutable."""
    
    def test_evidence_items_are_frozen(self):
        """Test that EvidenceItem dataclass is frozen and immutable."""
        collector = EvidenceCollector()
        evidence = collector.collect_file_evidence("file.py", "Context", "domain")
        
        with pytest.raises(AttributeError):
            evidence.reference = "modified.py"
        
        with pytest.raises(AttributeError):
            evidence.domain = "modified_domain"


class TestEdgeCases:
    """Test edge cases and boundary conditions."""
    
    def test_empty_collector(self):
        """Test behavior of empty collector."""
        collector = EvidenceCollector()
        
        assert collector.get_evidence_count() == 0
        assert len(collector.get_all_evidence()) == 0
        assert len(collector.get_domains()) == 0
        assert collector.get_evidence_for_domain("any") == []
    
    def test_single_domain_multiple_types(self):
        """Test collecting different evidence types for same domain."""
        collector = EvidenceCollector()
        
        collector.collect_file_evidence("file.py", "File", "domain")
        collector.collect_code_evidence("file.py", (1, 10), "Code", "domain")
        collector.collect_test_evidence("test", True, "Test", "domain")
        
        domain_evidence = collector.get_evidence_for_domain("domain")
        assert len(domain_evidence) == 3
        
        types = {e.evidence_type for e in domain_evidence}
        assert types == {"file", "code", "test"}
    
    def test_get_all_evidence_returns_copy(self):
        """Test that get_all_evidence returns a copy, not the original list."""
        collector = EvidenceCollector()
        collector.collect_file_evidence("file.py", "Context", "domain")
        
        evidence1 = collector.get_all_evidence()
        evidence2 = collector.get_all_evidence()
        
        # Both should have the same content
        assert len(evidence1) == len(evidence2)
        assert evidence1[0] == evidence2[0]
        
        # But modifying one list shouldn't affect the other
        evidence1.append(EvidenceItem(
            evidence_type="fake",
            reference="fake",
            context="fake",
            domain="fake",
            metadata={}
        ))
        
        assert len(evidence1) == 2
        assert len(evidence2) == 1
        assert collector.get_evidence_count() == 1
