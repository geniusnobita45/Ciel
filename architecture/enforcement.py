"""
Ciel — Constitutional Enforcement Registry (Phase 4.9)

Pure deterministic registry. NO IO. NO ASYNC. NO STORE ACCESS.
Maps every constitutional invariant to enforcement points, tests, and failure modes.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class ConstitutionalInvariant:
    invariant_id: str
    title: str
    constitution_section: str
    law_type: str  # "invariant" | "forbidden" | "critical_failure" | "trust_boundary"
    description: str
    enforced_by_files: tuple[str, ...]
    enforced_by_functions: tuple[str, ...]
    verified_by_tests: tuple[str, ...]
    failure_mode_if_broken: str
    severity: str  # LOW | MEDIUM | HIGH | CRITICAL | SUPREME
    detection_strategy: str


_VALID_SEVERITIES = frozenset({"LOW", "MEDIUM", "HIGH", "CRITICAL", "SUPREME"})
_VALID_LAW_TYPES = frozenset({"invariant", "forbidden", "critical_failure", "trust_boundary"})


@dataclass(frozen=True)
class RegistryViolation:
    invariant_id: str
    violation: str


def _build_registry() -> tuple[ConstitutionalInvariant, ...]:
    return (
        # ── INV-03 ───────────────────────────────────────────
        ConstitutionalInvariant(
            invariant_id="INV-03",
            title="Reflection Is Observation Only",
            constitution_section="Section 2, Section 11",
            law_type="invariant",
            description="Reflection subsystem may read memory but never write, update, or delete.",
            enforced_by_files=("memory/reflection.py",),
            enforced_by_functions=(
                "ReflectionEngine.generate_report",
                "ReflectionEngine.get_intent_insight",
            ),
            verified_by_tests=(
                "tests/test_memory_reflection.py::TestReflectionSafety::test_report_does_not_modify_store",
                "tests/test_memory_reflection.py::TestReflectionSafety::test_insight_does_not_modify_store",
                "tests/test_memory_reflection.py::TestReflectionSafety::test_no_write_methods_on_engine",
            ),
            failure_mode_if_broken="Reflection creates feedback loop; patterns reinforce themselves without execution evidence.",
            severity="CRITICAL",
            detection_strategy="Structural assertion that ReflectionEngine has no write/insert/update/delete methods + store immutability checks.",
        ),
        # ── INV-04 ───────────────────────────────────────────
        ConstitutionalInvariant(
            invariant_id="INV-04",
            title="Retrieval Never Mutates Truth",
            constitution_section="Section 2",
            law_type="invariant",
            description="Reading a memory record must never change that record. No side effects.",
            enforced_by_files=("memory/retrieval.py",),
            enforced_by_functions=(
                "RetrievalEngine.retrieve",
                "RetrievalEngine.retrieve_failures",
                "RetrievalEngine.retrieve_by_request",
            ),
            verified_by_tests=(
                "tests/test_memory_retrieval.py::TestConfidenceRecomputation::test_retrieval_never_writes_back",
                "tests/test_memory_api.py::TestGoldenContracts::test_query_does_not_modify_store",
                "tests/test_memory_api.py::TestGoldenContracts::test_get_does_not_modify_store",
            ),
            failure_mode_if_broken="Retrieval becomes mutation; reading memory changes memory; system truth drifts with access patterns.",
            severity="SUPREME",
            detection_strategy="Pre/post confidence comparison across repeated queries; store snapshot diffing.",
        ),
        # ── INV-05 ───────────────────────────────────────────
        ConstitutionalInvariant(
            invariant_id="INV-05",
            title="Confidence Cannot Self-Reinforce",
            constitution_section="Section 2",
            law_type="invariant",
            description="Confidence may only increase through execution-backed evidence. Reads, retrieval, ranking, and reflection must never increase confidence.",
            enforced_by_files=("memory/confidence.py", "memory/retrieval.py"),
            enforced_by_functions=(
                "ConfidenceEngine.apply_recovery",
                "ConfidenceEngine.recompute",
                "RetrievalEngine.retrieve",
            ),
            verified_by_tests=(
                "tests/test_memory_confidence.py::TestConfidenceSafety::test_retrieval_does_not_change_confidence",
                "tests/test_memory_confidence.py::TestConfidenceSafety::test_recovery_never_reaches_1_0",
                "tests/test_memory_retrieval.py::TestConfidenceRecomputation::test_retrieval_never_writes_back",
            ),
            failure_mode_if_broken="System enters recursive trust inflation loop; repeated retrieval treated as evidence; hallucinated confidence.",
            severity="SUPREME",
            detection_strategy="Regression tests verifying reads produce no confidence delta; recovery cap assertions.",
        ),
        # ── INV-08 ───────────────────────────────────────────
        ConstitutionalInvariant(
            invariant_id="INV-08",
            title="No Hidden State Mutation",
            constitution_section="Section 2",
            law_type="invariant",
            description="Every state change must be observable and auditable. No read operation may modify state as a side effect.",
            enforced_by_files=("memory/retrieval.py", "memory/reflection.py", "memory/confidence.py"),
            enforced_by_functions=(
                "RetrievalEngine.retrieve",
                "ReflectionEngine.generate_report",
                "ConfidenceEngine.recompute",
            ),
            verified_by_tests=(
                "tests/test_memory_retrieval.py::TestConfidenceRecomputation::test_retrieval_never_writes_back",
                "tests/test_memory_reflection.py::TestReflectionSafety::test_report_does_not_modify_store",
                "tests/test_memory_api.py::TestGoldenContracts::test_query_does_not_modify_store",
            ),
            failure_mode_if_broken="Silent state drift; system behavior changes based on observation frequency; non-deterministic replay.",
            severity="CRITICAL",
            detection_strategy="Store snapshot comparison before and after read operations; structural method audit.",
        ),
        # ── INV-09 ───────────────────────────────────────────
        ConstitutionalInvariant(
            invariant_id="INV-09",
            title="No Silent Fallback on Critical Failure",
            constitution_section="Section 2",
            law_type="invariant",
            description="Critical subsystem failures must be logged, reported, and either halt or escalate. No silent degradation.",
            enforced_by_files=("memory/write_gate.py", "memory/store.py"),
            enforced_by_functions=(
                "MemoryWriteGate.evaluate",
                "MemoryStore.insert",
                "MemoryStore.atomic_mark_contradiction",
            ),
            verified_by_tests=(
                "tests/test_memory_write_gate.py::TestRejectNonTerminalState::test_running_rejected",
                "tests/test_memory_write_gate.py::TestRejectMissingTrace::test_empty_trace_rejected",
                "tests/test_memory_write_gate.py::TestRejectMissingRequestId::test_empty_request_id_rejected",
            ),
            failure_mode_if_broken="System silently operates in degraded mode; corruption accumulates undetected.",
            severity="CRITICAL",
            detection_strategy="Write gate rejection logging + store error propagation tests.",
        ),
        # ── INV-10 ───────────────────────────────────────────
        ConstitutionalInvariant(
            invariant_id="INV-10",
            title="Every Major Decision Must Be Explainable",
            constitution_section="Section 2",
            law_type="invariant",
            description="Every confidence score has a basis string; every retrieval result has a relevance score; every rejection lists preconditions.",
            enforced_by_files=("memory/confidence.py", "memory/retrieval.py", "memory/write_gate.py"),
            enforced_by_functions=(
                "ConfidenceEngine.recompute",
                "RetrievalEngine._compute_relevance",
                "MemoryWriteGate.evaluate",
            ),
            verified_by_tests=(
                "tests/test_memory_confidence.py::TestConfidenceResult::test_result_is_frozen",
                "tests/test_memory_retrieval.py::TestRelevanceScoring::test_relevance_bounded",
                "tests/test_memory_write_gate.py::TestRejectNonTerminalState::test_running_rejected",
            ),
            failure_mode_if_broken="Opaque decisions; impossible to audit why system acted; untraceable trust.",
            severity="HIGH",
            detection_strategy="Structural assertions that all outputs include basis/reason fields.",
        ),
        # ── INV-11 ───────────────────────────────────────────
        ConstitutionalInvariant(
            invariant_id="INV-11",
            title="Version History Must Remain Fork-Free",
            constitution_section="Section 2",
            law_type="invariant",
            description="A memory record may be superseded exactly once. Supersede chains are linear: v1 -> v2 -> v3. No forks.",
            enforced_by_files=("memory/correction.py", "memory/store.py"),
            enforced_by_functions=(
                "CorrectionEngine.correct",
                "MemoryStore.atomic_supersede",
            ),
            verified_by_tests=(
                "tests/test_memory_correction.py::TestForkPrevention::test_already_superseded_rejected",
                "tests/test_memory_correction.py::TestChainTraversal::test_get_chain_two_versions",
                "tests/test_memory_correction.py::TestOptimisticConcurrency::test_wrong_version_rejected",
            ),
            failure_mode_if_broken="History forks; two corrections claim to replace the same record; auditability destroyed.",
            severity="SUPREME",
            detection_strategy="Optimistic concurrency guard + BEGIN EXCLUSIVE transaction + fork check before supersede.",
        ),
        # ── INV-14 ───────────────────────────────────────────
        ConstitutionalInvariant(
            invariant_id="INV-14",
            title="Synthetic Traces Must Never Outrank Real Traces",
            constitution_section="Section 2",
            law_type="invariant",
            description="Single-step synthetic traces carry less evidentiary weight than full StateManager traces. Initial confidence for synthetic is lower.",
            enforced_by_files=("memory/confidence.py", "memory/write_gate.py"),
            enforced_by_functions=(
                "ConfidenceEngine.initial_score",
                "_initial_confidence",
            ),
            verified_by_tests=(
                "tests/test_memory_write_gate.py::TestC2SingleStepTrace::test_single_step_confidence_is_0_9",
                "tests/test_memory_write_gate.py::TestC2SingleStepTrace::test_multi_step_confidence_is_1_0",
                "tests/test_memory_write_gate.py::TestC2SingleStepTrace::test_trace_source_preserved_in_record",
            ),
            failure_mode_if_broken="Inferred evidence treated as observed evidence; false trust in unverified outcomes.",
            severity="HIGH",
            detection_strategy="Confidence scoring assertions comparing synthetic vs full trace initial scores.",
        ),
        # ── INV-15 ───────────────────────────────────────────
        ConstitutionalInvariant(
            invariant_id="INV-15",
            title="BLOCKED Is Not FAILURE",
            constitution_section="Section 2",
            law_type="invariant",
            description="BLOCKED and SKIPPED tasks are episodic records, never failure memory. They must not train the system to avoid intents.",
            enforced_by_files=("memory/write_gate.py", "memory/schemas.py"),
            enforced_by_functions=(
                "_assign_memory_type",
                "MemoryWriteGate.evaluate",
            ),
            verified_by_tests=(
                "tests/test_memory_write_gate.py::TestH3FailureClassification::test_blocked_stored_as_episodic",
                "tests/test_memory_write_gate.py::TestH3FailureClassification::test_skipped_stored_as_episodic",
                "tests/test_memory_retrieval.py::TestFailureMemory::test_blocked_not_in_failure_results",
            ),
            failure_mode_if_broken="System learns false failure patterns from non-executions; intent avoidance without evidence.",
            severity="HIGH",
            detection_strategy="Memory type assertion on blocked/skipped records + failure retrieval exclusion test.",
        ),
        # ── FB-11 ────────────────────────────────────────────
        ConstitutionalInvariant(
            invariant_id="FB-11",
            title="Confidence Inflation From Reads",
            constitution_section="Section 3",
            law_type="forbidden",
            description="No retrieval, query, access, ranking, or display operation may increase confidence of any record.",
            enforced_by_files=("memory/retrieval.py", "memory/confidence.py"),
            enforced_by_functions=(
                "RetrievalEngine.retrieve",
                "ConfidenceEngine.recompute",
            ),
            verified_by_tests=(
                "tests/test_memory_confidence.py::TestConfidenceSafety::test_retrieval_does_not_change_confidence",
                "tests/test_memory_retrieval.py::TestConfidenceRecomputation::test_retrieval_never_writes_back",
                "tests/test_memory_api.py::TestGoldenContracts::test_query_does_not_modify_store",
            ),
            failure_mode_if_broken="Read-amplified trust; frequently accessed memories become 'true' regardless of evidence.",
            severity="SUPREME",
            detection_strategy="Store immutability assertions across repeated reads; no write path in retrieval engine.",
        ),
        # ── FB-12 ────────────────────────────────────────────
        ConstitutionalInvariant(
            invariant_id="FB-12",
            title="Optimization That Weakens Truth Guarantees",
            constitution_section="Section 3",
            law_type="forbidden",
            description="No performance optimization may weaken any truth guarantee. If optimization makes corruption possible, it is rejected.",
            enforced_by_files=("memory/store.py",),
            enforced_by_functions=(
                "MemoryStore.atomic_supersede",
                "MemoryStore.atomic_mark_contradiction",
            ),
            verified_by_tests=(
                "tests/test_memory_contradiction.py::TestAtomicContradiction::test_symmetric_markers_written",
                "tests/test_memory_correction.py::TestForkPrevention::test_already_superseded_rejected",
            ),
            failure_mode_if_broken="Faster writes at the cost of atomicity; partial updates; asymmetric state.",
            severity="CRITICAL",
            detection_strategy="BEGIN EXCLUSIVE transaction enforcement; atomicity regression tests.",
        ),
        # ── CF-04 ────────────────────────────────────────────
        ConstitutionalInvariant(
            invariant_id="CF-04",
            title="Supersede Chain Fork",
            constitution_section="Section 4",
            law_type="critical_failure",
            description="Two corrections claiming to replace the same record. History becomes non-linear and unauditable.",
            enforced_by_files=("memory/correction.py", "memory/store.py"),
            enforced_by_functions=(
                "CorrectionEngine.correct",
                "MemoryStore.atomic_supersede",
            ),
            verified_by_tests=(
                "tests/test_memory_correction.py::TestForkPrevention::test_already_superseded_rejected",
                "tests/test_memory_correction.py::TestOptimisticConcurrency::test_wrong_version_rejected",
            ),
            failure_mode_if_broken="Two v2 records exist for one v1; correction chain is broken; audit trail destroyed.",
            severity="SUPREME",
            detection_strategy="Optimistic concurrency + superseded_by pre-check + BEGIN EXCLUSIVE.",
        ),
        # ── CF-07 ────────────────────────────────────────────
        ConstitutionalInvariant(
            invariant_id="CF-07",
            title="Asymmetric Contradiction Markers",
            constitution_section="Section 4",
            law_type="critical_failure",
            description="Record A marks B as contradicting but B does not mark A. Partial truth corruption.",
            enforced_by_files=("memory/store.py",),
            enforced_by_functions=(
                "MemoryStore.atomic_mark_contradiction",
            ),
            verified_by_tests=(
                "tests/test_memory_contradiction.py::TestAtomicContradiction::test_symmetric_markers_written",
            ),
            failure_mode_if_broken="One-sided contradiction; system sees conflict from one direction but not the other.",
            severity="SUPREME",
            detection_strategy="BEGIN EXCLUSIVE dual-write transaction; both markers in same atomic commit.",
        ),
        # ── CF-08 ────────────────────────────────────────────
        ConstitutionalInvariant(
            invariant_id="CF-08",
            title="Write Gate Bypass",
            constitution_section="Section 4",
            law_type="critical_failure",
            description="Memory record enters the store without passing through WriteGate validation.",
            enforced_by_files=("memory/write_gate.py", "api/router.py"),
            enforced_by_functions=(
                "MemoryWriteGate.evaluate",
            ),
            verified_by_tests=(
                "tests/test_memory_write_gate.py::TestRejectNonTerminalState::test_running_rejected",
                "tests/test_memory_write_gate.py::TestRejectMissingTrace::test_empty_trace_rejected",
                "tests/test_memory_write_gate.py::TestRejectInvalidStatusVocabulary::test_error_status_rejected_at_gate",
                "tests/test_memory_write_gate.py::TestRejectMissingRequestId::test_empty_request_id_rejected",
            ),
            failure_mode_if_broken="Unvalidated data enters memory; malformed records corrupt belief system.",
            severity="SUPREME",
            detection_strategy="7 hard reject preconditions in WriteGate.evaluate; integration test via router.",
        ),
        # ── CF-10 ────────────────────────────────────────────
        ConstitutionalInvariant(
            invariant_id="CF-10",
            title="Stale Record Resurrection",
            constitution_section="Section 4",
            law_type="critical_failure",
            description="A superseded record regains influence over execution decisions.",
            enforced_by_files=("memory/retrieval.py", "memory/confidence.py"),
            enforced_by_functions=(
                "RetrievalEngine.retrieve",
                "ConfidenceEngine.recompute",
            ),
            verified_by_tests=(
                "tests/test_memory_retrieval.py::TestConfidenceRecomputation::test_superseded_recomputed_low",
                "tests/test_memory_confidence.py::TestSuperseded::test_superseded_collapses_to_target",
                "tests/test_memory_confidence.py::TestSuperseded::test_superseded_overrides_high_initial",
            ),
            failure_mode_if_broken="Corrected belief re-enters active decision making; old truth overrides new truth.",
            severity="SUPREME",
            detection_strategy="Superseded confidence collapse to 0.01; retrieval ranking penalty; recompute pipeline test.",
        ),
        # ── H1 ───────────────────────────────────────────────
        ConstitutionalInvariant(
            invariant_id="H1",
            title="Symmetric Contradiction Markers",
            constitution_section="Section 5",
            law_type="trust_boundary",
            description="Contradiction markers must be symmetric: if A contradicts B, then B contradicts A. Enforced atomically.",
            enforced_by_files=("memory/store.py",),
            enforced_by_functions=(
                "MemoryStore.atomic_mark_contradiction",
            ),
            verified_by_tests=(
                "tests/test_memory_contradiction.py::TestAtomicContradiction::test_symmetric_markers_written",
            ),
            failure_mode_if_broken="One-sided contradiction detection; partial truth corruption.",
            severity="SUPREME",
            detection_strategy="BEGIN EXCLUSIVE transaction; dual-marker write; rollback on any failure.",
        ),
        # ── H2 ───────────────────────────────────────────────
        ConstitutionalInvariant(
            invariant_id="H2",
            title="Confidence Safety",
            constitution_section="Section 5",
            law_type="trust_boundary",
            description="Confidence is bounded [0.0, 1.0], decays over time, and is only recovered through confirming execution evidence. Retrieval never increases confidence.",
            enforced_by_files=("memory/confidence.py", "memory/retrieval.py"),
            enforced_by_functions=(
                "ConfidenceEngine.recompute",
                "ConfidenceEngine.apply_recovery",
                "RetrievalEngine.retrieve",
            ),
            verified_by_tests=(
                "tests/test_memory_confidence.py::TestConfidenceBounds::test_initial_never_exceeds_upper",
                "tests/test_memory_confidence.py::TestConfidenceBounds::test_initial_never_below_zero",
                "tests/test_memory_confidence.py::TestConfidenceSafety::test_recovery_never_reaches_1_0",
                "tests/test_memory_confidence.py::TestConfidenceSafety::test_retrieval_does_not_change_confidence",
            ),
            failure_mode_if_broken="Unbounded confidence; trust spiral; hallucinated certainty.",
            severity="SUPREME",
            detection_strategy="Bounds assertions; recovery cap at 0.95; decay floor at 0.10; no-write retrieval proof.",
        ),
        # ── H3 ───────────────────────────────────────────────
        ConstitutionalInvariant(
            invariant_id="H3",
            title="Failure Classification Safety",
            constitution_section="Section 5",
            law_type="trust_boundary",
            description="BLOCKED and SKIPPED are stored as episodic, never as failure memory. Only 'failed' and 'timeout' produce failure memory.",
            enforced_by_files=("memory/write_gate.py",),
            enforced_by_functions=(
                "_assign_memory_type",
            ),
            verified_by_tests=(
                "tests/test_memory_write_gate.py::TestH3FailureClassification::test_blocked_stored_as_episodic",
                "tests/test_memory_write_gate.py::TestH3FailureClassification::test_skipped_stored_as_episodic",
            ),
            failure_mode_if_broken="System learns to avoid intents that were merely blocked, not actually failed.",
            severity="HIGH",
            detection_strategy="Memory type assertion on non-terminal states; failure retrieval exclusion.",
        ),
        # ── C4 ───────────────────────────────────────────────
        ConstitutionalInvariant(
            invariant_id="C4",
            title="Fork-Free Correction",
            constitution_section="Section 10",
            law_type="trust_boundary",
            description="Supersede chains are linear. A record can only be superseded once. Optimistic concurrency prevents forks.",
            enforced_by_files=("memory/correction.py", "memory/store.py"),
            enforced_by_functions=(
                "CorrectionEngine.correct",
                "MemoryStore.atomic_supersede",
            ),
            verified_by_tests=(
                "tests/test_memory_correction.py::TestForkPrevention::test_already_superseded_rejected",
                "tests/test_memory_correction.py::TestOptimisticConcurrency::test_wrong_version_rejected",
            ),
            failure_mode_if_broken="Forked history; two versions claim to be the successor; audit trail destroyed.",
            severity="SUPREME",
            detection_strategy="superseded_by pre-check + expected_version guard + BEGIN EXCLUSIVE.",
        ),
        # ── R4 ───────────────────────────────────────────────
        ConstitutionalInvariant(
            invariant_id="R4",
            title="Reflection Is Observation",
            constitution_section="Section 11",
            law_type="trust_boundary",
            description="Reflection may observe, compute, and recommend. It may not write, decide, or modify.",
            enforced_by_files=("memory/reflection.py",),
            enforced_by_functions=(
                "ReflectionEngine.generate_report",
                "ReflectionEngine.get_intent_insight",
            ),
            verified_by_tests=(
                "tests/test_memory_reflection.py::TestReflectionSafety::test_no_write_methods_on_engine",
                "tests/test_memory_reflection.py::TestReflectionSafety::test_report_does_not_modify_store",
            ),
            failure_mode_if_broken="Reflection becomes authority; patterns self-reinforce without execution evidence.",
            severity="CRITICAL",
            detection_strategy="Structural hasattr check for forbidden methods; store immutability proof.",
        ),
    )


class ConstitutionalEnforcementRegistry:
    """Canonical registry of all constitutional enforcement mappings.

    Pure. Deterministic. No IO. No async. No store access.
    """

    def __init__(self) -> None:
        self._invariants: dict[str, ConstitutionalInvariant] = {}
        for inv in _build_registry():
            if inv.invariant_id in self._invariants:
                raise ValueError(
                    f"DUPLICATE invariant_id: {inv.invariant_id}"
                )
            self._invariants[inv.invariant_id] = inv

    def get_all(self) -> list[ConstitutionalInvariant]:
        return list(self._invariants.values())

    def get_by_invariant(self, invariant_id: str) -> ConstitutionalInvariant | None:
        return self._invariants.get(invariant_id)

    def get_critical_failures(self) -> list[ConstitutionalInvariant]:
        return [
            inv for inv in self._invariants.values()
            if inv.law_type == "critical_failure"
        ]

    def get_supreme(self) -> list[ConstitutionalInvariant]:
        return [
            inv for inv in self._invariants.values()
            if inv.severity == "SUPREME"
        ]

    def validate_registry_integrity(self) -> list[RegistryViolation]:
        """Validate all invariants have complete mappings.

        Returns empty list if registry is valid.
        Returns list of violations if registry is incomplete.
        """
        violations: list[RegistryViolation] = []

        seen_ids: set[str] = set()
        for inv in self._invariants.values():
            # 1. No duplicate IDs
            if inv.invariant_id in seen_ids:
                violations.append(RegistryViolation(
                    inv.invariant_id,
                    "Duplicate invariant_id",
                ))
            seen_ids.add(inv.invariant_id)

            # 2. No missing enforcement points
            if not inv.enforced_by_files:
                violations.append(RegistryViolation(
                    inv.invariant_id,
                    "No enforced_by_files",
                ))
            if not inv.enforced_by_functions:
                violations.append(RegistryViolation(
                    inv.invariant_id,
                    "No enforced_by_functions",
                ))

            # 3. No missing test references
            if not inv.verified_by_tests:
                violations.append(RegistryViolation(
                    inv.invariant_id,
                    "No verified_by_tests",
                ))

            # 4. No blank failure modes
            if not inv.failure_mode_if_broken or not inv.failure_mode_if_broken.strip():
                violations.append(RegistryViolation(
                    inv.invariant_id,
                    "Blank failure_mode_if_broken",
                ))

            # 5. No blank detection strategy
            if not inv.detection_strategy or not inv.detection_strategy.strip():
                violations.append(RegistryViolation(
                    inv.invariant_id,
                    "Blank detection_strategy",
                ))

            # 6. Valid severity
            if inv.severity not in _VALID_SEVERITIES:
                violations.append(RegistryViolation(
                    inv.invariant_id,
                    f"Invalid severity: {inv.severity}",
                ))

            # 7. Valid law type
            if inv.law_type not in _VALID_LAW_TYPES:
                violations.append(RegistryViolation(
                    inv.invariant_id,
                    f"Invalid law_type: {inv.law_type}",
                ))

            # 8. Title not blank
            if not inv.title or not inv.title.strip():
                violations.append(RegistryViolation(
                    inv.invariant_id,
                    "Blank title",
                ))

            # 9. Description not blank
            if not inv.description or not inv.description.strip():
                violations.append(RegistryViolation(
                    inv.invariant_id,
                    "Blank description",
                ))

        return violations


# ── Required Invariant IDs ───────────────────────────────────
# These MUST exist in the registry. If any is missing,
# the architecture is incomplete.

REQUIRED_INVARIANT_IDS = frozenset({
    "INV-03", "INV-04", "INV-05", "INV-08", "INV-09",
    "INV-10", "INV-11", "INV-14", "INV-15",
    "FB-11", "FB-12",
    "CF-04", "CF-07", "CF-08", "CF-10",
    "H1", "H2", "H3", "C4", "R4",
})
