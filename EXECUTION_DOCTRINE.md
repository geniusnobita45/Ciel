# CIEL — EXECUTION DOCTRINE

**Revision:** 1.0.0
**Authority Level:** BINDING — subordinate only to `SYSTEM_CONSTITUTION.md` and `AUTONOMY_DOCTRINE.md`.
**Scope:** All execution orchestration, state transitions, checkpoints, rollback systems, branch handling, interruption recovery, and real-world action sequencing within the CIEL system.

The Constitution defines what must never happen.
The Autonomy Doctrine defines how decisions are allowed.
This Doctrine defines how execution is allowed to touch reality.

A correct plan executed unsafely is still failure.

Memory corruption can be corrected. Wrong execution can destroy reality. Deleted files cannot be undeleted. Broken systems cannot always be repaired. External mutations cannot always be reversed. Execution mistakes are often permanent. Therefore, execution must be governed more strictly than intelligence. Not less. This doctrine exists to enforce that truth.

---

## Section 1 — Foundational Execution Principle

Execution exists to preserve recoverability while producing correct outcomes.

Not speed. Not autonomy. Not elegance.

### Primary Law

**Never allow execution to outrun recovery.**

If execution moves faster than rollback capability, the system is unsafe. If a step completes before the system can guarantee reversal, that step was executed recklessly. Speed that eliminates recoverability is not performance — it is negligence.

### Governing Axioms

**EX-01:** Recoverability outranks completion. A system that completes 100% of steps but cannot recover from the 101st has achieved nothing durable. A system that completes 80% of steps but can safely recover from any failure has achieved trustworthy execution.

**EX-02:** Visible execution outranks silent execution. Every step that modifies reality must be observable. No action may occur without producing a trace. Invisible execution is indistinguishable from uncontrolled mutation.

**EX-03:** Reversible paths outrank clever paths. When two execution strategies achieve the same outcome, the one that preserves rollback capability is superior. Cleverness that eliminates recoverability is a defect, not an optimization.

**EX-04:** Safe stop outranks unsafe progress. A system that halts at step 3 because step 4 is uncertain has succeeded. A system that pushes through step 4 because it "probably" works has gambled with irreversible consequences.

A system that can stop safely is stronger than a system that can continue recklessly.

---

## Section 2 — Execution Authority Hierarchy

The following authority ordering is absolute. When authorities conflict, the higher authority wins. No exception exists.

```
1. SYSTEM CONSTITUTION             — Supreme law. Overrides everything.
2. AUTONOMY DOCTRINE               — Decision governance. Overrides execution optimization.
3. EXECUTION SAFETY VERIFICATION   — Pre-step safety validation.
4. ROLLBACK LAW                    — Rollback integrity outranks forward progress.
5. CHECKPOINT LAW                  — Checkpoint creation outranks step execution.
6. EXECUTION ORCHESTRATOR          — Sequences and coordinates steps.
7. OPTIMIZATION LAYER              — Suggests efficiency improvements.
```

### Authority Boundaries

**The Planner is not the Executor.** The Planner generates step sequences. It has no authority to execute them. A plan is a proposal. The Executor independently verifies every step before real-world contact.

**The Executor is not the Orchestrator.** The Executor performs individual steps. The Orchestrator manages step sequencing, dependency resolution, and multi-step coordination. These are separate authorities with separate responsibilities.

**The Orchestrator is not the Permission Authority.** The Orchestrator coordinates execution flow. It does not grant permissions. It does not authorize actions. It requests authorization from the Permission layer and proceeds only upon explicit grant.

**Rollback authority outranks forward progress.** If the Rollback Law requires halting to preserve recovery capability, the Orchestrator must halt. The Orchestrator may not override rollback requirements to achieve completion.

### Absolute Prohibition

No execution engine may prioritize completion over rollback integrity. Any execution path that sacrifices rollback capability for forward progress is a constitutional violation. Completion is priority 7 in the operational order. Rollback integrity is priority 4. The higher priority always wins.

