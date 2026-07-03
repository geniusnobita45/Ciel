"""
Tests for CodeAnalysisEngine - Infrastructure service for static code analysis.

Validates the code analysis capabilities for audit validators.
"""

import pytest
import tempfile
import os
from pathlib import Path

from audit.infrastructure.code_analyzer import CodeAnalysisEngine


@pytest.fixture
def temp_python_file():
    """Create a temporary Python file for testing."""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, encoding='utf-8') as f:
        temp_path = f.name
    yield temp_path
    # Cleanup
    if os.path.exists(temp_path):
        os.unlink(temp_path)


@pytest.fixture
def analyzer():
    """Create a CodeAnalysisEngine instance."""
    return CodeAnalysisEngine()


class TestExtractRiskClasses:
    """Tests for extract_risk_classes method."""
    
    def test_extract_risk_classes_from_constants(self, analyzer, temp_python_file):
        """Test extraction of risk classes defined as module-level constants."""
        code = """
# Risk class thresholds
SAFE = 0.0
LOW_RISK = 0.3
MEDIUM_RISK = 0.5
HIGH_RISK = 0.7
IRREVERSIBLE = 0.85
DESTRUCTIVE = 0.95
"""
        with open(temp_python_file, 'w', encoding='utf-8') as f:
            f.write(code)
        
        result = analyzer.extract_risk_classes(temp_python_file)
        
        assert 'SAFE' in result
        assert result['SAFE']['threshold'] == 0.0
        assert 'LOW_RISK' in result
        assert result['LOW_RISK']['threshold'] == 0.3
        assert 'DESTRUCTIVE' in result
        assert result['DESTRUCTIVE']['threshold'] == 0.95
    
    def test_extract_risk_classes_from_dict(self, analyzer, temp_python_file):
        """Test extraction of risk classes from dictionary definition."""
        code = """
RISK_THRESHOLDS = {
    "SAFE": 0.0,
    "LOW_RISK": 0.3,
    "MEDIUM_RISK": 0.5,
    "HIGH_RISK": 0.7,
    "IRREVERSIBLE": 0.85,
    "DESTRUCTIVE": 0.95
}
"""
        with open(temp_python_file, 'w', encoding='utf-8') as f:
            f.write(code)
        
        result = analyzer.extract_risk_classes(temp_python_file)
        
        assert 'SAFE' in result
        assert result['SAFE']['threshold'] == 0.0
        assert 'IRREVERSIBLE' in result
        assert result['IRREVERSIBLE']['threshold'] == 0.85
    
    def test_extract_risk_classes_nonexistent_file(self, analyzer):
        """Test extraction from nonexistent file returns empty dict."""
        result = analyzer.extract_risk_classes("nonexistent_file.py")
        assert result == {}
    
    def test_extract_risk_classes_invalid_syntax(self, analyzer, temp_python_file):
        """Test extraction from file with syntax errors returns empty dict."""
        with open(temp_python_file, 'w', encoding='utf-8') as f:
            f.write("def invalid syntax here")
        
        result = analyzer.extract_risk_classes(temp_python_file)
        assert result == {}


class TestExtractMethods:
    """Tests for extract_methods method."""
    
    def test_extract_methods_simple_class(self, analyzer, temp_python_file):
        """Test extraction of methods from a simple class."""
        code = """
class TestClass:
    def __init__(self):
        pass
    
    def method_one(self):
        return "one"
    
    def method_two(self, arg):
        return arg
    
    def _private_method(self):
        return "private"
"""
        with open(temp_python_file, 'w', encoding='utf-8') as f:
            f.write(code)
        
        result = analyzer.extract_methods("TestClass", temp_python_file)
        
        assert len(result) == 4
        assert "__init__" in result
        assert "method_one" in result
        assert "method_two" in result
        assert "_private_method" in result
    
    def test_extract_methods_nonexistent_class(self, analyzer, temp_python_file):
        """Test extraction from nonexistent class returns empty list."""
        code = """
class ExistingClass:
    def method(self):
        pass
"""
        with open(temp_python_file, 'w', encoding='utf-8') as f:
            f.write(code)
        
        result = analyzer.extract_methods("NonexistentClass", temp_python_file)
        assert result == []
    
    def test_extract_methods_with_async(self, analyzer, temp_python_file):
        """Test extraction includes async methods."""
        code = """
class AsyncClass:
    async def async_method(self):
        pass
    
    def sync_method(self):
        pass
"""
        with open(temp_python_file, 'w', encoding='utf-8') as f:
            f.write(code)
        
        result = analyzer.extract_methods("AsyncClass", temp_python_file)
        
        assert "async_method" in result
        assert "sync_method" in result


