"""
Unit tests for TestCoverageAnalyzer infrastructure service.

Tests coverage measurement, test existence validation, and invariant-to-test mapping.

Validates: Requirements 11.1, 11.2, 11.3
"""

import pytest
from pathlib import Path
from audit.infrastructure.test_analyzer import TestCoverageAnalyzer, CoverageReport


class TestTestCoverageAnalyzer:
    """Test suite for TestCoverageAnalyzer functionality."""
    
    @pytest.fixture
    def temp_project(self, tmp_path):
        """
        Create a temporary project structure with test files.
        
        Structure:
        tmp_path/
        ├── src/
        │   ├── autonomy.py
        │   └── memory.py
        ├── tests/
        │   ├── test_autonomy.py
        │   ├── test_memory.py
        │   └── subdir/
        │       └── test_nested.py
        """
        # Create source files
        src_dir = tmp_path / "src"
        src_dir.mkdir()
        
        (src_dir / "autonomy.py").write_text("""
def classify_action(action):
    \"\"\"Classify action risk level.\"\"\"
    return "SAFE"

def execute_action(action):
    \"\"\"Execute classified action.\"\"\"
    pass
""")
        
        (src_dir / "memory.py").write_text("""
def store_memory(data):
    \"\"\"Store memory record.\"\"\"
    pass

def retrieve_memory(query):
    \"\"\"Retrieve memory record.\"\"\"
    return None
""")
        
        # Create test files
        tests_dir = tmp_path / "tests"
        tests_dir.mkdir()
        
        (tests_dir / "test_autonomy.py").write_text("""
# Tests for autonomy module
# Validates INV-01: Truth Preservation

def test_classify_safe_action():
    \"\"\"Test safe action classification.
    
    Validates INV-01 and INV-02.
    \"\"\"
    pass

def test_classify_destructive_action():
    \"\"\"Test destructive action classification.\"\"\"
    pass

class TestActionExecution:
    def test_execute_with_permission():
        \"\"\"Test execution with proper permission.
        
        References: INV-03
        \"\"\"
        pass
""")
        
        (tests_dir / "test_memory.py").write_text("""
# Tests for memory module
# Validates INV-04: Memory Integrity

def test_store_memory():
    \"\"\"Test memory storage. Validates INV-04.\"\"\"
    pass

def test_retrieve_memory():
    \"\"\"Test memory retrieval. Validates INV-05.\"\"\"
    pass

def test_memory_contradiction():
    # Validates INV-06
    pass
""")
        
        # Create nested test file
        nested_dir = tests_dir / "subdir"
        nested_dir.mkdir()
        
        (nested_dir / "test_nested.py").write_text("""
def test_nested_functionality():
    \"\"\"Test nested component. INV-07 validation.\"\"\"
    pass
""")
        
        return tmp_path
    
    def test_analyzer_initialization_default(self):
        """Test TestCoverageAnalyzer initialization with default paths."""
        analyzer = TestCoverageAnalyzer()
        
        assert analyzer.project_root == Path.cwd()
        assert analyzer.test_directory == Path.cwd() / "tests"
    
    def test_analyzer_initialization_custom_paths(self, temp_project):
        """Test TestCoverageAnalyzer initialization with custom paths."""
        analyzer = TestCoverageAnalyzer(
            project_root=str(temp_project),
            test_directory="tests"
        )
        
        assert analyzer.project_root == temp_project
        assert analyzer.test_directory == temp_project / "tests"
    
    def test_get_coverage_for_module_no_coverage_data(self, temp_project):
        """
        Test get_coverage_for_module when coverage data is unavailable.
        
        Validates: Requirement 11.1 (graceful handling when coverage unavailable)
        """
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        # Get coverage for a module when no .coverage file exists
        report = analyzer.get_coverage_for_module("src.autonomy")
        
        # Should return a report indicating no coverage data
        assert isinstance(report, CoverageReport)
        assert report.module_name == "src.autonomy"
        assert report.total_statements == 0
        assert report.covered_statements == 0
        assert report.coverage_percentage == 0.0
        assert report.metadata["coverage_available"] is False
    
    def test_get_coverage_for_module_module_path_normalization(self, temp_project):
        """Test module path normalization from dot notation to file path."""
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        # Test dot notation conversion
        report1 = analyzer.get_coverage_for_module("src.autonomy")
        report2 = analyzer.get_coverage_for_module("src/autonomy.py")
        
        # Both should reference the same module
        assert report1.module_name == "src.autonomy"
        assert report2.module_name == "src/autonomy.py"
    
    def test_get_coverage_for_module_nonexistent_module(self, temp_project):
        """Test get_coverage_for_module with nonexistent module."""
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        report = analyzer.get_coverage_for_module("nonexistent.module")
        
        assert report.total_statements == 0
        assert report.coverage_percentage == 0.0
        assert report.metadata.get("coverage_available") is False
        assert "reason" in report.metadata
    
    def test_verify_test_exists_file_only(self, temp_project):
        """
        Test verify_test_exists with just a test file reference.
        
        Validates: Requirement 11.2 (test case existence validation)
        """
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        # Test with file paths
        assert analyzer.verify_test_exists("tests/test_autonomy.py") is True
        assert analyzer.verify_test_exists("tests/test_memory.py") is True
        assert analyzer.verify_test_exists("tests/subdir/test_nested.py") is True
        
        # Nonexistent file
        assert analyzer.verify_test_exists("tests/test_missing.py") is False
    
    def test_verify_test_exists_function_name_only(self, temp_project):
        """Test verify_test_exists with just a test function name."""
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        # Search for test function across all files
        assert analyzer.verify_test_exists("test_classify_safe_action") is True
        assert analyzer.verify_test_exists("test_store_memory") is True
        assert analyzer.verify_test_exists("test_nested_functionality") is True
        
        # Nonexistent function
        assert analyzer.verify_test_exists("test_nonexistent") is False
    
    def test_verify_test_exists_pytest_style_file_function(self, temp_project):
        """Test verify_test_exists with pytest-style file::function reference."""
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        # Full pytest reference
        assert analyzer.verify_test_exists("tests/test_autonomy.py::test_classify_safe_action") is True
        assert analyzer.verify_test_exists("tests/test_memory.py::test_store_memory") is True
        
        # Wrong combination
        assert analyzer.verify_test_exists("tests/test_autonomy.py::test_store_memory") is False
    
    def test_verify_test_exists_pytest_style_class_method(self, temp_project):
        """Test verify_test_exists with pytest-style file::class::method reference."""
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        # Class method reference
        assert analyzer.verify_test_exists(
            "tests/test_autonomy.py::TestActionExecution::test_execute_with_permission"
        ) is True
        
        # Wrong class name
        assert analyzer.verify_test_exists(
            "tests/test_autonomy.py::WrongClass::test_execute_with_permission"
        ) is False
    
    def test_verify_test_exists_empty_or_invalid_input(self, temp_project):
        """Test verify_test_exists with empty or invalid input."""
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        assert analyzer.verify_test_exists("") is False
        assert analyzer.verify_test_exists(None) is False
    
    def test_verify_test_exists_is_deterministic(self, temp_project):
        """
        Test verify_test_exists produces consistent results.
        
        Validates: Requirement 11.2 (deterministic test validation)
        """
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        # Call multiple times with same reference
        results = [analyzer.verify_test_exists("test_classify_safe_action") for _ in range(5)]
        
        # All results should be identical
        assert all(result is True for result in results)
    
    def test_get_tests_for_invariant_single_invariant(self, temp_project):
        """
        Test get_tests_for_invariant finds tests for a specific invariant.
        
        Validates: Requirement 11.3 (invariant-to-test mapping)
        """
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        # Get tests for INV-01
        tests = analyzer.get_tests_for_invariant("INV-01")
        
        # Should find test_classify_safe_action which mentions INV-01
        assert len(tests) > 0
        assert any("test_classify_safe_action" in test for test in tests)
    
    def test_get_tests_for_invariant_multiple_tests(self, temp_project):
        """Test get_tests_for_invariant when multiple tests reference same invariant."""
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        # INV-01 is mentioned in test_classify_safe_action
        tests = analyzer.get_tests_for_invariant("INV-01")
        
        assert len(tests) >= 1
        
        # All returned tests should be in pytest format
        for test in tests:
            assert "::" in test  # pytest format: file::function
    
    def test_get_tests_for_invariant_no_matches(self, temp_project):
        """Test get_tests_for_invariant returns empty list when no tests found."""
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        # Invariant not mentioned in any test
        tests = analyzer.get_tests_for_invariant("INV-99")
        
        assert tests == []
    
    def test_get_tests_for_invariant_various_formats(self, temp_project):
        """Test get_tests_for_invariant finds invariants in various reference formats."""
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        # INV-02 is in docstring: "Validates INV-01 and INV-02"
        tests_inv02 = analyzer.get_tests_for_invariant("INV-02")
        assert len(tests_inv02) > 0
        
        # INV-03 is in comment: "References: INV-03"
        tests_inv03 = analyzer.get_tests_for_invariant("INV-03")
        assert len(tests_inv03) > 0
        
        # INV-04 is inline: "Test memory storage. Validates INV-04."
        tests_inv04 = analyzer.get_tests_for_invariant("INV-04")
        assert len(tests_inv04) > 0
    
    def test_get_tests_for_invariant_caching(self, temp_project):
        """Test that invariant mapping uses caching for efficiency."""
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        # First call builds cache
        tests1 = analyzer.get_tests_for_invariant("INV-01")
        
        # Second call should use cache
        tests2 = analyzer.get_tests_for_invariant("INV-01")
        
        # Results should be identical
        assert tests1 == tests2
        
        # Cache should be populated
        assert analyzer._invariant_mapping_cache is not None
    
    def test_get_tests_for_invariant_empty_input(self, temp_project):
        """Test get_tests_for_invariant with empty or invalid input."""
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        assert analyzer.get_tests_for_invariant("") == []
        assert analyzer.get_tests_for_invariant(None) == []
    
    def test_discover_test_files(self, temp_project):
        """Test that test file discovery finds all test files."""
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        test_files = analyzer._discover_test_files()
        
        # Should find all 3 test files
        assert len(test_files) == 3
        
        # Check that specific files are found
        file_names = [f.name for f in test_files]
        assert "test_autonomy.py" in file_names
        assert "test_memory.py" in file_names
        assert "test_nested.py" in file_names
    
    def test_discover_test_files_caching(self, temp_project):
        """Test that test file discovery uses caching."""
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        # First call
        files1 = analyzer._discover_test_files()
        
        # Second call should use cache
        files2 = analyzer._discover_test_files()
        
        # Should return same objects (cached)
        assert files1 is files2
    
    def test_parse_test_reference_file_only(self, temp_project):
        """Test parsing test reference with file only."""
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        file, func, cls = analyzer._parse_test_reference("tests/test_autonomy.py")
        
        assert file == "tests/test_autonomy.py"
        assert func is None
        assert cls is None
    
    def test_parse_test_reference_file_and_function(self, temp_project):
        """Test parsing test reference with file and function."""
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        file, func, cls = analyzer._parse_test_reference("tests/test_autonomy.py::test_classify_safe_action")
        
        assert file == "tests/test_autonomy.py"
        assert func == "test_classify_safe_action"
        assert cls is None
    
    def test_parse_test_reference_file_class_method(self, temp_project):
        """Test parsing test reference with file, class, and method."""
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        file, func, cls = analyzer._parse_test_reference(
            "tests/test_autonomy.py::TestActionExecution::test_execute_with_permission"
        )
        
        assert file == "tests/test_autonomy.py"
        assert func == "test_execute_with_permission"
        assert cls == "TestActionExecution"
    
    def test_parse_test_reference_function_only(self, temp_project):
        """Test parsing test reference with function name only."""
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        file, func, cls = analyzer._parse_test_reference("test_classify_safe_action")
        
        assert file is None
        assert func == "test_classify_safe_action"
        assert cls is None
    
    def test_extract_test_functions(self, temp_project):
        """Test extraction of test function names from file content."""
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        content = """
def test_first_function():
    pass

def helper_function():
    pass

def test_second_function():
    pass

class TestClass:
    def test_method(self):
        pass
"""
        
        functions = analyzer._extract_test_functions(content)
        
        # Should find test functions (starting with test_)
        assert "test_first_function" in functions
        assert "test_second_function" in functions
        assert "test_method" in functions
        
        # Should not include non-test functions
        assert "helper_function" not in functions
    
    def test_normalize_module_path_dot_notation(self, temp_project):
        """Test module path normalization from dot notation."""
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        # Dot notation to file path
        result = analyzer._normalize_module_path("src.autonomy")
        assert result == "src/autonomy.py"
        
        result = analyzer._normalize_module_path("audit.infrastructure.test_analyzer")
        assert result == "audit/infrastructure/test_analyzer.py"
    
    def test_normalize_module_path_file_path(self, temp_project):
        """Test module path normalization preserves file paths."""
        analyzer = TestCoverageAnalyzer(project_root=str(temp_project))
        
        # Already a file path
        result = analyzer._normalize_module_path("src/autonomy.py")
        assert result == "src/autonomy.py"
        
        result = analyzer._normalize_module_path("src\\autonomy.py")
        assert result == "src\\autonomy.py"
    
    def test_coverage_report_dataclass_immutability(self):
        """Test that CoverageReport is immutable (frozen dataclass)."""
        report = CoverageReport(
            module_name="test_module",
            total_statements=100,
            covered_statements=80,
            missing_lines=[1, 2, 3],
            coverage_percentage=80.0
        )
        
        # Attempting to modify should raise an error (FrozenInstanceError or AttributeError)
        with pytest.raises((AttributeError, Exception)):
            report.coverage_percentage = 90.0
    
    def test_coverage_report_metadata_initialization(self):
        """Test CoverageReport metadata dict initialization."""
        # Without metadata
        report1 = CoverageReport(
            module_name="test",
            total_statements=10,
            covered_statements=8,
            missing_lines=[],
            coverage_percentage=80.0
        )
        assert report1.metadata == {}
        
        # With metadata
        report2 = CoverageReport(
            module_name="test",
            total_statements=10,
            covered_statements=8,
            missing_lines=[],
            coverage_percentage=80.0,
            metadata={"key": "value"}
        )
        assert report2.metadata == {"key": "value"}