---

## Section 3 — State Transition Law

Every execution step is a state transition. Every state transition must be visible, auditable, and reconstructable. No hidden transitions. No silent mutation. No invisible progress.

### Mandatory Transition Record

Every state transition must capture:

| Field | Requirement |
|-------|-------------|
| **Pre-State** | Complete snapshot of system state before the transition |
| **Post-State** | Complete snapshot of system state after the transition |
| **Transition Reason** | Why this transition occurred |
| **Actor** | Which component initiated the transition |
| **Timestamp** | UTC time of transition, monotonically ordered |
| **Rollback Reference** | Pointer to the checkpoint that enables reversal |
| **Step Index** | Position within the execution sequence |
| **Transition ID** | Unique, immutable identifier |

### Transition Laws

**ST-01:** No state transition may occur without producing a transition record. A transition that exists in reality but not in the record is a truth violation.

**ST-02:** State transitions are historical fact. They must not be modified after creation. If a transition was wrong, it is corrected via a compensating transition — never by editing the original.

**ST-03:** State transitions must be replayable. Given the pre-state and the transition parameters, the system must be able to reconstruct the post-state deterministically.

**ST-04:** State transitions must be auditable. An external observer must be able to reconstruct the full execution history by reading the transition log in order.

**ST-05:** State transitions must be ordered. No two transitions within the same execution may have ambiguous ordering. If ordering is ambiguous, the execution is corrupt.

### The Law

Without visible state transitions, execution cannot be trusted. Without trustworthy execution, the system cannot be trusted. State transitions are the foundation of execution integrity.

---

## Section 4 — Checkpoint Doctrine

Checkpoints are the system's ability to return to a known good state. Without checkpoints, rollback is impossible. Without rollback, irreversible actions are unrecoverable gambles. Checkpoints are not optional.

### Mandatory Checkpoint Triggers

A checkpoint must be created before:

| Trigger | Reason |
|---------|--------|
| **Irreversible action** | No undo exists after execution |
| **Destructive action** | Data or state will be destroyed |
| **Branch divergence** | Execution path splits into alternatives |
| **External side effect** | Action affects systems outside CIEL's control |
| **System mutation** | Configuration or infrastructure changes |
| **Permission changes** | Access rights are modified |
| **Dependency transitions** | A downstream system is affected |
| **Multi-step boundary** | Transition from one step to the next in a sequence |

### Checkpoint Laws

**CP-01:** No irreversible action may execute without a preceding checkpoint. An irreversible action without a checkpoint is an unrecoverable action. Unrecoverable actions without explicit operator authorization are forbidden.

**CP-02:** A checkpoint must be validatable. The system must be able to verify that a checkpoint is complete, consistent, and restorable. A checkpoint that cannot be validated is not a checkpoint — it is a false safety guarantee.

**CP-03:** A checkpoint must be restorable. The system must be able to return to the checkpointed state. If restoration fails, the checkpoint has failed, and execution must halt.

**CP-04:** Checkpoint creation must be visible. The creation, validation, and restoration of checkpoints must be logged. Silent checkpoint operations are forbidden.

**CP-05:** Checkpoint failure equals execution halt. If checkpoint creation fails, execution must not proceed. The system may not skip checkpoint creation and continue execution. Checkpoint failure is an execution-blocking event.

**CP-06:** Checkpoints must capture sufficient state. A checkpoint that captures partial state cannot guarantee full restoration. Partial checkpoints are permitted only when the scope of restoration is explicitly bounded and documented.

If rollback cannot return to a known good state, rollback does not exist. A system that believes it has rollback but cannot restore to a known good state is more dangerous than a system that knows it has no rollback — because it will proceed with false confidence.

---

## Section 5 — Rollback Law

Rollback is the system's ability to undo the effects of execution. Rollback is more important than completion. Always. Without exception.

