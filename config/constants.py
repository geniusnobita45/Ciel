"""
Ciel — Constants & Enums

Central location for all fixed values, status codes, and enumerations.
"""

from __future__ import annotations

import sys

if sys.version_info >= (3, 11):
    from enum import StrEnum
else:
    from enum import Enum

    class StrEnum(str, Enum):
        """Backport of StrEnum for Python < 3.11."""
        pass


# ── Task / Execution Status ──────────────────────────────────

class TaskStatus(StrEnum):
    """Possible states of a task through the execution pipeline."""
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    ERROR = "error"
    TIMEOUT = "timeout"
    PERMISSION_DENIED = "permission_denied"


# ── Command Source ───────────────────────────────────────────

class CommandSource(StrEnum):
    """Where the command originated from."""
    API = "api"
    VOICE = "voice"  # Future


# ── Error Codes ──────────────────────────────────────────────

class ErrorCode(StrEnum):
    """Standardised error codes across all layers."""
    UNKNOWN_COMMAND = "UNKNOWN_COMMAND"
    INVALID_REQUEST = "INVALID_REQUEST"
    PERMISSION_DENIED = "PERMISSION_DENIED"
    AGENT_NOT_FOUND = "AGENT_NOT_FOUND"
    SKILL_NOT_FOUND = "SKILL_NOT_FOUND"
    SKILL_EXECUTION_ERROR = "SKILL_EXECUTION_ERROR"
    AGENT_EXECUTION_ERROR = "AGENT_EXECUTION_ERROR"
    EXECUTION_TIMEOUT = "EXECUTION_TIMEOUT"
    PLANNING_FAILED = "PLANNING_FAILED"
    ROUTING_FAILED = "ROUTING_FAILED"
    INTERNAL_ERROR = "INTERNAL_ERROR"


# ── Error Code → HTTP Status Mapping ────────────────────────

ERROR_HTTP_STATUS: dict[ErrorCode, int] = {
    ErrorCode.UNKNOWN_COMMAND: 400,
    ErrorCode.INVALID_REQUEST: 422,
    ErrorCode.PERMISSION_DENIED: 403,
    ErrorCode.AGENT_NOT_FOUND: 500,
    ErrorCode.SKILL_NOT_FOUND: 500,
    ErrorCode.SKILL_EXECUTION_ERROR: 500,
    ErrorCode.AGENT_EXECUTION_ERROR: 500,
    ErrorCode.EXECUTION_TIMEOUT: 504,
    ErrorCode.PLANNING_FAILED: 400,
    ErrorCode.ROUTING_FAILED: 500,
    ErrorCode.INTERNAL_ERROR: 500,
}


# ── File Organizer Categories ────────────────────────────────

FILE_CATEGORIES: dict[str, list[str]] = {
    "images": [
        ".jpg", ".jpeg", ".png", ".gif", ".bmp",
        ".svg", ".webp", ".ico", ".tiff",
    ],
    "documents": [
        ".pdf", ".doc", ".docx", ".txt", ".md",
        ".rtf", ".odt", ".xlsx", ".xls", ".csv",
        ".pptx", ".ppt",
    ],
    "videos": [
        ".mp4", ".mkv", ".avi", ".mov", ".wmv",
        ".flv", ".webm",
    ],
    "audio": [
        ".mp3", ".wav", ".flac", ".aac", ".ogg",
        ".wma", ".m4a",
    ],
    "archives": [
        ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2",
    ],
    "code": [
        ".py", ".js", ".ts", ".html", ".css",
        ".java", ".cpp", ".c", ".go", ".rs",
        ".json", ".yaml", ".yml", ".xml", ".toml",
    ],
    "executables": [
        ".exe", ".msi", ".bat", ".cmd", ".ps1",
    ],
}
# Extensions not found in any category → "other"


# ── Safety: Blocked Paths ────────────────────────────────────

BLOCKED_PATHS: list[str] = [
    "C:/Windows",
    "C:/Program Files",
    "C:/Program Files (x86)",
    "C:/ProgramData",
    "C:/$RECYCLE.BIN",
    "C:/System Volume Information",
]

# ── Safety: Blocked Operations ───────────────────────────────

BLOCKED_OPERATIONS: list[str] = [
    "delete_recursive",
    "format_disk",
    "modify_registry",
    "kill_system_process",
]

# ── Idempotency Cache ───────────────────────────────────────

IDEMPOTENCY_CACHE_MAX_SIZE: int = 1000
IDEMPOTENCY_CACHE_TTL_SECONDS: int = 300


# ── Status Vocabulary Unification (Phase 3.1) ───────────────
# Maps TaskStatus (Executor output) → ExecutionStatus (StateManager output).
# Ensures the entire API response speaks ONE status language.
# Used by SequentialExecutor and ParallelExecutor in _build_result_dict.

TASK_STATUS_TO_EXECUTION_STATUS: dict[str, str] = {
    "pending": "pending",
    "running": "running",
    "success": "success",
    "error": "failed",          # TaskStatus.ERROR → ExecutionStatus.FAILED
    "timeout": "timeout",
    "permission_denied": "failed",  # TaskStatus.PERMISSION_DENIED → ExecutionStatus.FAILED
}
