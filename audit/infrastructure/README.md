# Audit Infrastructure Services

This directory contains infrastructure services used by audit validators to perform file system operations, code analysis, test coverage measurement, and evidence collection.

## FileSystemScanner

The `FileSystemScanner` class provides cross-platform file discovery and validation capabilities.

### Features

- **File existence checking**: Verify enforcement files exist in the codebase
- **Pattern-based discovery**: Find files matching glob patterns (e.g., `**/*.py`)
- **Directory traversal**: Scan directories with optional recursion
- **Cross-platform support**: Handles Windows and Unix path separators automatically
- **Deterministic results**: Always returns sorted results for reproducibility

### Usage Examples

```python
from audit.infrastructure import FileSystemScanner

# Initialize scanner with project root
scanner = FileSystemScanner("/path/to/project")

# Check if a file exists
exists = scanner.file_exists("architecture/enforcement.py")

# Find all Python files in a directory
python_files = scanner.find_files_matching("autonomy/*.py")

# Find all test files recursively
test_files = scanner.find_files_matching("**/test_*.py")

# Scan directory non-recursively
files = scanner.scan_directory("connectors", recursive=False)

# Scan directory recursively (for connector discovery)
all_files = scanner.scan_directory("connectors", recursive=True)
```

### Requirements Validated

- **Requirement 1.4**: Enforcement file existence verification
- **Requirement 1.5**: Pattern-based file discovery for test case validation
- **Requirement 5.1**: Connector discovery through directory scanning

## Future Infrastructure Services

The following services will be added in subsequent tasks:

- **CodeAnalysisEngine**: Static code analysis using Python AST
- **TestCoverageAnalyzer**: Test coverage measurement and validation
- **EvidenceCollector**: Audit evidence gathering and organization
