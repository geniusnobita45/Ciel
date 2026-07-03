"""
Unit tests for FileSystemScanner infrastructure service.

Tests file existence checking, pattern-based discovery, directory traversal,
and cross-platform path resolution.

Validates: Requirements 1.4, 1.5, 5.1
"""

import os
import tempfile
import pytest
from pathlib import Path
from audit.infrastructure.file_scanner import FileSystemScanner


class TestFileSystemScanner:
    """Test suite for FileSystemScanner functionality."""
    
    @pytest.fixture
    def temp_structure(self, tmp_path):
        """
        Create a temporary directory structure for testing.
        
        Structure:
        tmp_path/
        ├── file1.py
        ├── file2.txt
        ├── test_file.py
        ├── subdir/
        │   ├── nested_file.py
        │   └── data.json
        └── empty_dir/
        """
        # Create files in root
        (tmp_path / "file1.py").write_text("# Python file")
        (tmp_path / "file2.txt").write_text("Text file")
        (tmp_path / "test_file.py").write_text("# Test file")
        
        # Create subdirectory with files
        subdir = tmp_path / "subdir"
        subdir.mkdir()
        (subdir / "nested_file.py").write_text("# Nested Python file")
        (subdir / "data.json").write_text('{"key": "value"}')
        
        # Create empty directory
        (tmp_path / "empty_dir").mkdir()
        
        return tmp_path
    
    def test_file_exists_with_existing_file(self, temp_structure):
        """Test file_exists returns True for existing files."""
        scanner = FileSystemScanner(str(temp_structure))
        
        assert scanner.file_exists("file1.py") is True
        assert scanner.file_exists("file2.txt") is True
        assert scanner.file_exists("subdir/nested_file.py") is True
    
    def test_file_exists_with_nonexistent_file(self, temp_structure):
        """Test file_exists returns False for nonexistent files."""
        scanner = FileSystemScanner(str(temp_structure))
        
        assert scanner.file_exists("nonexistent.py") is False
        assert scanner.file_exists("subdir/missing.txt") is False
    
    def test_file_exists_with_directory(self, temp_structure):
        """Test file_exists returns False for directories (not files)."""
        scanner = FileSystemScanner(str(temp_structure))
        
        # Directories should return False (we want files only)
        assert scanner.file_exists("subdir") is False
        assert scanner.file_exists("empty_dir") is False
    
    def test_file_exists_with_absolute_path(self, temp_structure):
        """Test file_exists works with absolute paths."""
        scanner = FileSystemScanner(str(temp_structure))
        
        absolute_path = str(temp_structure / "file1.py")
        assert scanner.file_exists(absolute_path) is True
    
    def test_file_exists_with_invalid_path(self, temp_structure):
        """Test file_exists handles invalid paths gracefully."""
        scanner = FileSystemScanner(str(temp_structure))
        
        # Test various invalid path scenarios
        assert scanner.file_exists("") is False
        assert scanner.file_exists("\0invalid") is False
    
    def test_file_exists_is_deterministic(self, temp_structure):
        """
        Test file_exists produces consistent results across multiple calls.
        
        Validates: Requirement 1.4 (deterministic file existence checking)
        """
        scanner = FileSystemScanner(str(temp_structure))
        
        # Call multiple times with same path
        results = [scanner.file_exists("file1.py") for _ in range(5)]
        
        # All results should be identical
        assert all(result is True for result in results)
        
        # Same test for nonexistent file
        results = [scanner.file_exists("missing.py") for _ in range(5)]
        assert all(result is False for result in results)
    
    def test_find_files_matching_simple_wildcard(self, temp_structure):
        """Test pattern matching with simple wildcards."""
        scanner = FileSystemScanner(str(temp_structure))
        
        # Find all .py files in root (non-recursive)
        python_files = scanner.find_files_matching("*.py")
        
        # Should find file1.py and test_file.py (not nested_file.py)
        assert len(python_files) == 2
        assert any("file1.py" in f for f in python_files)
        assert any("test_file.py" in f for f in python_files)
    
    def test_find_files_matching_recursive_pattern(self, temp_structure):
        """Test pattern matching with recursive glob."""
        scanner = FileSystemScanner(str(temp_structure))
        
        # Find all .py files recursively
        python_files = scanner.find_files_matching("**/*.py")
        
        # Should find all 3 Python files
        assert len(python_files) == 3
        assert any("file1.py" in f for f in python_files)
        assert any("test_file.py" in f for f in python_files)
        assert any("nested_file.py" in f for f in python_files)
    
    def test_find_files_matching_specific_prefix(self, temp_structure):
        """Test pattern matching with specific prefix."""
        scanner = FileSystemScanner(str(temp_structure))
        
        # Find files starting with "test_"
        test_files = scanner.find_files_matching("test_*.py")
        
        assert len(test_files) == 1
        assert "test_file.py" in test_files[0]
    
    def test_find_files_matching_no_matches(self, temp_structure):
        """Test pattern matching returns empty list when no matches."""
        scanner = FileSystemScanner(str(temp_structure))
        
        # Pattern that won't match anything
        result = scanner.find_files_matching("*.cpp")
        
        assert result == []
    
    def test_find_files_matching_custom_root(self, temp_structure):
        """Test pattern matching with custom root directory."""
        scanner = FileSystemScanner(str(temp_structure))
        
        # Search only in subdir
        subdir_path = str(temp_structure / "subdir")
        files = scanner.find_files_matching("*.py", root_dir=subdir_path)
        
        assert len(files) == 1
        assert "nested_file.py" in files[0]
    
    def test_find_files_matching_nonexistent_root(self, temp_structure):
        """Test pattern matching with nonexistent root returns empty list."""
        scanner = FileSystemScanner(str(temp_structure))
        
        result = scanner.find_files_matching("*.py", root_dir="nonexistent_dir")
        
        assert result == []
    
    def test_find_files_matching_is_deterministic(self, temp_structure):
        """
        Test find_files_matching returns consistent sorted results.
        
        Validates: Requirement 1.5 (deterministic pattern-based discovery)
        """
        scanner = FileSystemScanner(str(temp_structure))
        
        # Call multiple times
        results = [scanner.find_files_matching("**/*.py") for _ in range(3)]
        
        # All results should be identical
        assert results[0] == results[1] == results[2]
        
        # Results should be sorted
        assert results[0] == sorted(results[0])
    
    def test_scan_directory_non_recursive(self, temp_structure):
        """Test non-recursive directory scanning."""
        scanner = FileSystemScanner(str(temp_structure))
        
        files = scanner.scan_directory(str(temp_structure), recursive=False)
        
        # Should find 3 files in root: file1.py, file2.txt, test_file.py
        assert len(files) == 3
        assert any("file1.py" in f for f in files)
        assert any("file2.txt" in f for f in files)
        assert any("test_file.py" in f for f in files)
        
        # Should NOT include nested files
        assert not any("nested_file.py" in f for f in files)
    
    def test_scan_directory_recursive(self, temp_structure):
        """
        Test recursive directory scanning.
        
        Validates: Requirement 5.1 (connector discovery through directory scanning)
        """
        scanner = FileSystemScanner(str(temp_structure))
        
        files = scanner.scan_directory(str(temp_structure), recursive=True)
        
        # Should find all 5 files (3 in root + 2 in subdir)
        assert len(files) == 5
        assert any("file1.py" in f for f in files)
        assert any("file2.txt" in f for f in files)
        assert any("test_file.py" in f for f in files)
        assert any("nested_file.py" in f for f in files)
        assert any("data.json" in f for f in files)
    
    def test_scan_directory_empty(self, temp_structure):
        """Test scanning an empty directory returns empty list."""
        scanner = FileSystemScanner(str(temp_structure))
        
        empty_dir = str(temp_structure / "empty_dir")
        files = scanner.scan_directory(empty_dir, recursive=False)
        
        assert files == []
    
    def test_scan_directory_nonexistent(self, temp_structure):
        """Test scanning nonexistent directory returns empty list."""
        scanner = FileSystemScanner(str(temp_structure))
        
        files = scanner.scan_directory("nonexistent_directory", recursive=False)
        
        assert files == []
    
    def test_scan_directory_returns_sorted_results(self, temp_structure):
        """Test scan_directory returns deterministic sorted results."""
        scanner = FileSystemScanner(str(temp_structure))
        
        # Call multiple times
        results = [scanner.scan_directory(str(temp_structure), recursive=True) for _ in range(3)]
        
        # All results should be identical and sorted
        assert results[0] == results[1] == results[2]
        assert results[0] == sorted(results[0])
    
    def test_resolve_path_relative_to_absolute(self, temp_structure):
        """Test path resolution converts relative to absolute paths."""
        scanner = FileSystemScanner(str(temp_structure))
        
        resolved = scanner.resolve_path("file1.py")
        
        # Should be absolute path
        assert Path(resolved).is_absolute()
        assert "file1.py" in resolved
    
    def test_resolve_path_absolute_unchanged(self, temp_structure):
        """Test path resolution preserves absolute paths."""
        scanner = FileSystemScanner(str(temp_structure))
        
        absolute_path = str(temp_structure / "file1.py")
        resolved = scanner.resolve_path(absolute_path)
        
        # Should still be the same absolute path (normalized)
        assert Path(resolved).is_absolute()
        assert Path(resolved) == Path(absolute_path)
    
    def test_cross_platform_path_handling(self, temp_structure):
        """Test cross-platform path handling (Windows/Unix separators)."""
        scanner = FileSystemScanner(str(temp_structure))
        
        # Test with forward slashes (Unix-style)
        unix_style = "subdir/nested_file.py"
        assert scanner.file_exists(unix_style) is True
        
        # Test with backslashes (Windows-style) - Path handles conversion
        windows_style = "subdir\\nested_file.py"
        assert scanner.file_exists(windows_style) is True
    
    def test_scanner_initialization_with_custom_root(self, temp_structure):
        """Test FileSystemScanner initialization with custom root path."""
        subdir = temp_structure / "subdir"
        scanner = FileSystemScanner(str(subdir))
        
        # Should resolve relative paths from subdir
        assert scanner.root_path == Path(subdir)
        assert scanner.file_exists("nested_file.py") is True
    
    def test_scanner_initialization_without_root(self):
        """Test FileSystemScanner initialization defaults to current directory."""
        scanner = FileSystemScanner()
        
        # Should default to current working directory
        assert scanner.root_path == Path.cwd()
    
    def test_find_files_matching_excludes_directories(self, temp_structure):
        """Test that find_files_matching only returns files, not directories."""
        scanner = FileSystemScanner(str(temp_structure))
        
        # Pattern that could match directories
        results = scanner.find_files_matching("*")
        
        # Should only contain files, not directories
        for result in results:
            assert Path(result).is_file()
            assert not Path(result).is_dir()
    
    def test_scan_directory_with_relative_path(self, temp_structure):
        """Test scan_directory works with relative paths."""
        scanner = FileSystemScanner(str(temp_structure))
        
        # Use relative path to subdir
        files = scanner.scan_directory("subdir", recursive=False)
        
        assert len(files) == 2
        assert any("nested_file.py" in f for f in files)
        assert any("data.json" in f for f in files)


