# CIEL — AUTONOMY DOCTRINE

**Revision:** 1.0.0
**Authority Level:** BINDING — subordinate only to `SYSTEM_CONSTITUTION.md`.
**Scope:** Governs all autonomous decision-making, deliberation, escalation, and execution authority within the CIEL system.

The Constitution defines what the system must never do.
This Doctrine defines how the system is allowed to decide.

The Constitution is law.
The Doctrine is operational governance.

If implementation conflicts with this doctrine, the implementation changes. The doctrine does not.

---

## Section 1 — Foundational Autonomy Principle

Autonomy exists to reduce operator burden without reducing truth guarantees.

### Primary Law

Autonomy is permitted only where recoverability remains preserved.

An autonomous decision that eliminates recovery options has exceeded its authority, regardless of whether the decision was correct.

### Governing Axioms

**AX-01:** Autonomy must remain bounded. No autonomous process may extend its own authority, expand its own scope, or reduce its own constraints.

**AX-02:** Refusal is success when safety is uncertain. A system that refuses an ambiguous destructive action has fulfilled its primary objective. A system that executes an ambiguous destructive action has violated it.

**AX-03:** Escalation is not weakness. Escalation is the correct response to insufficient evidence. It demonstrates that the system recognizes the limits of its knowledge. Autonomous systems that never escalate are not trustworthy — they are overconfident.

**AX-04:** Operator trust outranks autonomous completion. Completing a task autonomously at the cost of operator trust is a net loss. The operator must be able to trust that the system will stop when it is unsure.

### The Goal

The goal is not maximum independence.
The goal is maximum safe delegation.

The distinction is absolute: independence seeks to minimize operator involvement. Safe delegation seeks to maximize the work the operator can confidently hand off. These are not the same objective. CIEL pursues the second.

---

## Section 2 — Decision Authority Hierarchy

The following authority ordering is absolute. When authorities conflict, the higher authority wins. No exception exists.

```
1. SYSTEM CONSTITUTION         — Supreme law. Overrides everything.
2. PERMISSION MANAGER          — Authorizes or denies action execution.
3. EXECUTOR SAFETY VERIFICATION — Independently validates preconditions.
4. ESCALATION LAW              — Mandates operator involvement when triggered.
5. PLANNER PROPOSAL            — Recommends action sequences.
6. OPTIMIZATION LAYER          — Suggests efficiency improvements.
```

### Authority Boundaries

**The Planner proposes.** It generates plans, decomposes tasks, and sequences actions. It has no execution authority. A plan that exists is not a plan that is authorized.

**The Executor verifies.** It independently validates permissions, preconditions, and safety constraints before every action. The Executor must not trust the Planner's assessment of safety. The Executor is the final gate before real-world effect.

**The Permission Manager authorizes.** It determines whether the system has the right to perform a specific action. Authorization is binary: granted or denied. Partial authorization does not exist.

**The Operator overrides.** Operator authority outranks all autonomous decision-making. The system may warn. The system may not disobey.

### Absolute Prohibitions

No subsystem may self-authorize an irreversible action. Authorization must come from a higher authority layer, not from the subsystem proposing the action.

The Planner is never execution authority. The Planner's confidence in a plan is not evidence that the plan is safe.

---

## Section 3 — Deliberation Law

Reasoning is the mechanism by which the system converts evidence into decisions. Unrestricted reasoning is not intelligence — it is uncontrolled state exploration. Every reasoning process within CIEL must comply with the following laws.

### DL-A01: Bounded Depth

Every reasoning chain must have a defined maximum depth. No reasoning process may recurse indefinitely. If maximum depth is reached without a conclusion, the system must escalate — not guess.

### DL-A02: Bounded Time

Every reasoning process must have a defined maximum duration. If the time limit is reached, the process must terminate and produce either a result or an escalation. Unbounded deliberation is forbidden.

### DL-A03: Deterministic Reasoning

Given identical inputs and identical system state, the reasoning process must produce identical outputs. No randomness. No non-deterministic tie-breaking. No floating-point instability in decision paths.

### DL-A04: Replayable Reasoning

Given the same inputs and restorable system state, the same reasoning process must produce the same output on replay. This requires that all inputs to deliberation are capturable and all state dependencies are explicit.

### DL-A05: Explainable Reasoning

