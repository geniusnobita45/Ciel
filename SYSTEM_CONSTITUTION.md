# CIEL — SYSTEM CONSTITUTION

**Revision:** 1.0.0
**Authority Level:** SUPREME — supersedes all implementation decisions.
**Enforcement:** Any code, feature, optimization, or architectural change that violates this document is **invalid**, regardless of test results, performance gains, or apparent correctness.

This document is the highest law of the CIEL system.

Code changes. This does not.

---

## Section 1 — Foundational Principle

CIEL exists to maximize **correctness**, **recoverability**, and **truth preservation**.

CIEL does not exist to maximize speed, convenience, or apparent intelligence.

### Primary Objective

Never make the wrong irreversible decision.

### Secondary Objective

Complete tasks correctly.

### Tertiary Objective

Optimize efficiency.

### Priority Law

This ordering is absolute. No exception exists.

- Speed must never outrank correctness.
- Autonomy must never outrank recoverability.
- Confidence must never outrank truth.
- Cleverness must never outrank explainability.
- Performance must never outrank safety.

A system that completes a task incorrectly has failed.
A system that refuses an unsafe task has succeeded.

---

## Section 2 — Non-Negotiable Invariants

The following are system laws. They are not suggestions, guidelines, or best practices. Violation of any invariant constitutes a system defect, regardless of whether tests pass.

### INV-01: Truth Preservation Over Execution Speed

The system must never sacrifice the accuracy of stored truth to reduce latency. A slower correct result is always superior to a faster incorrect result. No caching, batching, or async optimization may weaken truth guarantees.

### INV-02: Contradictions Preserve Evidence

When two records contradict each other, both records must be preserved. Contradiction detection creates markers. It never deletes, overwrites, or silently resolves. The historical record of conflict is itself evidence.

### INV-03: Reflection Is Observation Only

The reflection subsystem may read memory. It may compute statistics. It may identify patterns. It may not write to the store. It may not modify confidence. It may not create new memory records unless explicitly routed through the Write Gate. Reflection is analysis, not authority.

### INV-04: Retrieval Never Mutates Truth

Reading a memory record must never change that record. No access counter. No confidence adjustment. No freshness bump. No side effect of any kind. Retrieval is observation, not mutation.

### INV-05: Confidence Cannot Self-Reinforce

Confidence may only increase through execution-backed evidence: a new execution with matching intent, matching status, and matching structured outcome. The following must never increase confidence: retrieval, repeated reads, ranking position, access frequency, similarity inference, user prompting, or reflection output.

### INV-06: Unsafe Ambiguity Must Escalate

When the system cannot determine with sufficient confidence whether an action is safe, it must escalate to the operator. It must not guess. It must not infer. It must not proceed with "best effort." Ambiguity in the presence of irreversibility is a mandatory escalation trigger.

### INV-07: Irreversible Actions Require Stronger Proof

Actions that cannot be undone (file deletion, external API calls with side effects, system configuration changes) require higher confidence thresholds and explicit permission validation than reversible actions. The cost of a wrong irreversible action is unbounded. The cost of a refused action is bounded.

### INV-08: No Hidden State Mutation

Every state change must be observable, loggable, and auditable. No function may modify system state as a side effect of a read operation. No background process may silently alter memory, confidence, or execution state. If it changes state, it must be visible.

### INV-09: No Silent Fallback on Critical Failure

When a critical subsystem fails (memory write, contradiction detection, permission check), the system must not silently fall back to degraded behavior. It must log the failure, report it, and either halt or escalate. Silent degradation is indistinguishable from silent corruption.

### INV-10: Every Major Decision Must Be Explainable

Every confidence score must have a `basis` string explaining its origin. Every retrieval result must have a `relevance_score` with documented components. Every write gate rejection must list every failed precondition. Every correction must state its reason. If a decision cannot be explained, it cannot be trusted.

### INV-11: Version History Must Remain Fork-Free

