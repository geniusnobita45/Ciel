"""
Ciel — Execution Context Builders

Translates execution outputs into the structured context
required by the Memory Write Gate.

Two paths:
- SingleStepExecutionContext: [C2] Synthetic trace from ExecutionResult
- MultiStepExecutionContext: Full trace from StateManager

These are the ONLY inputs the Write Gate accepts.
No raw execution data bypasses context construction.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from config.constants import TASK_STATUS_TO_EXECUTION_STATUS


# ── Synthetic Transition (Single-Step) ───────────────────────

@dataclass(frozen=True)
class SyntheticTransition:
    """A single trace entry for single-step executions.

    [C2] Single-step commands bypass the StateManager entirely,
    so no StateTransition records exist. This synthetic trace
    provides minimum viable evidence for the Write Gate.
    """

    task_id: str
    from_status: str   # always "pending"
    to_status: str     # normalized terminal status
    timestamp: datetime
    reason: str


# ── Single-Step Execution Context ────────────────────────────

@dataclass
class SingleStepExecutionContext:
    """[C2] Synthetic execution context for single-step commands.

    Constructed from the CommandRequest + ExecutionResult, since
    the single-step path calls executor.execute() directly and
    produces no StateManager or StateTransition records.

    Confidence impact: single-step records receive 0.9 (not 1.0)
    because there is no independent StateManager verification.
    """

    request_id: str
    original_command: str
    is_multi_step: bool = field(default=False, init=False)
    trace_source: str = field(
        default="single_step_synthetic", init=False,
    )

    # Populated by from_execution()
    task_id: str = ""
    intent: str = ""
    agent: str = ""
    skill: str = ""
    final_status: str = ""
    execution_summary: str = ""
    structured_outcome: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    error_code: str | None = None
    duration_ms: int = 0
    transitions: list[SyntheticTransition] = field(default_factory=list)
    executed_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc),
    )

    @classmethod
    def from_execution(
        cls,
        request_id: str,
        original_command: str,
        task_id: str,
        intent: str,
        agent: str,
        skill: str,
        status: str,
        message: str,
        data: dict[str, Any],
        error: str | None,
        error_code: str | None,
        duration_ms: int,
    ) -> SingleStepExecutionContext:
        """Build context from raw execution outputs.

        Normalizes the status via TASK_STATUS_TO_EXECUTION_STATUS
        to ensure memory never receives un-normalized vocabulary.
        """
        # Normalize status: "error" → "failed", etc.
        normalized_status = TASK_STATUS_TO_EXECUTION_STATUS.get(
            status, status,
        )

        now = datetime.now(timezone.utc)

        ctx = cls(
            request_id=request_id,
            original_command=original_command,
        )
        ctx.task_id = task_id
        ctx.intent = intent
        ctx.agent = agent
        ctx.skill = skill
        ctx.final_status = normalized_status
        ctx.execution_summary = message
        ctx.structured_outcome = data or {}
        ctx.error = error
        ctx.error_code = error_code
        ctx.duration_ms = duration_ms
        ctx.executed_at = now

        # Build synthetic trace: PENDING → final_status
        ctx.transitions = [
            SyntheticTransition(
                task_id=task_id,
                from_status="pending",
                to_status=normalized_status,
                timestamp=now,
                reason=message or "",
            ),
        ]

        return ctx


# ── Multi-Step Execution Context ─────────────────────────────

@dataclass
class MultiStepExecutionContext:
    """Full execution context from StateManager.

    Built from the real StateTransition audit trail,
    task states, and execution results.

    [C3] Includes plan-level aggregate status for PlanContext
    population on every task record.
    """

    request_id: str
    original_command: str
    is_multi_step: bool = field(default=True, init=False)
    trace_source: str = field(
        default="state_manager_full", init=False,
    )

    # Plan-level data [C3]
    plan_status: str = ""          # "success" or "failed"
    total_steps: int = 0
    completed_steps: int = 0

    # Per-task data
    task_results: list[dict[str, Any]] = field(default_factory=list)
    transitions: list[Any] = field(default_factory=list)
    task_states: list[Any] = field(default_factory=list)

    # Payloads for provenance extraction
    task_payloads: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_execution(
        cls,
        request_id: str,
        original_command: str,
        state_manager: Any,
        results: list[dict[str, Any]],
        task_payloads: dict[str, Any],
    ) -> MultiStepExecutionContext:
        """Build context from StateManager + execution results.

        [C3] Computes aggregate plan_status for PlanContext.
        """
        completed = sum(
            1 for r in results if r.get("status") == "success"
        )
        all_success = completed == len(results)

        ctx = cls(
            request_id=request_id,
            original_command=original_command,
        )
        ctx.plan_status = "success" if all_success else "failed"
        ctx.total_steps = len(results)
        ctx.completed_steps = completed
        ctx.task_results = results
        ctx.transitions = state_manager.get_transitions()
        ctx.task_states = state_manager.get_all_tasks()
        ctx.task_payloads = task_payloads

        return ctx
