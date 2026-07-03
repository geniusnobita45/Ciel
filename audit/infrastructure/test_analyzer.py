"""
TestCoverageAnalyzer - Infrastructure service for test coverage analysis and validation.

This module provides test coverage measurement capabilities using coverage.py integration,
test case existence validation, and invariant-to-test mapping for audit validators.

Validates: Requirements 11.1, 11.2, 11.3
"""

import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass


@dataclass(frozen=True)
class CoverageReport:
    """
    Coverage metrics for a specific module.
    
    Provides detailed coverage statistics including line coverage,
    branch coverage, and uncovered line ranges.
    """
    module_name: str
    total_statements: int
    covered_statements: int
    missing_lines: List[int]
    coverage_percentage: float
    branch_coverage: Optional[float] = None
    metadata: Dict[str, Any] = None
    
    def __post_init__(self):
        """Initialize metadata dict if None."""
        if self.metadata is None:
            object.__setattr__(self, 'metadata', {})


class TestCoverageAnalyzer:
    """
    Provides test coverage analysis and test-to-requirement mapping capabilities.
    
    Integrates with coverage.py for coverage measurement and provides test validation
    and invariant-to-test mapping for constitutional enforcement verification.
    """
    
    def __init__(self, project_root: str = None, test_directory: str = "tests"):
        """
        Initialize TestCoverageAnalyzer with project paths.
        
        Args:
            project_root: Root directory of the project (defaults to current working directory)
            test_directory: Directory containing test files (relative to project_root)
        """
        self.project_root = Path(project_root) if project_root else Path.cwd()
        self.test_directory = self.project_root / test_directory
        
        # Cache for test file discovery to avoid repeated filesystem scans
        self._test_files_cache: Optional[List[Path]] = None
        
        # Cache for invariant-to-test mappings extracted from test files
        self._invariant_mapping_cache: Optional[Dict[str, List[str]]] = None
    
    def get_coverage_for_module(self, module: str) -> CoverageReport:
        """
        Retrieve coverage metrics for a specific module using coverage.py integration.
        
        This method attempts to integrate with coverage.py to retrieve actual coverage
        data. If coverage data is not available (coverage.py not installed or no data
        file exists), it returns a report indicating coverage data is unavailable.
        
        Args:
            module: Module path in Python import format (e.g., "autonomy.action_classifier")
                   or file path format (e.g., "autonomy/action_classifier.py")
            
        Returns:
            CoverageReport with coverage metrics for the specified module
            
        Validates: Requirement 11.1 (test coverage measurement for enforcement points)
        """
        # Normalize module path to file path format
        module_file_path = self._normalize_module_path(module)
        
        try:
            # Attempt to import coverage.py
            import coverage
            
            # Try to load existing coverage data
            cov = coverage.Coverage(data_file=str(self.project_root / ".coverage"))
            
            # Load coverage data if it exists
            try:
                cov.load()
            except coverage.CoverageException:
                # No coverage data available
                return self._create_no_coverage_report(module)
            
            # Get coverage data for the specific file
            try:
                # Convert module path to absolute file path
                file_path = self._resolve_module_file_path(module_file_path)
                
                if not file_path or not file_path.exists():
                    return self._create_no_coverage_report(module, 
                        reason="Module file not found")
                
                # Get analysis for the file
                analysis = cov.analysis2(str(file_path))
                
                # analysis returns: (filename, statements, excluded, missing, missing_formatted)
                filename, statements, excluded, missing, missing_formatted = analysis
                
                total_statements = len(statements)
                covered_statements = total_statements - len(missing)
                coverage_percentage = (covered_statements / total_statements * 100) if total_statements > 0 else 0.0
                
                return CoverageReport(
                    module_name=module,
                    total_statements=total_statements,
                    covered_statements=covered_statements,
                    missing_lines=sorted(missing),
                    coverage_percentage=round(coverage_percentage, 2),
                    metadata={
                        "file_path": str(file_path),
                        "excluded_lines": len(excluded),
                        "missing_formatted": missing_formatted
                    }
                )
                
            except coverage.CoverageException as e:
                return self._create_no_coverage_report(module, 
                    reason=f"Coverage analysis failed: {str(e)}")
        
        except ImportError:
            # coverage.py is not installed
            return self._create_no_coverage_report(module, 
                reason="coverage.py not installed")
        except Exception as e:
            # Unexpected error during coverage retrieval
            return self._create_no_coverage_report(module, 
                reason=f"Unexpected error: {str(e)}")
    
    def verify_test_exists(self, test_ref: str) -> bool:
        """
        Verify that a test case exists in the test suite.
        
        Validates test existence by checking for test files and test functions/methods
        matching the provided reference. Supports various test reference formats:
        - File path: "tests/test_autonomy.py"
        - Test function: "test_risk_classification"
        - Full reference: "tests/test_autonomy.py::test_risk_classification"
        - Class method: "tests/test_autonomy.py::TestActionClassifier::test_safe_action"
        
        Args:
            test_ref: Test reference in file path, function name, or pytest-style format
            
        Returns:
            True if the test exists, False otherwise
            
        Validates: Requirement 11.2 (verify each invariant has dedicated test case)
        """
        if not test_ref or not isinstance(test_ref, str):
            return False
        
        # Parse test reference to extract components
        test_file, test_function, test_class = self._parse_test_reference(test_ref)
        
        # Case 1: Full pytest-style reference (file::class::method or file::function)
        if test_file and test_function:
            return self._verify_test_in_file(test_file, test_function, test_class)
        
        # Case 2: Just a test file path
        if test_file and not test_function:
            return self._verify_test_file_exists(test_file)
        
        # Case 3: Just a test function/method name (search all test files)
        if test_function and not test_file:
            return self._search_test_function_in_all_files(test_function)
        
        return False
    
    def get_tests_for_invariant(self, invariant_id: str) -> List[str]:
        """
        Get list of test references that validate a specific invariant.
        
        Scans test files for test functions that reference the given invariant ID
        through docstrings, comments, or decorators. Common patterns include:
        - Docstring: "Tests INV-01: Truth Preservation"
        - Comment: "# Validates INV-03"
        - Decorator: @validates_invariant("INV-01")
        
        Args:
            invariant_id: Constitutional invariant identifier (e.g., "INV-01", "INV-15")
            
        Returns:
            List of test references in pytest format (e.g., "tests/test_memory.py::test_truth_preservation")
            
        Validates: Requirement 11.3 (invariant-to-test mapping for coverage validation)
        """
        if not invariant_id or not isinstance(invariant_id, str):
            return []
        
        # Build or retrieve cached mapping
        if self._invariant_mapping_cache is None:
            self._build_invariant_mapping_cache()
        
        # Return tests for this invariant (or empty list if none found)
        return self._invariant_mapping_cache.get(invariant_id, [])
    
    # Private helper methods
    
    def _normalize_module_path(self, module: str) -> str:
        """
        Normalize module path to consistent format.
        
        Converts Python import paths to file paths:
        - "autonomy.action_classifier" -> "autonomy/action_classifier.py"
        - "autonomy/action_classifier.py" -> "autonomy/action_classifier.py"
        """
        if not module:
            return ""
        
        # If already a file path, return as-is
        if module.endswith('.py') or '/' in module or '\\' in module:
            return module
        
        # Convert dot notation to file path
        file_path = module.replace('.', '/') + '.py'
        return file_path
    
    def _resolve_module_file_path(self, module_path: str) -> Optional[Path]:
        """
        Resolve module path to absolute file path.
        
        Args:
            module_path: Module path in file format (e.g., "autonomy/action_classifier.py")
            
        Returns:
            Absolute Path object if file exists, None otherwise
        """
        # Try as absolute path first
        path_obj = Path(module_path)
        if path_obj.is_absolute() and path_obj.exists():
            return path_obj
        
        # Try relative to project root
        relative_path = self.project_root / module_path
        if relative_path.exists():
            return relative_path
        
        return None
    
    def _create_no_coverage_report(self, module: str, reason: str = "No coverage data available") -> CoverageReport:
        """
        Create a CoverageReport indicating no coverage data is available.
        
        Args:
            module: Module name for the report
            reason: Reason why coverage data is unavailable
            
        Returns:
            CoverageReport with zero coverage and metadata explaining unavailability
        """
        return CoverageReport(
            module_name=module,
            total_statements=0,
            covered_statements=0,
            missing_lines=[],
            coverage_percentage=0.0,
            metadata={
                "coverage_available": False,
                "reason": reason
            }
        )
    
    def _parse_test_reference(self, test_ref: str) -> tuple:
        """
        Parse test reference into components (file, function, class).
        
        Supports pytest-style references:
        - "tests/test_autonomy.py::test_risk_classification" -> (file, function, None)
        - "tests/test_autonomy.py::TestClass::test_method" -> (file, function, class)
        - "tests/test_autonomy.py" -> (file, None, None)
        - "test_risk_classification" -> (None, function, None)
        
        Returns:
            Tuple of (test_file, test_function, test_class)
        """
        test_file = None
        test_function = None
        test_class = None
        
        # Check if this is a pytest-style reference with "::"
        if "::" in test_ref:
            parts = test_ref.split("::")
            test_file = parts[0]
            
            if len(parts) == 2:
                # file::function
                test_function = parts[1]
            elif len(parts) == 3:
                # file::class::method
                test_class = parts[1]
                test_function = parts[2]
        
        # Check if it's a file path (contains / or \ or ends with .py)
        elif '/' in test_ref or '\\' in test_ref or test_ref.endswith('.py'):
            test_file = test_ref
        
        # Otherwise, assume it's a test function name
        else:
            test_function = test_ref
        
        return test_file, test_function, test_class
    
    def _verify_test_file_exists(self, test_file: str) -> bool:
        """
        Verify that a test file exists.
        
        Args:
            test_file: Test file path (relative or absolute)
            
        Returns:
            True if file exists, False otherwise
        """
        file_path = Path(test_file)
        
        # Try as absolute path
        if file_path.is_absolute():
            return file_path.exists() and file_path.is_file()
        
        # Try relative to project root
        relative_path = self.project_root / test_file
        if relative_path.exists() and relative_path.is_file():
            return True
        
        # Try relative to test directory
        test_dir_path = self.test_directory / test_file
        if test_dir_path.exists() and test_dir_path.is_file():
            return True
        
        return False
    
    def _verify_test_in_file(self, test_file: str, test_function: str, test_class: Optional[str] = None) -> bool:
        """
        Verify that a specific test function exists in a test file.
        
        Args:
            test_file: Test file path
            test_function: Test function/method name
            test_class: Optional test class name
            
        Returns:
            True if the test exists, False otherwise
        """
        # First verify the file exists
        file_path = self._resolve_test_file_path(test_file)
        if not file_path or not file_path.exists():
            return False
        
        # Read file and search for test function
        try:
            content = file_path.read_text(encoding='utf-8')
            
            if test_class:
                # Look for class definition and method within it
                class_pattern = rf'class\s+{re.escape(test_class)}\s*[\(:]'
                method_pattern = rf'def\s+{re.escape(test_function)}\s*\('
                
                # Simple heuristic: check if both patterns exist
                if re.search(class_pattern, content) and re.search(method_pattern, content):
                    return True
            else:
                # Look for function definition at module level
                function_pattern = rf'def\s+{re.escape(test_function)}\s*\('
                if re.search(function_pattern, content):
                    return True
            
            return False
        except (IOError, UnicodeDecodeError):
            return False
    
    def _resolve_test_file_path(self, test_file: str) -> Optional[Path]:
        """
        Resolve test file path to absolute Path object.
        
        Args:
            test_file: Test file path (relative or absolute)
            
        Returns:
            Absolute Path object if file exists, None otherwise
        """
        file_path = Path(test_file)
        
        # Try as absolute path
        if file_path.is_absolute() and file_path.exists():
            return file_path
        
        # Try relative to project root
        relative_path = self.project_root / test_file
        if relative_path.exists():
            return relative_path
        
        # Try relative to test directory
        test_dir_path = self.test_directory / test_file
        if test_dir_path.exists():
            return test_dir_path
        
        return None
    
    def _search_test_function_in_all_files(self, test_function: str) -> bool:
        """
        Search for a test function across all test files.
        
        Args:
            test_function: Test function name to search for
            
        Returns:
            True if found in any test file, False otherwise
        """
        test_files = self._discover_test_files()
        
        function_pattern = rf'def\s+{re.escape(test_function)}\s*\('
        
        for test_file in test_files:
            try:
                content = test_file.read_text(encoding='utf-8')
                if re.search(function_pattern, content):
                    return True
            except (IOError, UnicodeDecodeError):
                continue
        
        return False
    
    def _discover_test_files(self) -> List[Path]:
        """
        Discover all test files in the test directory.
        
        Uses caching to avoid repeated filesystem scans.
        
        Returns:
            List of Path objects for discovered test files
        """
        if self._test_files_cache is not None:
            return self._test_files_cache
        
        test_files = []
        
        if self.test_directory.exists() and self.test_directory.is_dir():
            # Find all test files (test_*.py or *_test.py)
            test_files.extend(self.test_directory.glob('test_*.py'))
            test_files.extend(self.test_directory.glob('*_test.py'))
            
            # Also search recursively in subdirectories
            test_files.extend(self.test_directory.rglob('test_*.py'))
            test_files.extend(self.test_directory.rglob('*_test.py'))
            
            # Remove duplicates and sort
            test_files = sorted(set(test_files))
        
        self._test_files_cache = test_files
        return test_files
    
    def _build_invariant_mapping_cache(self):
        """
        Build cache of invariant-to-test mappings by scanning all test files.
        
        Scans test files for references to invariant IDs in:
        - Docstrings
        - Comments
        - Decorator arguments
        
        Populates self._invariant_mapping_cache with mapping from invariant IDs to test references.
        """
        mapping: Dict[str, List[str]] = {}
        
        test_files = self._discover_test_files()
        
        # Pattern to match invariant IDs (INV-01, INV-02, etc.)
        invariant_pattern = re.compile(r'\b(INV-\d+)\b')
        
        for test_file in test_files:
            try:
                content = test_file.read_text(encoding='utf-8')
                
                # Find all test functions/methods in the file
                test_functions = self._extract_test_functions(content)
                
                for test_func in test_functions:
                    # Search for invariant references in function context
                    func_content = self._extract_function_context(content, test_func)
                    
                    # Find all invariant IDs mentioned in this function
                    invariants = invariant_pattern.findall(func_content)
                    
                    for invariant_id in set(invariants):
                        # Create pytest-style reference
                        test_ref = f"{test_file.relative_to(self.project_root)}::{test_func}"
                        
                        if invariant_id not in mapping:
                            mapping[invariant_id] = []
                        
                        mapping[invariant_id].append(str(test_ref))
            
            except (IOError, UnicodeDecodeError):
                continue
        
        self._invariant_mapping_cache = mapping
    
    def _extract_test_functions(self, content: str) -> List[str]:
        """
        Extract test function names from file content.
        
        Args:
            content: File content as string
            
        Returns:
            List of test function names
        """
        test_functions = []
        
        # Match function definitions starting with 'test_'
        function_pattern = re.compile(r'def\s+(test_\w+)\s*\(')
        
        for match in function_pattern.finditer(content):
            test_functions.append(match.group(1))
        
        return test_functions
    
    def _extract_function_context(self, content: str, function_name: str) -> str:
        """
        Extract the content of a specific function including its docstring.
        
        Args:
            content: File content as string
            function_name: Function name to extract
            
        Returns:
            Function content including docstring and body (or empty string if not found)
        """
        # Find function definition
        function_pattern = rf'def\s+{re.escape(function_name)}\s*\([^)]*\):'
        match = re.search(function_pattern, content)
        
        if not match:
            return ""
        
        # Extract content starting from function definition
        start_pos = match.start()
        
        # Simple heuristic: extract next 500 characters (covers docstring and some body)
        end_pos = min(start_pos + 500, len(content))
        
        return content[start_pos:end_pos]