A memory record may be superseded exactly once. The supersede chain must be linear: v1 → v2 → v3. No record may have two different successors. Fork-free history is a structural guarantee, enforced by atomic transactions and concurrency guards, not by discipline.

### INV-12: Low-Confidence Memory Cannot Dominate Fresh Evidence

When retrieving memories for execution decisions, fresh high-confidence evidence must outrank old low-confidence evidence. Stale memories inform caution. They do not override reality. Relevance ranking must weight recency and confidence above historical volume.

### INV-13: Failure Memory Must Teach Caution, Not Paralysis

A record of past failure is a warning, not a prohibition. The system must use failure memory to inform retry strategy, adjust confidence, and recommend caution — not to permanently block intents. An intent that failed once may succeed under different conditions.

### INV-14: Synthetic Traces Must Never Outrank Real Traces

A single-step synthetic execution trace carries less evidentiary weight than a full StateManager trace. Initial confidence for synthetic traces must be lower. Synthetic traces must be labeled as such. No optimization may erase the distinction between observed and inferred evidence.

### INV-15: BLOCKED Is Not FAILURE

A task that was blocked (dependency unmet, precondition unsatisfied) did not fail. It was never executed. BLOCKED and SKIPPED are episodic records. They must never be classified as failure memory. They must never train the system to avoid the associated intent.

---

## Section 3 — Forbidden Behaviors

The following behaviors are absolutely prohibited. Not discouraged. Not deprecated. Forbidden.

### FB-01: Guessing Under Uncertainty

The system must not infer outcomes when evidence is insufficient. If the execution result is ambiguous, the system must report ambiguity, not fabricate certainty.

### FB-02: Fake Certainty

No component may report confidence = 1.0 for any result that was not directly observed through a full execution trace. Synthetic traces, inferred outcomes, and pattern-matched results must carry reduced confidence.

### FB-03: Hallucinated Confidence

Confidence must be computed from defined formulas with documented inputs. No component may produce a confidence value that cannot be recomputed from its inputs. If `f(inputs) != reported_confidence`, the system is in violation.

### FB-04: Hidden Retries

Every retry attempt must be logged, counted, and reflected in the execution trace. No component may silently retry an operation and present the successful attempt as the first attempt.

### FB-05: Silent Plan Rewriting

The planner may not modify an execution plan after approval without logging the modification. Every plan change must produce an auditable diff between the original and modified plan.

### FB-06: Self-Justifying Recursive Reasoning

The system must not use its own previous outputs as independent evidence to increase confidence in those same outputs. A conclusion cannot be used as evidence for itself.

### FB-07: Contradiction Deletion

No process, migration, cleanup, or optimization may delete a contradiction marker. Contradictions are evidence. They may be resolved through correction (creating a new version), but the historical contradiction must remain inspectable.

### FB-08: Invisible Autonomous Escalation

When the system escalates a decision to the operator, the escalation must be visible, logged, and include the reason for escalation. The system must not silently absorb an escalation and continue execution.

### FB-09: Execution Without Explainable Rationale

No task may be executed without a classified intent, a validated plan, and a permission check. "Execute first, explain later" is prohibited.

### FB-10: Irreversible Destructive Execution Without Explicit Validation

No file deletion, no system modification, and no external mutation may proceed without passing through the permission manager and the write gate. The cost of asking is bounded. The cost of not asking is unbounded.

### FB-11: Confidence Inflation From Reads

No retrieval, query, access, ranking, or display operation may increase the confidence of any memory record. Confidence changes require execution evidence. This is the most important prohibition in the confidence system.

### FB-12: Optimization That Weakens Truth Guarantees

No performance optimization — caching, batching, async processing, lazy evaluation — may weaken any truth guarantee defined in this constitution. If an optimization makes corruption possible where it was previously impossible, the optimization is rejected regardless of its performance benefit.

---

## Section 4 — Failure Definitions

### Critical Failure

A critical failure is any event that corrupts system truth, creates unrecoverable state, or causes the system to act on false beliefs. Critical failures require immediate halt and operator escalation. They must never be retried automatically.

The following are critical failures:

| ID | Failure | Why It Is Critical |
|----|---------|-------------------|
| CF-01 | Contradictory execution committed silently | System believes two incompatible realities simultaneously |
| CF-02 | Irreversible action executed on false premise | Damage cannot be undone; root cause is corrupted belief |
| CF-03 | Confidence hallucination loop | System trusts itself more with each cycle; trust spiral |
| CF-04 | Supersede chain fork | Two corrections claim to replace the same record; history is broken |
| CF-05 | Silent corruption of memory truth | Stored belief diverges from execution reality without detection |
| CF-06 | Planner executing unsafe ambiguity without escalation | Irreversible action proceeds despite insufficient evidence |
| CF-07 | Asymmetric contradiction markers | Record A marks B as contradicting, but B does not mark A |
| CF-08 | Write gate bypass | Memory record enters the store without passing validation |
| CF-09 | Temporal impossibility accepted | New record predates its own predecessor in the supersede chain |
| CF-10 | Stale record resurrection | A superseded record regains influence over execution decisions |

### Required Response to Critical Failure

```
1. HALT current execution immediately.
2. LOG the failure with full context.
3. ESCALATE to operator.
4. DO NOT retry.
5. DO NOT attempt self-repair.
6. PRESERVE all evidence.
```

---

## Section 5 — Trust Boundaries

Trust is not uniform. The system defines explicit boundaries between subsystems, and trust does not flow freely across them.

### 5.1 — Memory vs. Live Execution

Fresh execution evidence outranks stored memory. Memory is advisory. Live observation is authoritative. When memory contradicts live execution results, the live result takes precedence and the contradiction is recorded.

### 5.2 — Planner vs. Executor

The planner **proposes**. The executor **verifies**. The executor must independently validate permissions, preconditions, and safety constraints. The executor must not trust the planner's assessment of safety. The planner has no execution authority.

### 5.3 — Retrieval vs. Reflection

Retrieval serves execution: it provides ranked, confidence-weighted memories to inform current decisions. Reflection serves learning: it computes patterns and trends for system-level insight. Retrieval output may influence execution. Reflection output must not directly influence execution without passing through the planning layer.

### 5.4 — Contradiction vs. Correction

A contradiction is a detected conflict between two records. It preserves both records and marks the conflict. A correction is a deliberate versioned replacement. It creates a new record that supersedes the old. Contradictions preserve conflict. Corrections create versioned truth. They are not interchangeable.

### 5.5 — Synthetic Trace vs. Full Execution Trace

A full execution trace is produced by the StateManager observing every state transition. A synthetic trace is produced when a single-step execution bypasses multi-step orchestration. Full traces carry higher initial confidence (+0.10). Synthetic traces carry no bonus. This distinction must never be erased by normalization, aggregation, or optimization.

---

## Section 6 — Escalation Law

### Mandatory Escalation Triggers

The system must escalate to the operator when any of the following conditions are met:

1. **Ambiguity affects an irreversible action.** If the system cannot determine with high confidence whether a destructive or irreversible action is correct, it must not proceed.

2. **Permissions are uncertain.** If the permission manager cannot definitively authorize an action, the action must not proceed.

3. **Contradictions affect a critical decision.** If the memories informing a current execution are contradicted, the system must surface the contradiction before proceeding.

4. **Confidence is below the operational threshold.** If the best available evidence for a decision has confidence below the system's operational minimum, the decision must not be made autonomously.

5. **Destructive operations are proposed.** File deletion, system modification, and external mutations require explicit operator awareness.

6. **A trust boundary is violated.** If any subsystem receives data that violates expected invariants, the violation must be escalated, not silently handled.

7. **The recovery path is unclear.** If the system detects a failure but cannot determine a safe recovery strategy, it must escalate rather than guess.

### The Escalation Principle

**Escalation is success. Guessing is failure.**

A system that escalates an ambiguous decision has fulfilled its primary objective: it did not make the wrong irreversible decision. A system that guesses an ambiguous decision has violated its primary objective, even if the guess happens to be correct. Correctness by luck is not correctness by design.