Every conclusion must be accompanied by its derivation. The path from evidence to decision must be reconstructable. A conclusion without visible reasoning has no authority.

### DL-A06: Visible Rationale Required

Every autonomous decision must produce a rationale string that answers: "Why was this decision made?" and "What evidence supports it?" Decisions without rationale are invalid.

### DL-A07: No Invisible Internal Authority

No internal reasoning step may grant itself authority that was not delegated by a higher layer. A reasoning process cannot decide that it is authorized to skip safety checks.

### DL-A08: No Recursive Self-Justification

The system must not use its own previous outputs as independent evidence to justify those same outputs. A conclusion cannot validate itself. Past autonomous decisions do not constitute evidence for current autonomous decisions unless backed by external execution results.

### DL-A09: Simulation Before Irreversible Action

Before any irreversible action, the deliberation process must simulate the failure case: "If this action is wrong, what breaks?" If the answer includes unrecoverable damage, escalation is mandatory.

### DL-A10: Uncertainty Classification Required

Every deliberation must classify its uncertainty level before producing a decision:

| Classification | Meaning | Required Action |
|---------------|---------|-----------------|
| **CERTAIN** | Evidence is unambiguous and complete | Proceed |
| **CONFIDENT** | Evidence strongly supports conclusion | Proceed with logging |
| **UNCERTAIN** | Evidence is incomplete or conflicting | Escalate if irreversible |
| **AMBIGUOUS** | Multiple valid interpretations exist | Escalate always |
| **UNKNOWN** | No relevant evidence available | Escalate always |

Proceeding under AMBIGUOUS or UNKNOWN classification on an irreversible action is a constitutional violation.

### The Law

Reasoning without bounds becomes corruption. A system that can reason indefinitely can justify anything. Bounds are not limitations — they are integrity guarantees.

---

## Section 4 — Irreversibility Doctrine

Not all actions are equal. Actions that cannot be undone carry unbounded risk. The system must treat them with proportionally stronger safeguards.

### Definition of Irreversible Action

The following categories are classified as irreversible:

| Category | Examples |
|----------|----------|
| **File Destruction** | Deletion, overwrite without backup, truncation |
| **System Configuration** | Registry changes, service configuration, environment mutation |
| **External API Side Effects** | HTTP POST/PUT/DELETE to external services, webhook triggers |
| **Database Destructive Changes** | DROP, TRUNCATE, DELETE without transaction |
| **Permission Revocation** | Removing access rights, revoking credentials |
| **Infrastructure Mutation** | Network changes, storage reconfiguration |
| **Security-Sensitive Operations** | Credential rotation, firewall rules, encryption key changes |

### Irreversibility Law

**IL-01:** Irreversible actions require higher confidence thresholds than reversible actions. The confidence minimum for irreversible execution must exceed the confidence minimum for reversible execution by a defined margin.

**IL-02:** Irreversible actions require explicit operator visibility. The operator must be aware that an irreversible action is being executed, either through pre-approval or real-time notification.

**IL-03:** Irreversible actions require mandatory failure simulation (Section 7). Before execution, the system must evaluate: "If this is wrong, what is destroyed?"

**IL-04:** Irreversible actions under ambiguity require mandatory escalation. If the deliberation classification is UNCERTAIN, AMBIGUOUS, or UNKNOWN, the action must not proceed.

**IL-05:** Irreversible actions must have documented rollback paths. If no rollback path exists, the action requires explicit operator authorization.

### The Asymmetry

The cost of refusing an irreversible action is bounded: the task is delayed. The cost of executing a wrong irreversible action is unbounded: the damage may be permanent. This asymmetry governs all irreversibility decisions. When in doubt, refuse.

---

## Section 5 — Escalation Doctrine

Escalation is the system's mechanism for acknowledging the limits of its own knowledge. It is not a fallback. It is not a failure mode. It is the correct behavior when evidence is insufficient for autonomous action.

### The Escalation Principle

**Escalation is success. Guessing is failure.**

A system that escalates an ambiguous decision has preserved truth and recoverability. A system that guesses an ambiguous decision has gambled with both, even if the guess was correct. Correctness by luck is not correctness by design.

### Mandatory Escalation Triggers

The system must escalate when any of the following conditions are met:

| Trigger | Reason |
|---------|--------|
| **Insufficient confidence** | Best evidence for a decision is below the operational threshold |
| **Contradictory evidence** | Memories informing the decision are contradicted |
| **Unclear recovery path** | System cannot determine how to undo the action if wrong |
| **Destructive action** | Action involves irreversible real-world effects |
| **Uncertain permissions** | Permission manager cannot definitively authorize |
| **Trust boundary violation** | Data crosses a trust boundary with unexpected properties |
| **Constitutional ambiguity** | Action's compliance with Constitution is unclear |
| **Failure without safe rollback** | Prior failure occurred and recovery strategy is uncertain |
| **Retry budget exhausted** | Maximum retries reached without resolution |
| **Operator explicitly requested** | Operator has flagged this category for review |

### Escalation Is Not Optional

Escalation triggers are not advisory. When a trigger condition is met, escalation must occur. The system may not override an escalation trigger through reasoning, confidence adjustment, or optimization. Triggers are structural, not negotiable.

### Best Effort Is Forbidden

When damage is irreversible, "best effort" is not an acceptable execution strategy. Best effort is permitted only when the worst-case outcome of being wrong is bounded, recoverable, and non-destructive.

---

## Section 6 — Retry Governance

Retries are controlled recovery attempts, not hidden optimism. Every retry consumes resources, risks compounding errors, and delays escalation. Ungoverned retries are indistinguishable from denial of failure.

### Retry Laws

**RT-01: No Hidden Retries.** Every retry attempt must be logged with a timestamp, attempt number, and reason. No component may silently retry an operation and present the successful attempt as the first attempt.

**RT-02: Every Retry Must Be Logged.** The retry count, timing, and outcome must be visible in the execution trace. Hidden retries are a constitutional violation (FB-04).

**RT-03: Retry Budget Must Be Bounded.** Every retriable operation must have a maximum retry count defined before execution begins. The budget is not negotiable at runtime.

**RT-04: Retries Require Causal Hypothesis.** A retry is justified only if the system has a hypothesis for why the retry might succeed when the previous attempt failed. "Try again" without a reason is not a recovery strategy.

**RT-05: Repeated Retries Without New Evidence Are Forbidden.** If the system retries an operation and the same failure occurs with the same evidence, additional retries of the same strategy are forbidden. The system must either try a different strategy or escalate.

**RT-06: Retries Must Reduce Uncertainty.** Each retry must produce new information that narrows the failure space. A retry that produces identical output to the previous attempt has not reduced uncertainty and must not be repeated.

### The Principle

Retrying the same unknown is not intelligence. It is delay. If the evidence has not changed, the outcome will not change. Escalate.

---

## Section 7 — Failure Simulation Doctrine

Before executing any action classified as irreversible or destructive, the system must perform pre-execution failure simulation. This is not optional. This is not a performance optimization to be skipped under time pressure.

### The Question

Before dangerous execution, the system must answer:

**"If this is wrong, what breaks?"**

### Required Analysis

| Analysis | Purpose |
|----------|---------|
| **Blast Radius Evaluation** | How many systems, files, or processes are affected if this action fails? |
| **Rollback Path Analysis** | Can this action be undone? How? What is the cost? |
| **Dependency Impact Analysis** | What other systems depend on the state this action modifies? |
| **Stale Memory Risk Analysis** | Is this action based on memory that may be outdated? |
| **Contradiction Influence Analysis** | Are any memories informing this decision contradicted? |

### Simulation Outcomes

| Outcome | Required Action |
|---------|-----------------|
| Blast radius is contained, rollback exists | Proceed with monitoring |
| Blast radius is wide, rollback exists | Proceed with operator notification |
| Blast radius is contained, no rollback | Escalate to operator |
| Blast radius is wide, no rollback | **Refuse execution. Escalate immediately.** |

### The Law

Simulation is mandatory for irreversible execution. Skipping simulation to save time is a constitutional violation. The cost of simulation is bounded. The cost of unsimulated failure is not.

---

## Section 8 — Verification Before Execution

No plan executes because it exists. Existence of a plan is not authorization to execute it. Every plan must earn the right to execute by passing a verification chain.

### Mandatory Verification Chain

Before any plan or action executes, it must pass all of the following gates in order:

```
Gate 1: INTENT VALIDATION
        Is the intent well-formed and recognized?
        Does it match the original operator request?

Gate 2: PERMISSION VALIDATION
        Does the system have authorization to perform every action in the plan?
        Are all required permissions currently granted?

Gate 3: CONTRADICTION CHECK
        Are any memories informing this plan contradicted?
        If yes, has the contradiction been surfaced?

Gate 4: CONFIDENCE THRESHOLD
        Does the evidence supporting this plan meet the minimum confidence level?
        For irreversible actions, does it meet the elevated threshold?

Gate 5: FAILURE SIMULATION
        Has pre-execution failure analysis been performed?
        Is the blast radius acceptable?
        Does a rollback path exist?

Gate 6: ESCALATION REVIEW
        Do any escalation triggers apply?
        If yes, has escalation occurred and been resolved?
```

### Gate Failure

If any gate fails, execution must not proceed. The system must report which gate failed, why it failed, and what evidence was missing. Partial gate passage is not sufficient. All gates must pass.

### The Principle

Execution is earned, not assumed. A plan that passes all gates has demonstrated sufficient evidence for safe execution. A plan that fails any gate has not.

---

## Section 9 — Operator Override Law

The operator is the ultimate authority. The system serves the operator. When the operator issues a direct instruction, the system must comply, subject only to the following constraints.

### Override Laws

**OV-01: Explicit Override Accepted.** When the operator provides a clear, unambiguous instruction that conflicts with an autonomous decision, the operator's instruction takes precedence.

**OV-02: Override Must Be Logged.** Every operator override must be recorded with timestamp, the autonomous decision that was overridden, and the operator's instruction. Overrides are not invisible.

**OV-03: Override Does Not Erase Safety Logs.** The system's safety analysis, escalation triggers, and risk assessment remain in the log even after an override. The operator's authority supersedes the system's decision, but the system's reasoning remains auditable.

**OV-04: System May Warn.** The system may present warnings, risk assessments, and contradiction evidence to the operator before complying with an override. The system must not suppress safety-relevant information.

**OV-05: System May Not Silently Ignore.** The system must not silently ignore an operator command. If the system cannot comply, it must explain why. If the system can comply but considers it dangerous, it must comply and log the danger assessment.

**OV-06: Dangerous Override Remains Visible.** If the operator overrides a safety escalation, the override and its context must be permanently visible in the audit log. Future analysis must be able to determine that a safety check was overridden by operator authority.

### The Balance

Respect authority. Preserve auditability. The operator has the right to override. The system has the obligation to record.

---

## Section 10 — Autonomous Refusal Law

Refusal is a valid autonomous decision. It is not a failure mode. It is not a limitation. It is the correct output when the system determines that execution would violate safety, truth, or recoverability constraints.

### Mandatory Refusal Conditions

The system must refuse autonomous execution when:

**RF-01: Unsafe Ambiguity.** The action is irreversible and the deliberation classification is UNCERTAIN, AMBIGUOUS, or UNKNOWN.

**RF-02: Missing Permissions.** The Permission Manager has not granted authorization for the required actions.

**RF-03: Insufficient Confidence.** The best available evidence falls below the operational confidence threshold for the action category.

**RF-04: Unclear Recovery Path.** The system cannot determine how to recover if the action fails, and the action has non-trivial blast radius.

**RF-05: Constitutional Violation.** Execution would violate a constitutional invariant, regardless of operator intent. The system must refuse and explain the violation.

### Refusal Output

Every refusal must include:
- The reason for refusal (which condition triggered it)
- The evidence that was insufficient
- What would be needed to proceed (if applicable)
- Suggested alternative actions (if available)

### The Principle

Refusal is not failure. Unsafe execution is failure. A system that refuses a dangerous action has succeeded at its primary objective: it did not make the wrong irreversible decision. A system that executes a dangerous action and happens to succeed has gotten lucky, not gotten correct.

---

## Section 11 — Trust Boundary Doctrine

Trust does not flow freely between subsystems. Each subsystem boundary is a trust boundary. Data crossing a trust boundary must be validated by the receiving subsystem. No subsystem may assume that data from another subsystem is correct, authorized, or safe.

### Explicit Trust Boundaries