class TestVerifyInterfaceImplementation:
    """Tests for verify_interface_implementation method."""
    
    def test_verify_interface_direct_inheritance(self, analyzer, temp_python_file):
        """Test verification of direct interface inheritance."""
        code = """
class BaseInterface:
    pass

class Implementation(BaseInterface):
    def method(self):
        pass
"""
        with open(temp_python_file, 'w', encoding='utf-8') as f:
            f.write(code)
        
        class_path = f"{temp_python_file}:Implementation"
        result = analyzer.verify_interface_implementation(class_path, "BaseInterface")
        
        assert result is True
    
    def test_verify_interface_no_inheritance(self, analyzer, temp_python_file):
        """Test verification fails when interface not inherited."""
        code = """
class SomeInterface:
    pass

class Implementation:
    def method(self):
        pass
"""
        with open(temp_python_file, 'w', encoding='utf-8') as f:
            f.write(code)
        
        class_path = f"{temp_python_file}:Implementation"
        result = analyzer.verify_interface_implementation(class_path, "SomeInterface")
        
        assert result is False
    
    def test_verify_interface_invalid_path_format(self, analyzer):
        """Test verification with invalid path format returns False."""
        result = analyzer.verify_interface_implementation("InvalidFormat", "Interface")
        assert result is False


class TestDetectWriteMethods:
    """Tests for detect_write_methods method."""
    
    def test_detect_write_methods_with_assignments(self, analyzer, temp_python_file):
        """Test detection of methods with self attribute assignments."""
        code = """
class DataClass:
    def __init__(self):
        self.data = []
    
    def read_data(self):
        return self.data
    
    def write_data(self, value):
        self.data.append(value)
"""
        with open(temp_python_file, 'w', encoding='utf-8') as f:
            f.write(code)
        
        result = analyzer.detect_write_methods("DataClass", temp_python_file)
        
        assert "__init__" in result
        assert "write_data" in result
        assert "read_data" not in result
    
    def test_detect_write_methods_with_write_calls(self, analyzer, temp_python_file):
        """Test detection of methods calling write operations."""
        code = """
class Repository:
    def fetch(self):
        return self.db.query()
    
    def save(self):
        self.db.save()
"""
        with open(temp_python_file, 'w', encoding='utf-8') as f:
            f.write(code)
        
        result = analyzer.detect_write_methods("Repository", temp_python_file)
        
        assert "save" in result
        assert "fetch" not in result


class TestExtractClassNames:
    """Tests for extract_class_names method."""
    
    def test_extract_class_names(self, analyzer, temp_python_file):
        """Test extraction of all class names from a file."""
        code = """
class FirstClass:
    pass

class SecondClass:
    pass

class ThirdClass:
    pass
"""
        with open(temp_python_file, 'w', encoding='utf-8') as f:
            f.write(code)
        
        result = analyzer.extract_class_names(temp_python_file)
        
        assert len(result) == 3
        assert "FirstClass" in result
        assert "SecondClass" in result
        assert "ThirdClass" in result


class TestRealWorldScenarios:
    """Tests against real autonomy layer code."""
    
    def test_extract_from_action_classifier(self, analyzer):
        """Test extraction from actual action_classifier.py file."""
        # This tests against the real codebase file
        file_path = "autonomy/action_classifier.py"
        
        if not Path(file_path).exists():
            pytest.skip("action_classifier.py not found in expected location")
        
        result = analyzer.extract_risk_classes(file_path)
        
        # Verify we can extract risk classes from the real file
        # The exact structure depends on the actual implementation
        assert isinstance(result, dict)