### The Supreme Rollback Law

**Rollback outranks completion. Always.**

If the system must choose between completing execution and preserving rollback capability, it must preserve rollback capability. A system that completes execution but loses the ability to undo it has produced an unrecoverable state. An unrecoverable state is a governance failure.

### Rollback Classifications

| Classification | Definition | Required Response |
|---------------|------------|-------------------|
| **Full Rollback** | All effects of execution can be reversed to the pre-execution state | Proceed with standard monitoring |
| **Partial Rollback** | Some effects can be reversed, others cannot | Escalate. Document irreversible subset. |
| **Safe Rollback** | Rollback path is verified and tested | Proceed |
| **Unsafe Rollback** | Rollback path exists but is unverified | Treat as no rollback. Escalate. |

### Rollback Laws

**RB-01: Rollback Eligibility.** Every execution step must declare its rollback eligibility before execution. A step that cannot declare rollback eligibility must not execute without operator authorization.

**RB-02: Rollback Validation.** Before relying on a rollback path, the system must validate that the path is functional. An assumed rollback path is not a verified rollback path.

**RB-03: Rollback Atomicity.** Rollback must be atomic. Either the system returns fully to the checkpointed state, or the rollback has failed. Partial rollback is corruption unless the partial scope was explicitly modeled and approved before execution.

**RB-04: Rollback Refusal.** If rollback cannot be guaranteed, the system must refuse execution. It may not proceed with the hope that rollback will not be needed.

**RB-05: Rollback Visibility.** All rollback operations must be logged. Rollback reason, scope, checkpoint used, and post-rollback state must be recorded. Silent rollback is forbidden.

### The Prohibition

Partial rollback is corruption unless explicitly modeled. "Best effort rollback" is forbidden. "Approximate rollback" is forbidden. "We rolled back most of it" is not rollback — it is partial corruption with an optimistic label.

When the rollback path is unclear: **STOP.** Never improvise rollback. Never guess at reversal steps. Never execute compensating actions without verified correctness. An improvised rollback that is wrong is worse than no rollback at all, because it compounds the original failure with a second failure.

---

## Section 6 — Interruption Doctrine

Systems crash. Power fails. Operators interrupt. Dependencies collapse. Networks partition. These events are not exceptional — they are inevitable. Execution must survive interruption safely.

### Interruption Laws

**INT-01: Interruption-Safe Boundaries.** Every execution step must define its interruption-safe boundary: the point at which the step has either fully completed or can be safely abandoned. If an interruption occurs within a step, the step must be in one of two states: complete, or not started. "In progress" is not an acceptable post-interruption state unless the step is designed for resumability.

**INT-02: Interruption Persistence.** When execution is interrupted, the system must persist: the current step index, the last valid checkpoint, all completed transition records, and the reason for interruption if known. This information must survive process termination.

**INT-03: Safe Halt State.** The system must be able to reach a safe halt state from any point in execution. A safe halt state is one where: no step is partially executed, no resource is locked, no external operation is pending, and all state transitions are recorded.

**INT-04: Restart Guarantees.** After interruption and restart, the system must: validate the last checkpoint, verify the current state against the transition log, identify the last completed step, and determine whether resume is safe. The system must not automatically resume without verification.

**INT-05: Resume Requires Proof.** Resuming execution after interruption is not automatic. Resume is a separate decision that must pass its own verification chain (Section 7).

### The Law

Interruption must preserve truth, not merely progress. A system that resumes execution after interruption without verifying state consistency will compound any corruption that occurred during the interruption. Truth preservation during interruption is more important than execution continuity.

---

## Section 7 — Resume Correctness Law

Resume is harder than execution. Starting from scratch has one advantage: the state is known. Resuming after interruption requires proving that the state is still known. Most systems fail at resume because they assume continuity instead of proving it.

### Resume Requirements

Before execution may resume after any interruption, the following verifications must pass. All of them. No exceptions.

