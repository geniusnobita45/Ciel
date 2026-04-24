# PRODUCTION RUNTIME SPEC — Phase 10

**Authority:** Governed by `SYSTEM_CONSTITUTION.md`, `AUTONOMY_DOCTRINE.md`, `EXECUTION_DOCTRINE.md`, `MULTI_AGENT_ORCHESTRATION_SPEC.md`, `EXECUTION_CONNECTOR_SPEC.md`.

---

## Architecture

```
Objective → Phase 9 Orchestration → Connector Governance (Phase 8)
   ↓
Production Runtime Layer
   ├── Real Connector Runtime (8 connectors)
   ├── Vault Engine (credential isolation)
   ├── Local LLM Router (deterministic routing)
   ├── Vector Memory Engine (semantic recall)
   ├── Deployment Runtime (localhost deployment)
   ├── Snapshot / Rollback Engine (real checkpoints)
   ├── Local Service Supervisor (health + crash prediction)
   └── Runtime Drift Detector (environment monitoring)
   ↓
Recovery Hooks (Phase 7) → Permanent Audit + Replay
```

## Constitutional Laws

| Law | Enforcement |
|-----|-------------|
| LAW-01 | Simulation ends here. Fake execution = violation. |
| LAW-02 | Vault is sacred. Credentials never in memory/logs/audit/prompts. |
| LAW-03 | Destructive reality requires verified recovery (snapshot + rollback). |
| LAW-04 | Local-first. Remote requires explicit justification. |
| LAW-05 | Runtime must be observable. Invisible daemons forbidden. |
| LAW-06 | Model routing deterministic, explainable, auditable. |
| LAW-07 | Deployment requires reversibility. Launch ≠ safe. |
| LAW-08 | Runtime drift must be detected. Never silent tolerance. |
| LAW-09 | Production failure invokes constitutional recovery. Blind retry forbidden. |

## Production Connectors

| Connector | Real Implementation |
|-----------|-------------------|
| Filesystem | os + shutil operations. Quarantine-first. |
| Shell | subprocess with allowlist/blocklist. Timeout. |
| Browser | Navigate/extract/fill/submit with operator gate. |
| Process | psutil inspection. Unknown kill = escalation. |
| Email | Classify/draft/send. Send requires operator. |
| API | urllib with retry governance. |
| Scheduler | Task registry. Invisible forbidden. |
| Watcher | Real filesystem monitoring. Detection ≠ authorization. |

## Core Engines

| Engine | Purpose |
|--------|---------|
| **Vault** | Encrypted storage, scoped tokens, TTL, leak detection, revocation |
| **Model Router** | Capability → local model. Deterministic. Fallback. Audit. |
| **Vector Memory** | Semantic search, provenance, confidence ranking, deduplication |
| **Deployment** | Localhost deployment. Consensus + rollback + replay required. |
| **Snapshot** | Filesystem/environment/config checkpoints. Validation + restore. |
| **Supervisor** | Service registration, health monitoring, crash prediction |
| **Drift Detector** | Package/env/Python/model/permission drift. Escalation. |
| **Production Audit** | Permanent records. Completeness validation. Simulation leak detection. |

## Test Coverage: 225 tests

| Suite | Tests |
|-------|-------|
| test_filesystem_runtime.py | 16 |
| test_shell_runtime.py | 14 |
| test_browser_runtime.py | 9 |
| test_process_runtime.py | 6 |
| test_email_runtime.py | 9 |
| test_api_runtime.py | 5 |
| test_scheduler_runtime.py | 7 |
| test_watcher_runtime.py | 6 |
| test_vault_engine.py | 14 |
| test_model_router.py | 18 |
| test_vector_engine.py | 14 |
| test_deployment_engine.py | 11 |
| test_snapshot_engine.py | 12 |
| test_service_supervisor.py | 13 |
| test_runtime_drift_detector.py | 16 |
| test_production_audit.py | 10 |
| test_production_integration.py | 18 |
| test_production_constitutional.py | 40 (all 9 laws verified) |

## Integration Cases Verified

| Case | Description | Result |
|------|-------------|--------|
| 1 | Real local deployment | ✅ |
| 2 | Rollback after failure | ✅ |
| 3 | Vault prevents credential leakage | ✅ |
| 4 | Model router selects correct model | ✅ |
| 5 | Vector engine retrieves historical code | ✅ |
| 6 | Filesystem destructive blocked without snapshot | ✅ |
| 7 | Browser form requires operator | ✅ |
| 8 | Shell dangerous command refused | ✅ |
| 9 | Drift detection escalates | ✅ |
| 10 | Crash prediction before failure | ✅ |
| 11 | Recovery chain invoked | ✅ |
| 12 | Audit completeness blocks execution | ✅ |

**End of Spec.**
