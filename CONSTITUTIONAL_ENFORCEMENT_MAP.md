# CONSTITUTIONAL ENFORCEMENT MAP

**Authority:** This document is subordinate to `SYSTEM_CONSTITUTION.md`. It exists to prove that the Constitution is enforced, not to redefine it.

**Purpose:** Map every constitutional law to its enforcement point, verification test, and failure consequence. If a law is unmapped, the architecture is incomplete.

---

## Section A — Why This File Exists

The `SYSTEM_CONSTITUTION.md` defines what CIEL must and must not do.

This file proves that every law is enforced in code, verified by tests, and detectable if broken.

Without this file, the Constitution is philosophy.
With this file, the Constitution is executable governance.

The canonical machine-readable source of truth is `architecture/enforcement.py`. This document is the human-readable audit companion.

---

## Section B — Enforcement Map

### Non-Negotiable Invariants

| ID | Law | Enforced By | Verified By | Failure If Broken | Severity |
|----|-----|------------|-------------|-------------------|----------|
| INV-03 | Reflection Is Observation Only | `ReflectionEngine` (no write methods) | `test_no_write_methods_on_engine`, `test_report_does_not_modify_store` | Reflection creates self-reinforcing feedback loop | CRITICAL |
| INV-04 | Retrieval Never Mutates Truth | `RetrievalEngine.retrieve` (read-only) | `test_retrieval_never_writes_back`, `test_query_does_not_modify_store` | Reading changes memory; truth drifts with access | SUPREME |
| INV-05 | Confidence Cannot Self-Reinforce | `ConfidenceEngine.apply_recovery` (capped) | `test_retrieval_does_not_change_confidence`, `test_recovery_never_reaches_1_0` | Recursive trust inflation; hallucinated confidence | SUPREME |
| INV-08 | No Hidden State Mutation | All read-path engines (no write side-effects) | `test_retrieval_never_writes_back`, `test_report_does_not_modify_store` | Silent drift; non-deterministic replay | CRITICAL |
| INV-09 | No Silent Fallback | `MemoryWriteGate.evaluate` (explicit reject) | `test_running_rejected`, `test_empty_trace_rejected` | Corruption accumulates undetected | CRITICAL |
| INV-10 | Every Decision Explainable | `ConfidenceResult.basis`, `WriteGateDecision.rejection_reasons` | `test_result_is_frozen`, `test_relevance_bounded` | Opaque decisions; untraceable trust | HIGH |
| INV-11 | Fork-Free Version History | `CorrectionEngine.correct` + `atomic_supersede` | `test_already_superseded_rejected`, `test_wrong_version_rejected` | Forked history; two v2s for one v1 | SUPREME |
| INV-14 | Synthetic < Real Traces | `ConfidenceEngine.initial_score` | `test_single_step_confidence_is_0_9`, `test_multi_step_confidence_is_1_0` | Inferred evidence treated as observed | HIGH |
| INV-15 | BLOCKED ≠ FAILURE | `_assign_memory_type` | `test_blocked_stored_as_episodic`, `test_blocked_not_in_failure_results` | False failure learning from non-executions | HIGH |

### Forbidden Behaviors

| ID | Law | Enforced By | Verified By | Failure If Broken | Severity |
|----|-----|------------|-------------|-------------------|----------|
| FB-11 | No Confidence Inflation From Reads | `RetrievalEngine` (no write path) | `test_retrieval_does_not_change_confidence`, `test_query_does_not_modify_store` | Read-amplified trust | SUPREME |
| FB-12 | No Optimization Weakening Truth | `atomic_supersede`, `atomic_mark_contradiction` (BEGIN EXCLUSIVE) | `test_symmetric_markers_written`, `test_already_superseded_rejected` | Partial updates; asymmetric state | CRITICAL |

### Critical Failures

| ID | Law | Enforced By | Verified By | Failure If Broken | Severity |
|----|-----|------------|-------------|-------------------|----------|
| CF-04 | Supersede Chain Fork | `CorrectionEngine.correct` (pre-check + concurrency) | `test_already_superseded_rejected`, `test_wrong_version_rejected` | Correction chain broken; audit destroyed | SUPREME |
| CF-07 | Asymmetric Contradiction | `atomic_mark_contradiction` (dual-write transaction) | `test_symmetric_markers_written` | One-sided contradiction; partial corruption | SUPREME |
| CF-08 | Write Gate Bypass | `MemoryWriteGate.evaluate` (7 preconditions) | `test_running_rejected`, `test_empty_trace_rejected`, `test_error_status_rejected_at_gate` | Unvalidated data corrupts belief system | SUPREME |
| CF-10 | Stale Record Resurrection | `ConfidenceEngine.recompute` (supersede collapse to 0.01) | `test_superseded_recomputed_low`, `test_superseded_collapses_to_target` | Corrected belief re-enters decision making | SUPREME |