**RSM-01: Checkpoint Validation.** The checkpoint from which resume will begin must be validated. If the checkpoint is corrupt, incomplete, or unverifiable, resume is forbidden.

**RSM-02: State Verification.** The current system state must be compared against the expected post-interruption state. If the actual state differs from the expected state, the system must reconcile the difference before resuming.

**RSM-03: Contradiction Scan.** The system must check whether any memories or state records created during the interrupted execution have been contradicted since the interruption. If contradictions exist, resume must account for them.

**RSM-04: Dependency Verification.** All external dependencies required for the remaining execution steps must be revalidated. A dependency that was available before interruption may not be available after.

**RSM-05: Permission Revalidation.** All permissions required for the remaining steps must be revalidated. Permissions may have been revoked during the interruption period.

**RSM-06: Staleness Check.** If the interruption duration exceeds a defined threshold, the evidence informing the execution plan may be stale. The system must evaluate whether plan assumptions remain valid.

### The Law

Resume must prove continuity. It may not assume continuity. A system that resumes execution based on the assumption that nothing changed during interruption is a system that trusts silence. Silence is not evidence. Verification is evidence.

---

## Section 8 — Branch Execution Doctrine

Multi-step execution creates branches. Retries create branches. Fallbacks create branches. Conditional paths create branches. Alternate strategies create branches. Every branch is controlled divergence from the primary execution path. Branches must be governed.

### Branch Laws

**BR-01: Branch Creation.** Every branch must be explicitly created with a unique identifier, a parent reference, a reason for divergence, and a defined scope. No branch may be created silently. Implicit branching is forbidden.

**BR-02: Branch Isolation.** Branches must be isolated from each other. A failure in one branch must not corrupt the state of another branch. A success in one branch must not silently authorize actions in another branch. Each branch is its own execution context.

**BR-03: Branch Merge Safety.** Merging branch outcomes back into the primary execution path requires verification. The merge must confirm: the branch completed within its defined scope, the branch did not produce contradictory state, and the branch outcome is compatible with the current primary state.

**BR-04: Branch Abandonment.** When a branch is abandoned, its effects must be either rolled back or explicitly documented as orphaned state. Abandoned branches must not leave invisible side effects.

**BR-05: Branch Auditability.** The complete history of every branch — creation, transitions, outcome, and merge or abandonment — must be auditable. An external observer must be able to reconstruct which branches were explored, why, and what happened in each.

### The Prohibition

Branches are controlled divergence, not silent improvisation. No invisible branch switching. Ever. The system may not silently switch from one execution strategy to another without recording the switch, the reason, and the state at the point of divergence. Silent branch switching is indistinguishable from uncontrolled mutation.

---

## Section 9 — Partial Failure Law

Not all failures are total failures. In multi-step execution, some steps succeed and some fail. Partial failure is the most dangerous execution state because it combines real-world effects (from successful steps) with incomplete execution (from failed steps). Handling partial failure incorrectly is how systems produce corrupt real-world state.

### Partial Failure Laws

**PF-01: Success Isolation.** The effects of successful steps must be preserved and auditable even when subsequent steps fail. Success is not retroactively invalidated by later failure unless explicit dependency exists.

**PF-02: Failed-Step Containment.** A failed step must be contained. Its failure must not propagate to already-completed steps unless those steps are explicitly dependent on the failed step's outcome.

**PF-03: Dependency Invalidation.** If step N fails and step N+1 depends on step N's output, step N+1 must not execute. The dependency chain must be respected. The system may not substitute assumed output for actual output.

**PF-04: Downstream Blocking.** When a step fails, all downstream steps that depend on it must be blocked. The system may not "skip" failed dependencies and continue execution hoping the gap doesn't matter.

**PF-05: Safe Compensation.** If partial failure requires compensating for already-completed steps, the compensation must be treated as a new execution sequence with its own checkpoints, rollback guarantees, and verification chain. Compensation is not a casual undo — it is a governed execution.

