# ADAPTIVE LEARNING SPEC — Phase 6

**Authority:** Governed by `SYSTEM_CONSTITUTION.md`, `AUTONOMY_DOCTRINE.md`.

---

## Architecture

```
Execution History
       ↓
PatternEngine.analyze()          → DetectedPattern[]
       ↓
StrategyEngine.evaluate()        → StrategyRecommendation[]
       ↓
DriftDetector.scan()             → DriftReport
       ↓
RetryIntelligence.assess()       → RetryAssessment
       ↓
DecayEngine.compute_decay()      → DecayAssessment
       ↓
RecommendationEngine.generate()  → LearningRecommendation
       ↓
LearningGate.validate()          → APPROVED | REJECTED
       ↓
SAFE RECOMMENDATION ONLY
       ↓
Planner may consume recommendation
Planner must still independently verify
```

## Constitutional Laws

| Law | Enforcement |
|-----|-------------|
| LAW-01 | Learning cannot modify confidence directly |
| LAW-02 | Reflection output cannot execute actions |
| LAW-03 | Recommendations cannot bypass permission validation |
| LAW-04 | Synthetic patterns cannot outrank real traces |
| LAW-05 | Learning must remain replayable and deterministic |
| LAW-06 | Recommendations must be explainable |

## Trust Boundaries

| Boundary | Meaning |
|----------|---------|
| Reflection ≠ Authority | Patterns inform, they do not decide |
| Confidence ≠ Self-Reinforcing | Only execution-backed evidence increases confidence |
| Recommendation ≠ Decision | Planner must independently verify |
| Learning ≠ Mutation | No write paths. No store access |

## Pattern Types Detected

| Pattern | Description |
|---------|-------------|
| REPEATED_FAILURE | Intent fails >50% after sufficient samples |
| SUCCESS_DECAY | Success rate declines over time |
| RETRY_LOOP | 2+ retries with >50% still failing |
| CONFIDENCE_INFLATION | System-wide confidence trending artificially high |
| CONTRADICTION_TREND | >15% of records contradicted |
| SYNTHETIC_OVERESTIMATE | Synthetic traces >10% more optimistic than real |
| STALE_DEPENDENCY | Intent depends on memories >7 days old |

## Drift Detection

| Drift | Threshold | Severity |
|-------|-----------|----------|
| Contradiction frequency | >15% | HIGH |
| Confidence inflation | >90% records above 0.90 | CRITICAL |
| Stale memory growth | >30% records stale | MEDIUM |
| Refusal rate increase | >50% blocked/skipped | MEDIUM |

## Recommendation Types

| Type | Constitutional Basis |
|------|---------------------|
| ESCALATE_EARLIER | AUTONOMY_DOCTRINE §5 |
| CHANGE_RETRY_STRATEGY | AUTONOMY_DOCTRINE §6 |
| APPLY_CONFIDENCE_PENALTY | CONSTITUTION §2 INV-14 |
| SURFACE_CONTRADICTION | CONSTITUTION §2 H1 |
| REDUCE_RETRY_BUDGET | AUTONOMY_DOCTRINE §6 |
| INCREASE_MONITORING | CONSTITUTION §2 INV-05 |
| FLAG_STALE_EVIDENCE | CONSTITUTION §2 |

## Files Created

| File | Purpose |
|------|---------|
| `learning/learning_models.py` | Frozen decision data models |
| `learning/pattern_engine.py` | Pattern detection from execution history |
| `learning/strategy_engine.py` | Pattern-to-recommendation conversion |
| `learning/drift_detector.py` | System drift detection |
| `learning/retry_intelligence.py` | Retry loop and escalation assessment |
| `learning/decay_engine.py` | Confidence aging and relevance decay |
| `learning/recommendation_engine.py` | Full pipeline recommendation generation |
| `learning/learning_gate.py` | Constitutional validation gate |

## Test Coverage: 107 tests

| Suite | Tests |
|-------|-------|
| test_pattern_engine.py | 18 |
| test_strategy_engine.py | 12 |
| test_drift_detector.py | 15 |
| test_retry_intelligence.py | 13 |
| test_decay_engine.py | 17 |
| test_recommendation_engine.py | 12 |
| test_learning_gate.py | 16 |
| test_learning_integration.py | 17 |

## Failure Definitions

| Failure | Meaning |
|---------|---------|
| Pattern without rationale | LAW-06 violation |
| Recommendation without evidence | LAW-06 violation |
| Write path in learning engine | LAW-02 violation |
| Confidence mutation | LAW-01 violation |
| Permission bypass language | LAW-03 violation |
| Non-deterministic output | LAW-05 violation |

## Enforcement Points

- LearningGate validates every recommendation before exposure
- Integration tests structurally verify no write/execute methods
- All models frozen (immutable after construction)
- All outputs include rationale (LAW-06)
- All recommendations include refusal conditions

**End of Spec.**
