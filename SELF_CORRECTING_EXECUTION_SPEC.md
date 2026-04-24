# SELF-CORRECTING EXECUTION SPEC — Phase 7

**Authority:** Governed by `SYSTEM_CONSTITUTION.md`, `AUTONOMY_DOCTRINE.md`, `EXECUTION_DOCTRINE.md`.

---

## Architecture

```
Execution Failure
       ↓
FailureClassifier.analyze()       → FailureClassification (8 types)
       ↓
RecoveryPlanner.generate()
       ├── RollbackVerifier.verify()     → RollbackAssessment (4 statuses)
       ├── CompensationEngine.evaluate() → CompensationPlan
       └── Strategy Selection            → RecoveryPlan
       ↓
RecoveryGate.enforce()            → RecoveryDecision
(ALLOW | REFUSE | ESCALATE | BLOCK)
       ↓
RecoveryExecutor.execute()        → RecoveryExecutionResult
       ↓
RecoveryAudit.record()            → RecoveryAuditRecord
```

## Constitutional Laws

| Law | Enforcement |
|-----|-------------|
| LAW-01 | Rollback must be verified before use. Unverified = absent. |
| LAW-02 | Compensation is new execution with full constitutional validation. |
| LAW-03 | Partial recovery must be explicit. Invisible partial rollback = violation. |
| LAW-04 | Recovery must be replayable. All results carry replay data. |
| LAW-05 | Failure cannot silently resume execution. Gate required. |
| LAW-06 | Retry requires new evidence AND causal hypothesis. "Try again" is forbidden. |

## Failure Classifications

| Type | Severity | Recoverable | Retry Eligible |
|------|----------|-------------|----------------|
| TRANSIENT_FAILURE | LOW | Yes | Yes (budget ≤3) |
| DEPENDENCY_FAILURE | MEDIUM | Yes | Yes |
| PERMISSION_FAILURE | HIGH | No | No |
| STATE_DIVERGENCE | HIGH/CRITICAL | Depends | No |
| CONTRADICTION_FAILURE | HIGH | Yes | No |
| ROLLBACK_FAILURE | HIGH | No | No |
| IRREVERSIBLE_DAMAGE | CRITICAL | No | No |
| CONSTITUTIONAL_FAILURE | SUPREME | No | No |

**Unknown failures default upward in severity. Never downward.**

## Rollback Classifications

| Status | Meaning | Required Action |
|--------|---------|----------------|
| VERIFIED_SAFE | Checkpoint valid, restoration tested, dependencies consistent | Proceed |
| PARTIAL_ONLY | Some irreversible actions cannot be rolled back | Escalate with documentation |
| UNVERIFIED | Checkpoint exists but not validated | Treat as no rollback |
| IMPOSSIBLE | No checkpoint exists | Refuse or compensate |

## Recovery Decision Flow

| Condition | Strategy |
|-----------|----------|
| Constitutional failure | ESCALATE (operator mandatory) |
| Irreversible damage | ESCALATE (operator mandatory) |
| Verified rollback available | ROLLBACK |
| Transient + new evidence + hypothesis | RETRY_WITH_EVIDENCE |
| Transient without evidence | ESCALATE |
| Partial rollback | ESCALATE (operator required) |
| No rollback + compensation safer | COMPENSATION |
| No safe path | REFUSE |

## Refusal Conditions (Recovery Gate)

| Trigger | Verdict |
|---------|---------|
| Constitutional failure without operator | BLOCK |
| Irreversible damage without operator | BLOCK |
| No safe recovery path | BLOCK |
| Operator required but not approved | ESCALATE |
| Permissions revoked | REFUSE |
| State unverified | ESCALATE |
| Contradictory state | ESCALATE |
| Invalid checkpoint for rollback | REFUSE |
| Unverified rollback as strategy | REFUSE |

## Trust Boundaries

| Boundary | Meaning |
|----------|---------|
| Rollback ≠ Guaranteed | Declared rollback must be verified |
| Compensation ≠ Shortcut | Compensation is governed execution |
| Retry ≠ Recovery | Retry requires new evidence |
| Partial ≠ Full | Partial rollback must be documented |
| Silence ≠ Success | Hidden continuation is forbidden |

## Files Created

| File | Purpose |
|------|---------|
| `recovery/recovery_models.py` | 8 frozen models (all typed, rationale-bearing) |
| `recovery/failure_classifier.py` | Deterministic failure classification (8 types) |
| `recovery/rollback_verifier.py` | Rollback verification (4 statuses) |
| `recovery/compensation_engine.py` | Compensation evaluation |
| `recovery/recovery_planner.py` | Constitutional recovery strategy generation |
| `recovery/recovery_gate.py` | Supreme recovery enforcement gate |
| `recovery/recovery_executor.py` | Gate-approved recovery execution |
| `recovery/recovery_audit.py` | Permanent audit with completeness validation |

## Test Coverage: 110 tests

| Suite | Tests |
|-------|-------|
| test_failure_classifier.py | 19 |
| test_rollback_verifier.py | 14 |
| test_compensation_engine.py | 11 |
| test_recovery_planner.py | 14 |
| test_recovery_gate.py | 15 |
| test_recovery_executor.py | 12 |
| test_recovery_audit.py | 9 |
| test_recovery_integration.py | 18 |
| test_recovery_constitutional.py | 12 |

## Replay Guarantees

- Every RecoveryExecutionResult includes replay_data
- Every RecoveryAuditRecord captures full decision chain
- All models frozen and deterministic
- Same inputs → same outputs (LAW-05)

## Audit Guarantees

- RecoveryAudit.validate_completeness() enforces record integrity
- Operator overrides require documented reason
- Missing audit fields produce validation failure
- Recovery audit is stronger than execution audit

**End of Spec.**