class TestFileSystemScannerEdgeCases:
    """Test edge cases and error handling for FileSystemScanner."""
    
    def test_file_exists_with_symlink(self, tmp_path):
        """Test file_exists handles symbolic links correctly."""
        # Create a file and a symlink to it
        real_file = tmp_path / "real_file.txt"
        real_file.write_text("content")
        
        symlink = tmp_path / "link_to_file.txt"
        try:
            symlink.symlink_to(real_file)
            
            scanner = FileSystemScanner(str(tmp_path))
            
            # Should return True for symlink pointing to existing file
            assert scanner.file_exists("link_to_file.txt") is True
        except OSError:
            # Skip test if symlinks not supported (Windows without admin)
            pytest.skip("Symlinks not supported on this system")
    
    def test_file_exists_with_special_characters(self, tmp_path):
        """Test file_exists handles filenames with special characters."""
        # Create file with special characters in name
        special_file = tmp_path / "file-with_special.chars.txt"
        special_file.write_text("content")
        
        scanner = FileSystemScanner(str(tmp_path))
        
        assert scanner.file_exists("file-with_special.chars.txt") is True
    
    def test_scan_directory_ignores_hidden_files(self, tmp_path):
        """Test that scan_directory includes hidden files (starting with .)."""
        # Create regular and hidden files
        (tmp_path / "regular.txt").write_text("content")
        (tmp_path / ".hidden").write_text("hidden content")
        
        scanner = FileSystemScanner(str(tmp_path))
        files = scanner.scan_directory(str(tmp_path), recursive=False)
        
        # Both files should be found (scanner doesn't filter hidden files)
        assert len(files) == 2
