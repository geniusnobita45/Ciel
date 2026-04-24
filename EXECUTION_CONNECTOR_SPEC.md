# EXECUTION CONNECTOR SPEC — Phase 8

**Authority:** Governed by `SYSTEM_CONSTITUTION.md`, `AUTONOMY_DOCTRINE.md`, `EXECUTION_DOCTRINE.md`, `SELF_CORRECTING_EXECUTION_SPEC.md`.

---

## Architecture

```
Planner
   ↓
ExecutionGate (Phase 5)
   ↓
ConnectorRouter.classify()        → ConnectorClassification
   ↓
ConnectorPermissions.validate()   → ConnectorPermission (GRANTED | DENIED)
   ↓
ConnectorSandbox.verify()         → SandboxVerification
   ↓
ConnectorCheckpoint.create()      → ConnectorCheckpoint (if destructive)
   ↓
ConnectorGate.enforce()           → ALLOW | REFUSE | ESCALATE | BLOCK
   ↓
Specific Connector.execute()      → ConnectorExecutionResult
   ↓
ConnectorReplay.capture()         → ConnectorReplayRecord
   ↓
ConnectorAudit.record()           → ConnectorAuditRecord
   ↓
Recovery Hooks (Phase 7)
```

## Constitutional Laws

| Law | Enforcement |
|-----|-------------|
| LAW-01 | No connector bypass. 9-check gate mandatory. No hidden path. |
| LAW-02 | Connectors are untrusted. Trust verified per action, never inherited. |
| LAW-03 | Destructive actions require checkpoint + rollback + replay + permission. |
| LAW-04 | Credentials never touch general memory. Vault returns references only. |
| LAW-05 | Connector failures invoke Phase 7 recovery chain. No silent retry. |
| LAW-06 | External mutation requires replay. No invisible mutation. |

## Risk Classifications

| Risk Level | Examples | Requirements |
|------------|----------|--------------|
| READ_ONLY | navigate, inspect, classify, backup, watch | Minimal |
| REVERSIBLE_MUTATION | move, copy, rename, draft, schedule | Permission + replay |
| DESTRUCTIVE | delete, terminate, shell execute | Permission + checkpoint + rollback + replay |
| EXTERNAL_MUTATION | send email, submit form, API call, unsubscribe | Permission + checkpoint + rollback + replay + operator |
| CREDENTIAL_ACCESS | retrieve token, store secret | Permission + credential isolation |

## 9-Check Connector Gate

| Check | Purpose |
|-------|---------|
| 1. Connector eligibility | Valid connector type + action |
| 2. Permission scope | Required scope available |
| 3. Destructive classification | Checkpoint/rollback requirements |
| 4. Checkpoint verification | Checkpoint exists for destructive |
| 5. Rollback declaration | Rollback declared for destructive |
| 6. Recovery path | Clear recovery for destructive |
| 7. Replay readiness | Replay capture ready for mutations |
| 8. Credential safety | No credential exposure |
| 9. Sandbox verification | Within sandbox boundaries |

## Connectors

| Connector | File | Hard Law |
|-----------|------|----------|
| Filesystem | `filesystem_connector.py` | Delete = quarantine first. Permanent requires operator. |
| Process | `process_connector.py` | Unknown termination = escalation. Never autonomous kill. |
| Shell | `shell_connector.py` | Allowlisted only. Raw access forbidden. Blocklist enforced. |
| Browser | `browser_connector.py` | Form submission requires intent + destination + operator. |
| Email | `email_connector.py` | Send ≠ Draft. Sending requires operator authority. |
| API | `api_connector.py` | Retry requires causal hypothesis. Retry ≠ repeat. |
| Scheduler | `scheduler_connector.py` | Every task must be visible. Invisible daemon forbidden. |
| Watcher | `watcher_connector.py` | Detection ≠ authorization. Trigger must pass gates. |
| Vault | `vault_connector.py` | Scoped tokens only. Never raw credential exposure. |

## Sandbox Boundaries

| Scope | Enforcement |
|-------|-------------|
| PATH_RESTRICTED | Blocked: C:\Windows, C:\Program Files, /etc, /usr, /bin |
| COMMAND_ALLOWLISTED | Allowed: dir, ls, git, python, pip, npm, etc. Blocked: format, rm -rf, shutdown, regedit |
| BROWSER_SCOPED | Form submission requires intent + destination |
| CREDENTIAL_ISOLATED | Vault operates in isolated scope |

## Trust Boundaries

| Boundary | Meaning |
|----------|---------|
| Connector ≠ Trusted | Every connector untrusted by default |
| Detection ≠ Authorization | Watcher trigger must still pass gates |
| Draft ≠ Send | Draft allowed; send requires operator |
| Retry ≠ Repeat | Retry requires causal hypothesis |
| Background ≠ Invisible | Scheduled tasks must be visible |
| Reference ≠ Credential | Vault returns token references, not raw secrets |

## Audit Guarantees

- Every connector execution produces an audit record
- Missing audit fields = constitutional violation
- ALLOW verdict without execution_result = audit failure
- Destructive action without checkpoint_reference = audit failure
- All records frozen and immutable

## Test Coverage: 180 tests

| Suite | Tests |
|-------|-------|
| test_connector_router.py | 10 |
| test_connector_gate.py | 13 |
| test_connector_permissions.py | 14 |
| test_connector_audit.py | 7 |
| test_connector_checkpoint.py | 9 |
| test_connector_replay.py | 8 |
| test_connector_sandbox.py | 15 |
| test_filesystem_connector.py | 13 |
| test_process_connector.py | 8 |
| test_shell_connector.py | 13 |
| test_browser_connector.py | 9 |
| test_email_connector.py | 8 |
| test_api_connector.py | 6 |
| test_scheduler_connector.py | 6 |
| test_watcher_connector.py | 5 |
| test_vault_connector.py | 11 |
| test_connector_integration.py | 10 |
| test_connector_constitutional.py | 18 |

## Files Created

| Category | File | Purpose |
|----------|------|---------|
| **Governance** | `connector_models.py` | 11 frozen models, 6 enums |
| | `connector_router.py` | Risk classification (29 actions) |
| | `connector_gate.py` | 9-check verification chain |
| | `connector_permissions.py` | Per-action scope validation |
| | `connector_sandbox.py` | Path/command/browser boundaries |
| | `connector_checkpoint.py` | Checkpoint management |
| | `connector_replay.py` | Replay capture + validation |
| | `connector_audit.py` | Permanent audit + completeness |
| **Connectors** | `filesystem_connector.py` | 8 filesystem operations |
| | `process_connector.py` | 3 process operations |
| | `shell_connector.py` | Allowlisted shell execution |
| | `browser_connector.py` | 4 browser operations |
| | `email_connector.py` | 4 email operations |
| | `api_connector.py` | API execution with retry governance |
| | `scheduler_connector.py` | Visible task scheduling |
| | `watcher_connector.py` | Event monitoring |
| | `vault_connector.py` | Credential isolation |

**End of Spec.**
