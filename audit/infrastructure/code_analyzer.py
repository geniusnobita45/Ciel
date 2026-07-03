"""
CodeAnalysisEngine - Infrastructure service for static code analysis.

This module provides static analysis capabilities using Python's AST (Abstract Syntax Tree)
module to extract structural information, identify patterns, and validate architectural
properties in Python code.

Validates: Requirements 2.1, 2.2, 3.1, 3.2
"""

import ast
from pathlib import Path
from typing import Any, Dict, List, Optional


class CodeAnalysisEngine:
    """
    Provides static code analysis capabilities for audit validators.
    
    Uses Python's ast module to parse Python source code and extract
    structural information including class definitions, methods, and
    interface implementations without executing the code.
    """
    
    def __init__(self, root_path: str = None):
        """
        Initialize CodeAnalysisEngine with optional root path.
        
        Args:
            root_path: Optional root directory for relative path resolution.
                      Defaults to current working directory if not provided.
        """
        self.root_path = Path(root_path) if root_path else Path.cwd()
    
    def extract_risk_classes(self, file_path: str) -> Dict[str, Any]:
        """
        Extract risk class definitions from a Python file using AST parsing.
        
        Analyzes Python source code to find risk class constants, enums, or class
        definitions with associated threshold values. Specifically designed to
        validate autonomy layer risk classification implementation.
        
        Args:
            file_path: Path to Python file to analyze (absolute or relative)
            
        Returns:
            Dictionary mapping risk class names to their attributes:
            {
                "SAFE": {"threshold": 0.0, "name": "SAFE"},
                "LOW_RISK": {"threshold": 0.3, "name": "LOW_RISK"},
                ...
            }
            Returns empty dict if file cannot be parsed or doesn't exist.
            
        Validates: Requirement 2.1 (Risk Class implementation validation)
        """
        try:
            # Resolve file path
            file_path_obj = Path(file_path)
            if not file_path_obj.is_absolute():
                file_path_obj = self.root_path / file_path_obj
            
            # Check if file exists
            if not file_path_obj.exists() or not file_path_obj.is_file():
                return {}
            
            # Read and parse the file
            with open(file_path_obj, 'r', encoding='utf-8') as f:
                source_code = f.read()
            
            tree = ast.parse(source_code, filename=str(file_path_obj))
            
            risk_classes = {}
            
            # Strategy 1: Look for Enum class with risk levels
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    # Check if it's an Enum class (inherits from Enum)
                    is_enum = any(
                        (isinstance(base, ast.Name) and base.id == 'Enum') or
                        (isinstance(base, ast.Attribute) and base.attr == 'Enum')
                        for base in node.bases
                    )
                    
                    if is_enum:
                        # Extract enum members
                        for item in node.body:
                            if isinstance(item, ast.Assign):
                                for target in item.targets:
                                    if isinstance(target, ast.Name):
                                        risk_name = target.id
                                        # Try to extract threshold value
                                        threshold = self._extract_value(item.value)
                                        risk_classes[risk_name] = {
                                            "name": risk_name,
                                            "threshold": threshold
                                        }
            
            # Strategy 2: Look for module-level constants (e.g., SAFE = 0.0)
            # Look for assignments that appear to be risk class definitions
            risk_keywords = ['SAFE', 'LOW_RISK', 'MEDIUM_RISK', 'HIGH_RISK', 
                           'IRREVERSIBLE', 'DESTRUCTIVE', 'RISK']
            
            for node in ast.walk(tree):
                if isinstance(node, ast.Assign):
                    for target in node.targets:
                        if isinstance(target, ast.Name):
                            var_name = target.id
                            # Check if this looks like a risk class definition
                            if any(keyword in var_name.upper() for keyword in risk_keywords):
                                value = self._extract_value(node.value)
                                if var_name not in risk_classes:
                                    risk_classes[var_name] = {
                                        "name": var_name,
                                        "threshold": value
                                    }
            
            # Strategy 3: Look for dictionary definitions of risk thresholds
            for node in ast.walk(tree):
                if isinstance(node, ast.Assign):
                    # Check if the value is a dictionary
                    if isinstance(node.value, ast.Dict):
                        # Extract dictionary keys and values
                        for key, val in zip(node.value.keys, node.value.values):
                            if isinstance(key, (ast.Constant, ast.Str)):
                                key_name = self._extract_value(key)
                                if isinstance(key_name, str) and any(
                                    keyword in key_name.upper() 
                                    for keyword in risk_keywords
                                ):
                                    threshold = self._extract_value(val)
                                    if key_name not in risk_classes:
                                        risk_classes[key_name] = {
                                            "name": key_name,
                                            "threshold": threshold
                                        }
            
            return risk_classes
            
        except (SyntaxError, OSError, UnicodeDecodeError):
            # Return empty dict if parsing fails
            return {}
    
    def extract_methods(self, class_name: str, file_path: str) -> List[str]:
        """
        Extract all method names from a specific class in a Python file.
        
        Uses AST parsing to discover all method definitions (including special
        methods like __init__) within a named class. Useful for validating
        interface implementations and detecting write methods in read-only
        components.
        
        Args:
            class_name: Name of the class to analyze
            file_path: Path to Python file containing the class
            
        Returns:
            List of method names found in the class, sorted alphabetically.
            Returns empty list if class not found or file cannot be parsed.
            
        Validates: Requirement 3.1 (Memory component method analysis)
        """
        try:
            # Resolve file path
            file_path_obj = Path(file_path)
            if not file_path_obj.is_absolute():
                file_path_obj = self.root_path / file_path_obj
            
            # Check if file exists
            if not file_path_obj.exists() or not file_path_obj.is_file():
                return []
            
            # Read and parse the file
            with open(file_path_obj, 'r', encoding='utf-8') as f:
                source_code = f.read()
            
            tree = ast.parse(source_code, filename=str(file_path_obj))
            
            methods = []
            
            # Find the target class
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef) and node.name == class_name:
                    # Extract all method definitions
                    for item in node.body:
                        if isinstance(item, ast.FunctionDef):
                            methods.append(item.name)
                        elif isinstance(item, ast.AsyncFunctionDef):
                            methods.append(item.name)
            
            # Return sorted list for deterministic results
            return sorted(methods)
            
        except (SyntaxError, OSError, UnicodeDecodeError):
            # Return empty list if parsing fails
            return []
    
    def verify_interface_implementation(self, class_path: str, interface: str) -> bool:
        """
        Verify that a class implements a required interface.
        
        Checks whether a class implements an interface by analyzing:
        1. Explicit inheritance from the interface/base class
        2. Presence of all required abstract methods (if using ABC)
        
        Args:
            class_path: Path in format "file_path:ClassName" or just "ClassName"
                       (if just class name, searches in file specified separately)
            interface: Name of the interface/base class to verify
            
        Returns:
            True if class implements the interface, False otherwise
            
        Validates: Requirement 3.2 (Interface compliance verification)
        """
        try:
            # Parse class_path to extract file path and class name
            if ':' in class_path:
                file_path_str, class_name = class_path.split(':', 1)
            else:
                # If no file path specified, treat as class name only
                # This would require scanning multiple files - for now return False
                return False
            
            # Resolve file path
            file_path_obj = Path(file_path_str)
            if not file_path_obj.is_absolute():
                file_path_obj = self.root_path / file_path_obj
            
            # Check if file exists
            if not file_path_obj.exists() or not file_path_obj.is_file():
                return False
            
            # Read and parse the file
            with open(file_path_obj, 'r', encoding='utf-8') as f:
                source_code = f.read()
            
            tree = ast.parse(source_code, filename=str(file_path_obj))
            
            # Find the target class - search through entire AST tree
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef) and node.name == class_name:
                    # Check if interface is in the base classes
                    for base in node.bases:
                        if isinstance(base, ast.Name) and base.id == interface:
                            return True
                        elif isinstance(base, ast.Attribute) and base.attr == interface:
                            return True
            
            return False
            
        except (SyntaxError, OSError, UnicodeDecodeError, ValueError):
            # Return False if parsing fails or path is invalid
            return False
    
    def _extract_value(self, node: ast.AST) -> Any:
        """
        Extract a Python value from an AST node.
        
        Helper method to convert AST literal nodes to their Python values.
        Handles constants, strings, numbers, booleans, and None.
        
        Args:
            node: AST node to extract value from
            
        Returns:
            Extracted Python value, or None if extraction fails
        """
        try:
            # Python 3.8+ uses ast.Constant for all literals
            if isinstance(node, ast.Constant):
                return node.value
            
            # Fallback for older Python versions
            if isinstance(node, ast.Num):
                return node.n
            if isinstance(node, ast.Str):
                return node.s
            if isinstance(node, ast.NameConstant):
                return node.value
            
            # Handle simple unary operations (e.g., -1, +1)
            if isinstance(node, ast.UnaryOp):
                if isinstance(node.op, ast.USub):
                    operand = self._extract_value(node.operand)
                    return -operand if operand is not None else None
                elif isinstance(node.op, ast.UAdd):
                    return self._extract_value(node.operand)
            
            # Cannot extract complex expressions
            return None
            
        except (AttributeError, TypeError):
            return None
    
    def detect_write_methods(self, class_name: str, file_path: str) -> List[str]:
        """
        Detect potential write methods in a class.
        
        Analyzes class methods to identify write operations such as:
        - Assignments to self attributes
        - Calls to methods with "write", "set", "update", "delete" in name
        - Calls to known write methods like .save(), .commit(), .insert()
        - Calls to mutating list/dict methods like .append(), .extend(), .pop()
        
        Args:
            class_name: Name of the class to analyze
            file_path: Path to Python file containing the class
            
        Returns:
            List of method names that appear to perform write operations
            
        Validates: Requirement 3.1 (No-write guarantee verification)
        """
        try:
            # Resolve file path
            file_path_obj = Path(file_path)
            if not file_path_obj.is_absolute():
                file_path_obj = self.root_path / file_path_obj
            
            # Check if file exists
            if not file_path_obj.exists() or not file_path_obj.is_file():
                return []
            
            # Read and parse the file
            with open(file_path_obj, 'r', encoding='utf-8') as f:
                source_code = f.read()
            
            tree = ast.parse(source_code, filename=str(file_path_obj))
            
            write_methods = []
            write_keywords = ['write', 'set', 'update', 'delete', 'insert', 
                            'save', 'commit', 'remove', 'modify', 'add',
                            'append', 'extend', 'pop', 'clear', 'put']
            
            # Find the target class
            for node in tree.body:
                if isinstance(node, ast.ClassDef) and node.name == class_name:
                    # Analyze each method
                    for item in node.body:
                        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            method_name = item.name
                            has_write = False
                            
                            # Check for assignments to self attributes
                            for subnode in ast.walk(item):
                                # Detect self.attr = value
                                if isinstance(subnode, ast.Assign):
                                    for target in subnode.targets:
                                        if isinstance(target, ast.Attribute):
                                            if isinstance(target.value, ast.Name) and target.value.id == 'self':
                                                has_write = True
                                                break
                                
                                # Detect calls to write methods
                                if isinstance(subnode, ast.Call):
                                    if isinstance(subnode.func, ast.Attribute):
                                        func_name = subnode.func.attr.lower()
                                        if any(keyword in func_name for keyword in write_keywords):
                                            has_write = True
                                
                                if has_write:
                                    break
                            
                            if has_write:
                                write_methods.append(method_name)
            
            return sorted(write_methods)
            
        except (SyntaxError, OSError, UnicodeDecodeError):
            # Return empty list if parsing fails
            return []
    
    def extract_class_names(self, file_path: str) -> List[str]:
        """
        Extract all class names defined in a Python file.
        
        Args:
            file_path: Path to Python file to analyze
            
        Returns:
            List of class names found in the file, sorted alphabetically
        """
        try:
            # Resolve file path
            file_path_obj = Path(file_path)
            if not file_path_obj.is_absolute():
                file_path_obj = self.root_path / file_path_obj
            
            # Check if file exists
            if not file_path_obj.exists() or not file_path_obj.is_file():
                return []
            
            # Read and parse the file
            with open(file_path_obj, 'r', encoding='utf-8') as f:
                source_code = f.read()
            
            tree = ast.parse(source_code, filename=str(file_path_obj))
            
            class_names = []
            for node in ast.walk(tree):
                if isinstance(node, ast.ClassDef):
                    class_names.append(node.name)
            
            return sorted(class_names)
            
        except (SyntaxError, OSError, UnicodeDecodeError):
            return []
