# api.schemas package
from api.schemas.request import CommandRequest
from api.schemas.response import CommandResponse, ErrorDetail
from api.schemas.task import AgentResult, ExecutionResult, SkillResult, TaskPayload

__all__ = [
    "CommandRequest",
    "CommandResponse",
    "ErrorDetail",
    "AgentResult",
    "ExecutionResult",
    "SkillResult",
    "TaskPayload",
]