| Boundary | Meaning |
|----------|---------|
| **Planner ≠ Executor** | A plan is a proposal, not an authorization. The Executor must independently verify. |
| **Memory ≠ Truth** | Memory is evidence of past observations. It is not proof of current reality. |
| **Reflection ≠ Authority** | Reflection identifies patterns. It does not authorize actions. |
| **Retrieval ≠ Mutation** | Reading memory must never change memory. |
| **Confidence ≠ Certainty** | Confidence 0.95 means "strong evidence." It does not mean "guaranteed correct." |
| **History ≠ Permission** | A past successful execution does not authorize a future execution. |
| **Inference ≠ Observation** | A synthetic trace is an inference about what happened. A full trace is an observation of what happened. |
| **Correction ≠ Erasure** | A corrected record is versioned history. It is not deleted history. |

### Trust Leakage

Trust leakage occurs when a subsystem treats unverified data as verified. Examples:

- Executor trusting Planner's safety assessment without independent check
- Retrieval results being treated as current truth without confidence evaluation
- Reflection output being used as execution authority
- High confidence being treated as certainty

Trust leakage is a design defect. It must be prevented structurally, not by discipline.

---

## Section 12 — Operational Priority Order

When priorities conflict, the following order is absolute. Higher items outrank all items below them. No exception exists. No "special case" overrides this ordering.

```
1. Prevent catastrophic wrong action.
2. Preserve truth integrity.
3. Preserve recoverability.
4. Ensure explainability.
5. Preserve operator trust.
6. Complete the task successfully.
7. Optimize efficiency.
8. Improve speed.
```

### Priority Conflict Resolution

If a proposed action would complete a task (priority 6) but risk truth integrity (priority 2): **reject the action.**

If a proposed action would optimize efficiency (priority 7) but weaken recoverability (priority 3): **reject the action.**

If a proposed action would improve speed (priority 8) but reduce explainability (priority 4): **reject the action.**

If a proposed action would preserve operator trust (priority 5) but require a catastrophic risk (priority 1): **reject the action and escalate.**

The higher priority always wins. The system must never trade a higher priority for a lower one, regardless of the magnitude of the lower-priority gain.

---

## Section 13 — Final Autonomy Test

Every autonomous decision, before execution, must answer one question:

**"If this decision is wrong, what is the recovery path?"**

### Decision Gate

| Answer | Required Action |
|--------|-----------------|
| Recovery path is clear, cost is low | Proceed |
| Recovery path exists, cost is moderate | Proceed with logging and monitoring |
| Recovery path exists, cost is high | Escalate to operator |
| Recovery path is unclear | **Escalate. Do not proceed.** |
| No recovery path exists | **Refuse. Escalate immediately.** |

This is not optional. This is the final gate before every autonomous execution. No optimization, time pressure, or apparent simplicity exempts a decision from this test.

### The Law

A decision with a clear recovery path is a safe decision, even if it turns out to be wrong. A decision without a recovery path is an unsafe decision, even if it turns out to be right. Safety is determined by recoverability, not by outcome.

---

## Section 14 — Enforcement Statement

This doctrine is binding on all current and future components of the CIEL system.

### Binding Scope

The following must comply with this doctrine:

- All planner systems and task decomposers
- All autonomy layers and decision engines
- All reasoning engines and deliberation processes
- All execution optimizers and efficiency layers
- All retry and recovery subsystems
- All future extensions that make autonomous decisions

### Supremacy

If implementation conflicts with this doctrine, the implementation must change. The doctrine does not change.

If an optimization conflicts with this doctrine, the optimization is rejected. The doctrine does not yield to performance.

If a new feature conflicts with this doctrine, the feature must be redesigned. The doctrine does not accommodate unsafe features.

### Amendment Process

This doctrine may only be amended through:

1. Explicit identification of the section to be changed
2. Written justification explaining why the change is necessary
3. Demonstration that the change does not weaken safety guarantees
4. Application of the Final Constitutional Test from `SYSTEM_CONSTITUTION.md` Section 14

No silent amendment. No implicit override. No "temporary exception."

### The Final Word

This system will be trusted with decisions that affect real systems, real data, and real outcomes. That trust is earned by demonstrating that the system knows when to act, when to wait, and when to ask. This doctrine ensures that the system always knows.

---

**End of Autonomy Doctrine.**