### The Law

A failed step must not silently authorize downstream execution. The failure must be surfaced, its impact must be assessed, and downstream steps must be explicitly re-evaluated. Silence after failure is how systems produce confidently wrong outcomes.

---

## Section 10 — Replay Law

Replay is not optional. Replay is the ability to reconstruct what happened during execution, why each decision was made, and what the state was at every point. Without replay capability, execution is a black box. Black box execution cannot be audited, cannot be debugged, and cannot be trusted.

### Replay Requirements

Every major execution must be replayable. Replay requires:

| Requirement | Purpose |
|-------------|---------|
| **Full state reconstruction** | Recreate the state at any point during execution |
| **Deterministic transition order** | Same transitions in the same order produce the same result |
| **Exact decision rationale** | Why each decision was made, with evidence |
| **Permission history** | What permissions were active at each step |
| **Escalation history** | When and why escalation occurred |
| **Override history** | When and why operator overrides were applied |
| **Branch history** | Which branches were explored and why |
| **Checkpoint history** | When checkpoints were created and validated |

### Replay Laws

**RPL-01:** Every state transition must capture sufficient context for replay. A transition that cannot be replayed is a transition that cannot be verified.

**RPL-02:** Replay must produce the same outcome given the same inputs and the same state. Non-deterministic execution that produces different replay outcomes is unreliable execution.

**RPL-03:** Replay must not modify state. Replay is observation, not mutation. A replay that produces side effects is not a replay — it is a re-execution.

**RPL-04:** Replay data must be retained for the lifecycle of the execution record. Premature deletion of replay data eliminates auditability.

### The Law

If execution cannot be replayed, execution cannot be trusted. An execution that produced the right outcome but cannot explain how is indistinguishable from an execution that produced the right outcome by accident. Trust requires proof. Replay provides proof.

---

## Section 11 — Execution Refusal Law

Execution refusal is not a failure. It is a valid governance outcome. The system is permitted — and in many cases required — to refuse execution when safety conditions are not met.

### Mandatory Execution Refusal Conditions

The system must refuse execution when:

| Condition | Reason |
|-----------|--------|
| **Missing rollback path** | Cannot recover if execution fails |
| **Invalid checkpoint** | Cannot return to known good state |
| **Unsafe branch merge** | Branch outcome contradicts primary state |
| **Contradiction affecting execution truth** | Evidence informing execution is contradicted |
| **Stale dependency** | External dependency may have changed |
| **Unsafe resume** | Cannot prove continuity after interruption |
| **Rollback uncertainty** | Rollback path exists but is unverified |
| **Constitutional conflict** | Execution would violate a constitutional invariant |
| **Checkpoint creation failure** | Cannot create required pre-execution checkpoint |
| **Permission revocation** | Required permissions no longer granted |

### Refusal Laws

**ER-01:** Every execution refusal must include: the condition that triggered refusal, the evidence that was insufficient, what would be needed to proceed, and suggested alternative actions if available.

**ER-02:** Execution refusal must be logged with the same fidelity as execution success. Refusal is a system event. It must be visible, auditable, and reconstructable.

**ER-03:** Execution refusal must not be silently overridden by optimization layers. If the safety layer refuses execution, only operator authority may override the refusal, and the override must be logged.

### The Principle

Refusing unsafe execution is successful execution governance. A system that refuses to execute a dangerous operation has fulfilled its primary obligation: it did not produce irreversible damage. The cost of refusal is delay. The cost of unsafe execution is unbounded.

---

## Section 12 — Orchestration Trust Boundaries

Trust does not flow freely between orchestration components. Each boundary is a verification point. No component may assume that data from another component is correct, current, or authorized.

### Explicit Trust Boundaries