class TestTestCoverageAnalyzerEdgeCases:
    """Test edge cases and error handling for TestCoverageAnalyzer."""
    
    def test_verify_test_exists_with_special_characters(self, tmp_path):
        """Test verify_test_exists handles test names with special characters."""
        tests_dir = tmp_path / "tests"
        tests_dir.mkdir()
        
        (tests_dir / "test_special.py").write_text("""
def test_with_underscores_and_numbers_123():
    pass

def test_hyphen_not_valid_but_underscore_is():
    pass
""")
        
        analyzer = TestCoverageAnalyzer(project_root=str(tmp_path))
        
        assert analyzer.verify_test_exists("test_with_underscores_and_numbers_123") is True
        assert analyzer.verify_test_exists("test_hyphen_not_valid_but_underscore_is") is True
    
    def test_get_tests_for_invariant_in_nested_directories(self, tmp_path):
        """Test invariant mapping works with nested test directories."""
        tests_dir = tmp_path / "tests"
        tests_dir.mkdir()
        
        nested = tests_dir / "nested" / "deep"
        nested.mkdir(parents=True)
        
        (nested / "test_deep.py").write_text("""
def test_deep_functionality():
    \"\"\"Tests INV-42 deep in the hierarchy.\"\"\"
    pass
""")
        
        analyzer = TestCoverageAnalyzer(project_root=str(tmp_path))
        
        tests = analyzer.get_tests_for_invariant("INV-42")
        
        assert len(tests) > 0
        assert any("test_deep_functionality" in test for test in tests)
    
    def test_verify_test_exists_with_unicode_in_docstring(self, tmp_path):
        """Test test verification works with unicode characters in docstrings."""
        tests_dir = tmp_path / "tests"
        tests_dir.mkdir()
        
        (tests_dir / "test_unicode.py").write_text("""
def test_with_unicode():
    \"\"\"Test with émojis 🚀 and spëcial çhars.\"\"\"
    pass
""", encoding='utf-8')
        
        analyzer = TestCoverageAnalyzer(project_root=str(tmp_path))
        
        assert analyzer.verify_test_exists("test_with_unicode") is True
    
    def test_get_tests_for_invariant_multiple_invariants_per_test(self, tmp_path):
        """Test that a test validating multiple invariants is mapped to all of them."""
        tests_dir = tmp_path / "tests"
        tests_dir.mkdir()
        
        (tests_dir / "test_multi.py").write_text("""
def test_multiple_invariants():
    \"\"\"Tests INV-10, INV-11, and INV-12 together.\"\"\"
    pass
""")
        
        analyzer = TestCoverageAnalyzer(project_root=str(tmp_path))
        
        tests_inv10 = analyzer.get_tests_for_invariant("INV-10")
        tests_inv11 = analyzer.get_tests_for_invariant("INV-11")
        tests_inv12 = analyzer.get_tests_for_invariant("INV-12")
        
        # All three should have the same test mapped
        assert len(tests_inv10) > 0
        assert len(tests_inv11) > 0
        assert len(tests_inv12) > 0
        
        # Should all reference the same test
        assert "test_multiple_invariants" in tests_inv10[0]
        assert "test_multiple_invariants" in tests_inv11[0]
        assert "test_multiple_invariants" in tests_inv12[0]
    
    def test_empty_test_directory(self, tmp_path):
        """Test analyzer behavior with empty test directory."""
        tests_dir = tmp_path / "tests"
        tests_dir.mkdir()
        
        analyzer = TestCoverageAnalyzer(project_root=str(tmp_path))
        
        # Should handle gracefully
        test_files = analyzer._discover_test_files()
        assert test_files == []
        
        tests = analyzer.get_tests_for_invariant("INV-01")
        assert tests == []
    
    def test_nonexistent_test_directory(self, tmp_path):
        """Test analyzer behavior when test directory doesn't exist."""
        analyzer = TestCoverageAnalyzer(
            project_root=str(tmp_path),
            test_directory="nonexistent_tests"
        )
        
        # Should handle gracefully
        test_files = analyzer._discover_test_files()
        assert test_files == []
        
        assert analyzer.verify_test_exists("any_test") is False
