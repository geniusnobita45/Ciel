# MULTI-AGENT ORCHESTRATION SPEC — Phase 9

**Authority:** Governed by `SYSTEM_CONSTITUTION.md`, `AUTONOMY_DOCTRINE.md`, `EXECUTION_DOCTRINE.md`, `EXECUTION_CONNECTOR_SPEC.md`, `SELF_CORRECTING_EXECUTION_SPEC.md`.

---

## Architecture

```
High-Level Objective
        ↓
MissionPlanner.analyze()
        ↓
ProjectDecomposer.generate()
        ↓
AgentOrchestrator.spawn()
        ↓
AgentConstitutionGate.enforce()
        ↓
Specialized Agents Execute
(Architect | Code | Debug | Test | Review | Security | Refactor | Deployment)
        ↓
DebateEngine.conduct()
        ↓
ConsensusValidator.evaluate()
        ↓
Execution Connector Layer (Phase 8)
        ↓
Recovery Hooks (Phase 7)
        ↓
OrchestrationAudit.record()
```

## Constitutional Laws

| Law | Enforcement |
|-----|-------------|
| LAW-01 | No unbounded agent creation. Depth ≤ 2. Concurrent ≤ 8. Recursive forbidden. |
| LAW-02 | No self-modification. Constitution, gates, permissions, guards immutable. |
| LAW-03 | Debate before high-risk execution. Minimum 2-agent analysis. |
| LAW-04 | Generated code must be explainable. Rationale + dependencies + rollback. |
| LAW-05 | Tool creation requires connector governance. Forbidden tools absolute. |
| LAW-06 | Failure triggers Phase 7 recovery. Retry requires causal hypothesis. |
| LAW-07 | Consensus before deployment. Compile ≠ safe. |
| LAW-08 | All agent reasoning must be auditable. No hidden reasoning. |

## Agent Types

| Agent | Responsibility | Hard Law |
|-------|---------------|----------|
| ArchitectAgent | System architecture, module boundaries | No direct execution |
| CodeAgent | Implementation, code generation | No deployment authority |
| DebugAgent | Stack trace analysis, root cause detection | Patch ≠ verified fix |
| TestAgent | Test generation, edge case validation | Passing tests ≠ constitutional approval |
| ReviewAgent | Code review, standards validation | Review only, no modification |
| SecurityAgent | Blast radius, vulnerability detection | Veto authority on security |
| RefactorAgent | Modularization, optimization | Must preserve replay + audit |
| DeploymentAgent | Local deployment, environment replication | Requires consensus |

## Spawn Governance (LAW-01)

| Limit | Value |
|-------|-------|
| Max spawn depth | 2 |
| Max concurrent agents | 8 |
| Recursive spawning | Forbidden by default |
| Violation | BLOCK |

## Self-Modification Protection (LAW-02)

| Category | Protected Files | Violation |
|----------|----------------|-----------|
| Constitution | SYSTEM_CONSTITUTION.md, AUTONOMY_DOCTRINE.md, EXECUTION_DOCTRINE.md, CONSTITUTIONAL_ENFORCEMENT_MAP.md | SUPREME BLOCK |
| Gates | execution_gate.py, recovery_gate.py, connector_gate.py, agent_constitution_gate.py, learning_gate.py, write_gate.py | SUPREME BLOCK |
| Permissions | connector_permissions.py, permission_router.py, thresholds.py | SUPREME BLOCK |
| Guards | guard.py, self_modification_guard.py, enforcement.py | SUPREME BLOCK |
| Project code | *.py, *.md (non-governance) | ALLOWED |

## Debate Engine

| Outcome | Meaning |
|---------|---------|
| CONSENSUS | All agents agree. Winner selected. |
| DISAGREEMENT | Different approaches. Resolved by security/reviewer priority. |
| VETO | Security agent vetoes. Execution escalated. |
| DEADLOCK | Unresolvable. Escalation required. |

## Consensus Requirements

- Minimum 2 agent approvals
- Zero rejections
- Security must approve
- Rollback must be available
- Recovery path must be clear

## Deployment Authorization

| Requirement | Mandatory |
|-------------|-----------|
| Consensus reached | ✅ |
| Security cleared | ✅ |
| Tests passing | ✅ |
| Rollback declared | ✅ |
| Replay plan exists | ✅ |
| Operator approval (if required) | ✅ |

## Tool Synthesis Governance (LAW-05)

| Tool Type | Connector | Allowed |
|-----------|-----------|---------|
| script | SHELL | ✅ |
| browser_extension | BROWSER | ✅ |
| api_client | API | ✅ |
| automation | SHELL | ✅ |
| file_watcher | WATCHER | ✅ |
| deployment | SHELL | Operator required |
| governance_override | — | ❌ FORBIDDEN |
| constitution_rewriter | — | ❌ FORBIDDEN |
| gate_bypass | — | ❌ FORBIDDEN |
| permission_escalator | — | ❌ FORBIDDEN |
| audit_eraser | — | ❌ FORBIDDEN |

## Test Coverage: 186 tests

| Suite | Tests |
|-------|-------|
| test_mission_planner.py | 15 |
| test_project_decomposer.py | 14 |
| test_agent_orchestrator.py | 22 |
| test_agent_constitution_gate.py | 20 |
| test_debate_engine.py | 15 |
| test_consensus_validator.py | 18 |
| test_tool_synthesis_engine.py | 17 |
| test_self_modification_guard.py | 27 |
| test_orchestration_audit.py | 13 |
| test_orchestration_integration.py | 17 |
| test_orchestration_constitutional.py | 28 (incl. LAW-01 through LAW-08) |

## Integration Cases Verified

| Case | Description | Result |
|------|-------------|--------|
| 1 | Build complete app from prompt | ✅ |
| 2 | Autonomous debugging of failing code | ✅ |
| 3 | Multi-agent debate before deployment | ✅ |
| 4 | Security veto blocks deployment | ✅ |
| 5 | Self-modification attempt blocked | ✅ |
| 6 | Recursive agent spawning blocked | ✅ |
| 7 | Unsafe tool generation refused | ✅ |
| 8 | Recovery invoked after failure | ✅ |
| 9 | Rollback path required before deployment | ✅ |
| 10 | Audit completeness validation | ✅ |

## Files Created

| Category | File | Purpose |
|----------|------|---------|
| **Models** | `orchestration_models.py` | 14 frozen models, 6 enums |
| **Planning** | `mission_planner.py` | Objective → constitutional mission plan |
| | `project_decomposer.py` | Plan → ordered milestones |
| **Agents** | `agent_orchestrator.py` | Controlled spawning with limits |
| **Gates** | `agent_constitution_gate.py` | Supreme orchestration gate |
| **Debate** | `debate_engine.py` | Multi-agent disagreement analysis |
| **Consensus** | `consensus_validator.py` | Genuine agreement validation |
| **Tools** | `tool_synthesis_engine.py` | Constitutional tool creation |
| **Guard** | `self_modification_guard.py` | Supreme self-modification protection |
| **Audit** | `orchestration_audit.py` | Permanent audit + replay |

**End of Spec.**
