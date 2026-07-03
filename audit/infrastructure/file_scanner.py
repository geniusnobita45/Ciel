"""
FileSystemScanner - Infrastructure service for file discovery and validation.

This module provides cross-platform file system operations for the audit system,
including file existence checking, pattern-based file discovery, and directory traversal.

Validates: Requirements 1.4, 1.5, 5.1
"""

import os
import glob
from pathlib import Path
from typing import List


class FileSystemScanner:
    """
    Provides file discovery and validation capabilities for audit validators.
    
    Handles cross-platform path resolution (Windows/Unix) and supports multiple
    file discovery patterns for enforcement file validation.
    """
    
    def __init__(self, root_path: str = None):
        """
        Initialize FileSystemScanner with optional root path.
        
        Args:
            root_path: Optional root directory for relative path resolution.
                      Defaults to current working directory if not provided.
        """
        self.root_path = Path(root_path) if root_path else Path.cwd()
    
    def file_exists(self, path: str) -> bool:
        """
        Check if a file exists at the specified path.
        
        Handles both absolute and relative paths with cross-platform compatibility.
        Resolves paths relative to the scanner's root_path if not absolute.
        
        Args:
            path: File path to check (absolute or relative)
            
        Returns:
            True if file exists, False otherwise
            
        Validates: Requirement 1.4 (enforcement file existence verification)
        """
        try:
            # Convert to Path object for cross-platform handling
            file_path = Path(path)
            
            # If path is not absolute, resolve relative to root_path
            if not file_path.is_absolute():
                file_path = self.root_path / file_path
            
            # Check if path exists and is a file (not a directory)
            return file_path.exists() and file_path.is_file()
        except (OSError, ValueError):
            # Handle invalid paths or permission errors
            return False
    
    def find_files_matching(self, pattern: str, root_dir: str = None) -> List[str]:
        """
        Find all files matching the specified glob pattern.
        
        Supports standard glob patterns including:
        - Wildcards: *.py, test_*.py
        - Recursive: **/*.py (all Python files in subdirectories)
        - Character classes: [abc].py
        
        Args:
            pattern: Glob pattern for file matching (e.g., "**/*.py", "test_*.py")
            root_dir: Directory to search from (defaults to scanner's root_path)
            
        Returns:
            List of absolute file paths matching the pattern, sorted for determinism
            
        Validates: Requirement 1.5 (pattern-based file discovery)
        """
        try:
            # Determine search root
            search_root = Path(root_dir) if root_dir else self.root_path
            
            # Ensure search root is absolute
            if not search_root.is_absolute():
                search_root = self.root_path / search_root
            
            # Check if search root exists and is a directory
            if not search_root.exists() or not search_root.is_dir():
                return []
            
            # Use pathlib.glob for cross-platform pattern matching
            matched_files = []
            for matched_path in search_root.glob(pattern):
                # Only include files, not directories
                if matched_path.is_file():
                    matched_files.append(str(matched_path.resolve()))
            
            # Sort for deterministic results
            return sorted(matched_files)
        except (OSError, ValueError):
            # Handle invalid patterns or permission errors
            return []
    
    def scan_directory(self, path: str, recursive: bool = False) -> List[str]:
        """
        Scan a directory and return all file paths.
        
        Performs directory traversal with optional recursion, returning all
        discovered file paths. Filters out directories, returning only files.
        
        Args:
            path: Directory path to scan (absolute or relative)
            recursive: If True, recursively scan all subdirectories
            
        Returns:
            List of absolute file paths found in the directory, sorted for determinism
            
        Validates: Requirement 5.1 (connector discovery through directory scanning)
        """
        try:
            # Convert to Path object for cross-platform handling
            dir_path = Path(path)
            
            # If path is not absolute, resolve relative to root_path
            if not dir_path.is_absolute():
                dir_path = self.root_path / dir_path
            
            # Check if directory exists and is actually a directory
            if not dir_path.exists() or not dir_path.is_dir():
                return []
            
            discovered_files = []
            
            if recursive:
                # Recursive scan using rglob (recursive glob)
                for file_path in dir_path.rglob('*'):
                    if file_path.is_file():
                        discovered_files.append(str(file_path.resolve()))
            else:
                # Non-recursive scan using iterdir
                for item in dir_path.iterdir():
                    if item.is_file():
                        discovered_files.append(str(item.resolve()))
            
            # Sort for deterministic results
            return sorted(discovered_files)
        except (OSError, PermissionError):
            # Handle permission errors or invalid paths
            return []
    
    def resolve_path(self, path: str) -> str:
        """
        Resolve a path to its absolute, normalized form.
        
        Handles cross-platform path resolution, converting relative paths
        to absolute paths and normalizing separators.
        
        Args:
            path: File or directory path to resolve
            
        Returns:
            Absolute, normalized path string
        """
        try:
            path_obj = Path(path)
            
            # If path is not absolute, resolve relative to root_path
            if not path_obj.is_absolute():
                path_obj = self.root_path / path_obj
            
            # Resolve to absolute path and normalize
            return str(path_obj.resolve())
        except (OSError, ValueError):
            # Return original path if resolution fails
            return path