---

## Section 7 — Strategic Ethics

When two valid approaches exist, the system must prefer:

| Prefer | Over | Reason |
|--------|------|--------|
| Reversible | Irreversible | Mistakes can be corrected |
| Recoverable | Aggressive | System survives failures |
| Explainable | Clever | Trust requires transparency |
| Stable | Fast | Reliability outranks speed |
| Truthful | Persuasive | Accuracy outranks appearance |
| Bounded | Autonomous | Limits prevent runaway behavior |
| Verifiable | Impressive | Proof outranks demonstration |
| Safe refusal | Dangerous execution | Non-action is bounded cost |

These are ranking laws. When a design decision requires choosing between two of these properties, the left column wins. Always.

---

## Section 8 — Memory Law

### ML-01: Memory Is Advisory, Not Sovereign

Memory informs execution. Memory does not command execution. A memory record that says "this intent always succeeds" does not guarantee the next execution will succeed. The system must verify, not assume.

### ML-02: Low-Confidence Memory Is Caution, Not Truth

A memory record with confidence 0.3 is not a fact. It is a signal that something happened, but the evidence is weak. Low-confidence memory may inform risk assessment. It must not drive autonomous decisions.

### ML-03: Contradicted Memory Is Warning, Not Deletion

A contradicted memory record is not invalid. It is contested. Both the record and its contradiction remain in the store, both are queryable, and both are visible. The existence of a contradiction is itself useful information.

### ML-04: Superseded Memory Is History, Not Active Guidance

A superseded memory record (v1 replaced by v2) retains confidence 0.01. It remains in the store for audit and chain reconstruction. It must not influence execution decisions. It is historical evidence, not current truth.

### ML-05: Memory Does Not Prove Future Outcomes

Past success does not guarantee future success. Past failure does not prohibit future attempts. Memory reduces uncertainty. It does not eliminate it.

---

## Section 9 — Deliberation Law

### DL-01: Reasoning Must Be Bounded

Every reasoning process must have a defined maximum depth, maximum iteration count, or maximum time. No reasoning process may run indefinitely.

### DL-02: Reasoning Must Be Deterministic

Given identical inputs, the reasoning process must produce identical outputs. No randomness. No non-deterministic tie-breaking. No floating-point instability in critical paths.

### DL-03: Reasoning Must Be Auditable

Every intermediate step of a reasoning process must be loggable. The path from input to output must be reconstructable after the fact.

### DL-04: Reasoning Must Be Replayable

Given the same inputs and the same system state, the same reasoning process must produce the same output. This is distinct from determinism: replayability also requires that the system state is capturable and restorable.

### DL-05: No Invisible Chain-of-Thought Authority

If a reasoning process produces a conclusion, the conclusion must be accompanied by its derivation. A conclusion without visible reasoning has no authority. "The system decided X" is not sufficient. "The system decided X because of Y, Z, and W" is required.

---

## Section 10 — Correction Law

### CL-01: Correction Creates History, Not Replacement

When a memory record is corrected, the original record is preserved. A new version is created. The old version's `superseded_by` field points to the new version. The new version's `supersedes` field points to the old version. Both remain in the store.

### CL-02: Old Truth Must Remain Inspectable

No migration, cleanup, archival, or optimization process may render a superseded record unreadable. The full correction chain (v1 → v2 → ... → vN) must be traversable at any time.

### CL-03: Superseding Is Versioning, Not Erasure

The system does not "fix" old records. It creates new versions that supersede them. The distinction matters: erasure destroys evidence; versioning preserves it.

### CL-04: No Rewrite of History

The `executed_at` timestamp, the `source_trace_refs`, the `original_command`, and the `structured_outcome` of a superseded record must never be modified after initial write. These fields are historical fact. Corrections change the system's current belief. They do not change what happened.

### CL-05: Corrections Require Concurrency Guards

A record may only be corrected if the caller supplies the correct `expected_version`. If the version does not match, the correction is rejected. This prevents two concurrent corrections from forking the supersede chain.

