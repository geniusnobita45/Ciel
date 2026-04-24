"""
Ciel — Memory Write Gate

The final barrier between execution reality and permanent system belief.

RULE: It must be easier to reject a true memory than to accept a false one.

This gate validates ALL preconditions before any memory write.
If ANY condition fails → REJECT. No partial writes. No silent fixes.

Phase 4.0.2 compliance:
- [C1] Duplicate rejection via SQLite UNIQUE (DB is authority, not this gate)
- [C2] Single-step synthetic traces accepted
- Write Gate spec: 7 hard reject conditions enforced

This module does NOT implement:
- Contradiction engine (Phase 4.2)
- Confidence system (Phase 4.3)
- Retrieval (Phase 4.4)

It builds memory records from validated execution contexts
and writes them to the store.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from config.constants import TASK_STATUS_TO_EXECUTION_STATUS
from memory.context import (
    MultiStepExecutionContext,
    SingleStepExecutionContext,
    SyntheticTransition,
)
from memory.schemas import (
    ALLOWED_MEMORY_STATUSES,
    MemoryRecord,
    MemoryType,
    PlanContext,
    WriteGateDecision,
    derive_memory_id,
    derive_plan_memory_id,
)
from memory.store import DuplicateMemoryError, MemoryStore
from utils.logger import get_logger

logger = get_logger("memory.write_gate")


# ── Terminal and forbidden sets ──────────────────────────────

_NON_TERMINAL_STATUSES: frozenset[str] = frozenset({
    "running", "retrying", "pending",
})


# ── Confidence Assignment (Phase 4.1 — simple rules) ────────
# Full confidence system comes in Phase 4.3.
# These are initial confidence values based on trace quality.

def _initial_confidence(
    final_status: str,
    trace_source: str,
    plan_context: PlanContext | None,
) -> tuple[float, str]:
    """Compute initial confidence and basis for a memory record.

    Returns (confidence, confidence_basis).
    """
    # Success in failed plan → capped
    if (
        plan_context
        and plan_context.plan_status == "failed"
        and final_status == "success"
    ):
        return 0.6, "success_in_failed_plan"

    # Blocked/skipped → lower confidence (never ran)
    if final_status in ("blocked", "skipped"):
        return 0.5, "blocked_not_executed"

    # Failure/timeout → moderately high (we know it failed)
    if final_status in ("failed", "timeout"):
        return 0.8, "failure_trace_verified"

    # Success with full trace
    if trace_source == "state_manager_full":
        return 1.0, "full_trace_verified"

    # Success with synthetic trace (single-step) → [C2]
    if trace_source == "single_step_synthetic":
        return 0.9, "single_step_synthetic"

    # Fallback — should not reach here
    return 0.7, "unknown_trace_source"


# ── Memory Type Assignment (H3) ─────────────────────────────

def _assign_memory_type(final_status: str) -> str:
    """Determine memory_type from final execution status.

    [H3] BLOCKED and SKIPPED → episodic, NEVER failure.
    Failure memory is ONLY for tasks that actually executed.
    """
    if final_status in ("blocked", "skipped"):
        return MemoryType.EPISODIC.value

    if final_status in ("failed", "timeout"):
        return MemoryType.FAILURE.value

    return MemoryType.EPISODIC.value


# ── Write Gate ───────────────────────────────────────────────

class MemoryWriteGate:
    """Zero-trust validation for memory writes.

    Every write must pass ALL preconditions.
    One failure → entire write rejected.

    The gate is intentionally hostile to invalid data.
    """

    def __init__(self, store: MemoryStore) -> None:
        self._store = store

    def validate_single_step(
        self,
        context: SingleStepExecutionContext,
    ) -> WriteGateDecision:
        """Validate a single-step execution context.

        [C2] Single-step uses synthetic trace.
        The gate must accept this path — rejecting it
        would silently disable memory for most commands.
        """
        reasons: list[str] = []

        # 1. Request ID present
        if not context.request_id or not context.request_id.strip():
            reasons.append(
                "missing_request_id: request_id is empty or None"
            )

        # 2. Status normalized
        if context.final_status not in ALLOWED_MEMORY_STATUSES:
            reasons.append(
                f"invalid_status_vocabulary: "
                f"'{context.final_status}' is not a valid terminal status"
            )

        # 3. Non-terminal state check
        if context.final_status in _NON_TERMINAL_STATUSES:
            reasons.append(
                f"non_terminal_state: "
                f"'{context.final_status}' is not terminal"
            )

        # 4. Trace evidence exists
        if not context.transitions:
            reasons.append(
                "missing_trace: no synthetic trace transitions found"
            )

        # 5. Timestamp integrity
        for t in context.transitions:
            if t.timestamp is None:
                reasons.append(
                    f"missing_timestamp: null timestamp on "
                    f"transition for task {t.task_id}"
                )

        # 6. Task ID present
        if not context.task_id:
            reasons.append("missing_task_id: task_id is empty")

        return WriteGateDecision(
            allowed=len(reasons) == 0,
            rejection_reasons=reasons,
        )

    def validate_multi_step(
        self,
        context: MultiStepExecutionContext,
    ) -> WriteGateDecision:
        """Validate a multi-step execution context.

        Checks EVERY task in the plan.
        ONE invalid task → entire plan rejected.
        """
        reasons: list[str] = []

        # 1. Request ID present
        if not context.request_id or not context.request_id.strip():
            reasons.append(
                "missing_request_id: request_id is empty or None"
            )

        # 2. Trace evidence exists for all tasks
        traced_ids = set()
        for t in context.transitions:
            traced_ids.add(t.task_id)

            # 5. Timestamp integrity on each transition
            if t.timestamp is None:
                reasons.append(
                    f"missing_timestamp: null timestamp on "
                    f"transition for task {t.task_id}"
                )

        # 3. Every task must have trace
        for task_state in context.task_states:
            if task_state.id not in traced_ids:
                reasons.append(
                    f"missing_trace: no trace for task {task_state.id}"
                )

        # 4. Terminal state + status normalization on every task result
        for result in context.task_results:
            status = result.get("status", "")

            if status in _NON_TERMINAL_STATUSES:
                reasons.append(
                    f"non_terminal_state: task "
                    f"'{result.get('task_id', '?')}' has status "
                    f"'{status}' which is not terminal"
                )

            if status not in ALLOWED_MEMORY_STATUSES:
                reasons.append(
                    f"invalid_status_vocabulary: task "
                    f"'{result.get('task_id', '?')}' has status "
                    f"'{status}' which is not normalized"
                )

        # 6. Must have task results
        if not context.task_results:
            reasons.append(
                "missing_results: no task results in context"
            )

        return WriteGateDecision(
            allowed=len(reasons) == 0,
            rejection_reasons=reasons,
        )

    async def process_single_step(
        self,
        context: SingleStepExecutionContext,
    ) -> bool:
        """Validate, build record, and write for single-step execution.

        Returns True if memory was written, False if rejected.
        Duplicate memory_id is caught at the DB level. [C1]
        """
        # ── Validate ─────────────────────────────────────────
        decision = self.validate_single_step(context)

        if not decision.allowed:
            logger.warning(
                "memory_write_rejected",
                request_id=context.request_id,
                rejection_code=decision.rejection_reasons[0].split(":")[0],
                reasons=decision.rejection_reasons,
            )
            return False

        # ── Build record ─────────────────────────────────────
        memory_id = derive_memory_id(context.request_id, context.task_id)

        confidence, basis = _initial_confidence(
            context.final_status,
            context.trace_source,
            None,  # No plan_context for single-step
        )

        memory_type = _assign_memory_type(context.final_status)

        record = MemoryRecord(
            memory_id=memory_id,
            request_id=context.request_id,
            task_id=context.task_id,
            task_name=context.intent,
            intent=context.intent,
            original_command=context.original_command,
            final_status=context.final_status,
            execution_summary=context.execution_summary,
            structured_outcome=context.structured_outcome,
            failure_reason=(
                context.error if context.final_status != "success" else None
            ),
            error_code=(
                context.error_code
                if context.final_status != "success"
                else None
            ),
            duration_ms=context.duration_ms,
            confidence=confidence,
            confidence_basis=basis,
            executed_at=context.executed_at,
            trace_source=context.trace_source,
            memory_type=memory_type,
            source_trace_refs=[
                f"{t.task_id}:{t.from_status}->{t.to_status}"
                for t in context.transitions
            ],
        )

        # ── Write (C1: UNIQUE enforced at DB) ────────────────
        try:
            await self._store.insert(record)
        except DuplicateMemoryError:
            logger.info(
                "memory_write_duplicate_replay",
                request_id=context.request_id,
                memory_id=memory_id,
            )
            return False

        logger.info(
            "memory_written",
            memory_id=memory_id,
            memory_type=memory_type,
            confidence=confidence,
            trace_source=context.trace_source,
        )
        return True

    async def process_multi_step(
        self,
        context: MultiStepExecutionContext,
    ) -> bool:
        """Validate, build records, and write for multi-step execution.

        Writes ALL task records + plan-level record in single transaction.
        ONE failure → entire batch rolled back. [R1]
        Returns True if all records were written, False if rejected.
        """
        # ── Validate ─────────────────────────────────────────
        decision = self.validate_multi_step(context)

        if not decision.allowed:
            logger.warning(
                "memory_write_rejected",
                request_id=context.request_id,
                rejection_code=decision.rejection_reasons[0].split(":")[0],
                reasons=decision.rejection_reasons,
            )
            return False

        # ── Build plan context (C3) ──────────────────────────
        plan_ctx = PlanContext(
            plan_request_id=context.request_id,
            total_steps=context.total_steps,
            completed_steps=context.completed_steps,
            plan_status=context.plan_status,
        )

        # ── Build task-level records ─────────────────────────
        records: list[MemoryRecord] = []

        for result in context.task_results:
            task_id = result.get("task_id", "")
            status = result.get("status", "")

            # Lookup the matching payload for provenance
            payload = context.task_payloads.get(task_id)

            confidence, basis = _initial_confidence(
                status,
                context.trace_source,
                plan_ctx,
            )

            memory_type = _assign_memory_type(status)

            record = MemoryRecord(
                memory_id=derive_memory_id(context.request_id, task_id),
                request_id=context.request_id,
                task_id=task_id,
                task_name=result.get("task", "unknown"),
                intent=payload.intent if payload else result.get("task", ""),
                original_command=context.original_command,
                final_status=status,
                execution_summary=result.get("message", ""),
                structured_outcome=result.get("data", {}),
                failure_reason=(
                    result.get("error")
                    if status != "success"
                    else None
                ),
                error_code=(
                    result.get("error_code")
                    if status != "success"
                    else None
                ),
                retries=result.get("retries", 0),
                duration_ms=result.get("duration_ms", 0),
                confidence=confidence,
                confidence_basis=basis,
                executed_at=datetime.now(timezone.utc),
                trace_source=context.trace_source,
                memory_type=memory_type,
                plan_context=plan_ctx,
                source_trace_refs=[
                    f"{t.task_id}:{t.from_status}->{t.to_status}"
                    for t in context.transitions
                    if t.task_id == task_id
                ],
            )
            records.append(record)

        # ── Build plan-level record ──────────────────────────
        plan_record = MemoryRecord(
            memory_id=derive_plan_memory_id(context.request_id),
            request_id=context.request_id,
            task_id="plan",
            task_name="multi_step_plan",
            intent="multi_step_plan",
            original_command=context.original_command,
            final_status=(
                "success" if context.plan_status == "success" else "failed"
            ),
            execution_summary=(
                f"Executed {context.completed_steps}/{context.total_steps} "
                f"step(s) successfully."
            ),
            structured_outcome={
                "total_steps": context.total_steps,
                "completed_steps": context.completed_steps,
                "plan_status": context.plan_status,
            },
            failure_reason=(
                f"{context.total_steps - context.completed_steps} step(s) "
                f"did not complete successfully."
                if context.plan_status == "failed"
                else None
            ),
            confidence=1.0 if context.plan_status == "success" else 0.8,
            confidence_basis="full_trace_verified",
            executed_at=datetime.now(timezone.utc),
            trace_source=context.trace_source,
            memory_type=MemoryType.EPISODIC.value,
            is_plan_level=True,
            source_trace_refs=[
                f"{t.task_id}:{t.from_status}->{t.to_status}"
                for t in context.transitions
            ],
        )
        records.append(plan_record)

        # ── Batch write (R1: atomic) ─────────────────────────
        try:
            await self._store.insert_batch(records)
        except DuplicateMemoryError:
            logger.info(
                "memory_write_duplicate_replay",
                request_id=context.request_id,
            )
            return False

        logger.info(
            "memory_multi_step_written",
            request_id=context.request_id,
            records_written=len(records),
            plan_status=context.plan_status,
        )
        return True