### Trust Boundaries

| ID | Law | Enforced By | Verified By | Failure If Broken | Severity |
|----|-----|------------|-------------|-------------------|----------|
| H1 | Symmetric Contradiction Markers | `atomic_mark_contradiction` (BEGIN EXCLUSIVE) | `test_symmetric_markers_written` | One-sided contradiction | SUPREME |
| H2 | Confidence Safety [0.0, 1.0] | `ConfidenceEngine` (bounds, decay, cap) | `test_initial_never_exceeds_upper`, `test_recovery_never_reaches_1_0` | Unbounded confidence; trust spiral | SUPREME |
| H3 | Failure Classification | `_assign_memory_type` | `test_blocked_stored_as_episodic`, `test_skipped_stored_as_episodic` | Intent avoidance without evidence | HIGH |
| C4 | Fork-Free Correction | `CorrectionEngine.correct` + `atomic_supersede` | `test_already_superseded_rejected` | Forked history | SUPREME |
| R4 | Reflection Is Observation | `ReflectionEngine` (structurally no write methods) | `test_no_write_methods_on_engine` | Patterns self-reinforce | CRITICAL |

---

## Section C — Critical Failure Escalation

When a critical or supreme-severity invariant is violated:

```
1. HALT — Stop current execution immediately.
2. LOG — Record the violation with full context.
3. ESCALATE — Surface to operator. Do not auto-repair.
4. PRESERVE — Keep all evidence. Do not delete or normalize.
5. DO NOT RETRY — Critical failures are not transient.
```

Critical failures are defined in `SYSTEM_CONSTITUTION.md Section 4` and mapped in `architecture/enforcement.py` with `law_type="critical_failure"`.

---

## Section D — Architectural Drift Detection

Drift occurs when code changes silently break constitutional guarantees without failing existing tests.

### Detection Mechanisms

1. **Registry Integrity Test** — `test_constitutional_enforcement.py::TestRegistryIntegrity::test_registry_integrity_passes` validates all 20 invariants have complete enforcement mappings.

2. **File Existence Check** — `TestDriftDetection::test_enforcement_files_exist` verifies that every enforcement file referenced in the registry actually exists on disk. Catches stale references after renames.

3. **Test File Existence Check** — `TestDriftDetection::test_test_files_exist` verifies that every test file referenced actually exists. Catches broken references after test refactors.

4. **Required Invariant Gate** — `TestRequiredInvariants::test_all_required_invariants_exist` ensures no required invariant can be silently removed from the registry.

5. **Immutability Gate** — `TestImmutability::test_invariant_is_frozen` ensures invariant data cannot be mutated at runtime.

### When to Run Drift Detection

- Before every merge to main.
- After any refactor touching `memory/`, `architecture/`, or `api/`.
- After any test file rename or deletion.

---

## Section E — Refactor Approval Checklist

Before merging any change that touches the memory layer, the following questions must be answered:

| # | Question | If YES |
|---|----------|--------|
| 1 | Does this change touch any file listed in `enforced_by_files`? | Verify all constitutional tests still pass. |
| 2 | Does this rename or move any enforcement file? | Update `architecture/enforcement.py` references. |
| 3 | Does this rename or delete any test referenced in `verified_by_tests`? | Update enforcement registry. Run drift detection. |
| 4 | Does this weaken recoverability? | **REJECT.** Constitution Section 13, Priority 3. |
| 5 | Does this weaken explainability? | **REJECT.** Constitution Section 13, Priority 4. |
| 6 | Does this increase hidden state mutation risk? | **REJECT.** INV-08. |
| 7 | Does this create confidence inflation risk? | **REJECT.** INV-05, FB-11. |
| 8 | Does this weaken contradiction preservation? | **REJECT.** INV-02, CF-07, H1. |
| 9 | Does this add a write method to ReflectionEngine? | **REJECT.** INV-03, R4. |
| 10 | Does this add a confidence-modifying path to retrieval? | **REJECT.** INV-04, FB-11. |

If any question is answered YES and the corresponding action is REJECT, the change must not merge regardless of performance benefits, test passage, or apparent correctness.

**Constitution outranks implementation. Always.**

---

**End of Enforcement Map.**