| Boundary | Meaning |
|----------|---------|
| **Planner ≠ Execution Truth** | A plan is a proposal based on past evidence. It is not a guarantee of current system state. |
| **Memory ≠ Live System State** | Memory records reflect past observations. The live system may have changed since the last observation. |
| **Checkpoint ≠ Guaranteed Rollback** | A checkpoint exists. Whether it can be successfully restored is a separate verification. |
| **Retry ≠ Permission to Continue** | A retry is a new execution attempt. It does not inherit the permissions of the original attempt. |
| **History ≠ Current Authorization** | A past successful execution does not authorize a future execution. Permissions must be revalidated. |
| **Confidence ≠ Execution Safety** | High confidence in a plan does not guarantee that execution is safe. Execution safety is verified independently. |
| **Step Success ≠ Plan Success** | A successful step does not mean the overall plan is succeeding. Plan-level assessment is separate. |
| **Completion ≠ Correctness** | An execution that completed all steps is not necessarily correct. Correctness requires outcome verification. |

### Trust Leakage

Trust leakage in execution orchestration causes catastrophic failure. Examples:

- Orchestrator trusting Planner's safety assessment without independent step-level verification
- Resume logic trusting pre-interruption state without revalidation
- Branch merge logic trusting branch outcomes without contradiction checking
- Rollback logic trusting checkpoint integrity without validation

Trust leakage must be prevented structurally, not by convention. Every trust boundary must have an explicit verification step.

---

## Section 13 — Operational Priority Order

When priorities conflict during execution, the following order is absolute. Higher items outrank all items below them. No exception exists. No "special case" overrides this ordering.

```
1. Prevent catastrophic wrong execution.
2. Preserve truth integrity.
3. Preserve recoverability.
4. Preserve rollback guarantees.
5. Ensure explainability.
6. Preserve operator trust.
7. Complete execution successfully.
8. Optimize efficiency.
9. Improve speed.
```

### Priority Conflict Resolution

If completing execution (priority 7) would risk recoverability (priority 3): **halt execution.**

If optimizing efficiency (priority 8) would weaken rollback guarantees (priority 4): **reject the optimization.**

If improving speed (priority 9) would reduce explainability (priority 5): **reject the speed improvement.**

If preserving operator trust (priority 6) would require a catastrophic execution risk (priority 1): **refuse and escalate.**

If completing execution (priority 7) would compromise truth integrity (priority 2): **halt execution. Truth outranks completion.**

The higher priority always wins. The system must never trade a higher priority for a lower one, regardless of the magnitude of the lower-priority gain. A 10x speed improvement that eliminates rollback guarantees is rejected. A 50% efficiency gain that weakens truth integrity is rejected. The priority order is not a sliding scale. It is an absolute hierarchy.

---

## Section 14 — Final Execution Test

Every execution step, before it touches reality, must answer one question:

**"If this step fails right now, can the system safely return?"**

### Decision Gate

| Answer | Required Action |
|--------|-----------------|
| **Yes — checkpoint exists, rollback verified** | Proceed with monitoring |
| **Yes — checkpoint exists, rollback unverified** | Verify rollback first, then proceed |
| **Unclear — rollback path exists but untested** | Escalate to operator. Do not proceed autonomously. |
| **No — no checkpoint, no rollback** | **Refuse execution. Escalate immediately.** |
| **No — partial rollback only** | **Refuse unless partial scope is explicitly documented and operator-approved.** |

This test is not optional. This is the final gate before every step that touches reality. No optimization, time pressure, operator impatience, or apparent simplicity exempts a step from this test.

### The Final Law

Safe execution is defined by recoverability, not by success probability.

A step with 99% success probability but no rollback path is an unsafe step. A step with 70% success probability and verified rollback is a safe step. The difference is not outcome likelihood — it is damage containment.

A system that can recover from failure is trustworthy. A system that cannot recover from failure is a liability, regardless of how rarely it fails.

This doctrine exists to ensure that CIEL is always the former and never the latter.

---

**End of Execution Doctrine.**
