# AUTONOMOUS EXECUTION SPEC — Phase 5

**Authority:** Governed by `SYSTEM_CONSTITUTION.md` and `AUTONOMY_DOCTRINE.md`.

---

## Architecture

```
Planner Proposal
       ↓
ActionClassifier.classify()     → RiskClass, thresholds, rationale
       ↓
ExecutionGate.evaluate()        → 7-gate verification chain
       ├── Gate 1: Intent Validation
       ├── Gate 2: Permission Validation    ← PermissionRouter
       ├── Gate 3: Contradiction Check
       ├── Gate 4: Confidence Threshold
       ├── Gate 5: Failure Simulation       ← SafetySimulator
       ├── Gate 6: Escalation Review        ← EscalationEngine
       └── Gate 7: Constitutional Check
       ↓
ExecutionDecision (allowed | refused | escalated | blocked)
```

## Risk Classes

| Class | Min Confidence | Examples |
|-------|---------------|----------|
| SAFE_READ_ONLY | 0.50 | system_info, file_reader |
| REVERSIBLE | 0.75 | file_organizer, file_copier |
| PERMISSION_SENSITIVE | 0.90 | permission_changer |
| EXTERNAL_SIDE_EFFECT | 0.90 | webhook_sender |
| IRREVERSIBLE | 0.92 | config_writer |
| DESTRUCTIVE | 0.95 | file_deleter, directory_cleaner |

## Escalation Triggers (9)

1. Insufficient confidence (< 0.60)
2. Contradictory evidence (≥ 1 contradiction)
3. Unclear recovery path
4. Destructive action
5. Uncertain permissions
6. Retry budget exhausted
7. Operator requested review
8. Irreversible + uncertain/ambiguous/unknown
9. Simulation requires escalation

## Refusal Codes

| Code | Condition |
|------|-----------|
| RF-01 | Irreversible + UNCERTAIN/AMBIGUOUS/UNKNOWN |
| RF-02 | Permission denied |
| RF-03 | Confidence below threshold |
| RF-04 | Irreversible + no recovery path |
| RF-05 | Safety simulation failed |

## Files Created

| File | Purpose |
|------|---------|
| `autonomy/thresholds.py` | Immutable constitutional thresholds |
| `autonomy/decision_models.py` | Frozen decision data models |
| `autonomy/action_classifier.py` | Deterministic risk classification |
| `autonomy/permission_router.py` | Binary permission validation |
| `autonomy/safety_simulator.py` | Pre-execution failure simulation |
| `autonomy/escalation_engine.py` | Mandatory escalation routing |
| `autonomy/refusal_engine.py` | Constitutional refusal (RF-01–RF-05) |
| `autonomy/execution_gate.py` | 7-gate verification chain |

## Test Coverage: 92 tests

| Suite | Tests |
|-------|-------|
| test_action_classifier.py | 13 |
| test_permission_router.py | 10 |
| test_safety_simulator.py | 12 |
| test_escalation_engine.py | 12 |
| test_refusal_engine.py | 12 |
| test_execution_gate.py | 15 |
| test_autonomy_integration.py | 17 |

## Laws Enforced

- AUTONOMY_DOCTRINE §2: Authority hierarchy (planner ≠ executor)
- AUTONOMY_DOCTRINE §4: Irreversibility doctrine (elevated thresholds)
- AUTONOMY_DOCTRINE §5: Mandatory escalation triggers
- AUTONOMY_DOCTRINE §6: Retry governance (bounded budgets)
- AUTONOMY_DOCTRINE §7: Failure simulation before dangerous execution
- AUTONOMY_DOCTRINE §8: 6-gate verification (+ constitutional check = 7)
- AUTONOMY_DOCTRINE §10: Autonomous refusal (RF-01–RF-05)
- AUTONOMY_DOCTRINE §12: Priority order (prevent catastrophe > complete task)

**End of Spec.**