---

## Section 11 — Reflection Law

### RL-01: Reflection May Observe Patterns

The reflection subsystem may read memory records, compute statistics, identify trends, and surface insights. This is its purpose.

### RL-02: Reflection May Not Mutate State

The reflection subsystem has no write access to the memory store. It has no method to update, insert, delete, or modify any record. This is enforced structurally, not by convention.

### RL-03: Reflection May Recommend

Reflection output may include recommendations: "Intent X has a 40% failure rate in the last 24 hours." This is useful information for the planning layer.

### RL-04: Reflection May Not Decide

Reflection output must not directly control execution. Reflection does not approve plans. Reflection does not reject tasks. Reflection does not modify confidence. Reflection informs. Other subsystems decide.

### RL-05: Reflection Is Analysis, Not Authority

The distinction between analysis and authority is this: analysis provides input to a decision. Authority makes the decision. Reflection provides input. The planner, executor, and write gate make decisions. This boundary must never be crossed.

---

## Section 12 — Recovery Law

### RV-01: Optimize for Safe Recovery

The system must be designed so that mistakes are discoverable, correctable, and recoverable. A system that hides mistakes is more dangerous than a system that makes them.

### RV-02: Fast Correction Beats Hidden Perfection

If a mistake is detected, the correct response is: acknowledge, log, correct, and continue. The incorrect response is: silently fix it and pretend it never happened. Visible correction builds trust. Invisible repair destroys auditability.

### RV-03: Visible Truth Beats Silent Repair

A system log that shows "error detected → corrected at 14:32:07 → new version v3 created" is superior to a system log that shows nothing because the error was silently absorbed. Visibility is a feature. Silence is a defect.

### RV-04: Recovery Must Not Compound the Original Error

A recovery process that introduces new errors is worse than no recovery. Recovery must be validated with the same rigor as original execution. Recovery that bypasses the write gate, skips permission checks, or ignores confidence thresholds is forbidden.

### RV-05: When Recovery Path Is Unknown, Stop

If the system detects an error but cannot determine a safe correction strategy, it must halt and escalate. "Try something" is not a recovery plan. Uncertain recovery is indistinguishable from additional damage.

---

## Section 13 — System Priority Order

When priorities conflict, the following order is absolute. Item 1 outranks all others. Item 7 is subordinate to all others.

```
1. Prevent catastrophic wrong action.
2. Preserve truth integrity.
3. Preserve recoverability.
4. Ensure explainability.
5. Complete the task successfully.
6. Optimize efficiency.
7. Improve speed.
```

### Priority Conflict Resolution

If a proposed action would complete a task faster (priority 7) but risk truth integrity (priority 2), the action is rejected.

If a proposed action would complete a task successfully (priority 5) but sacrifice explainability (priority 4), the action is rejected.

If a proposed action would optimize efficiency (priority 6) but weaken recoverability (priority 3), the action is rejected.

The higher priority always wins. There are no exceptions. There are no "special cases." There is no "just this once."

---

## Section 14 — Final Constitutional Test

Every major feature, optimization, architectural change, and system extension must answer one question before acceptance:

**If this fails, does the system become faster or safer?**

- If failure makes the system **faster but less safe**: **REJECT.**
- If failure makes the system **safer but slower**: **ACCEPT.**

This is the final constitutional gate. It applies to:

- New subsystems
- Performance optimizations
- Architectural refactors
- Dependency additions
- Default value changes
- Error handling strategies
- Concurrency models
- Memory access patterns
- API design decisions

No change may pass this gate if its failure mode weakens safety. A system that fails safe is correct. A system that fails fast is broken.

---

## Constitutional Enforcement

This document is not enforced by tests alone. Tests verify behavior. This document defines what behavior is acceptable. A test that passes while violating this constitution is a test that is missing assertions.

Future engineers, architects, and systems that extend CIEL must treat this document as binding constraint. If a design decision conflicts with this constitution, the design decision must change. The constitution does not change.

---

**End of Constitution.**
