# Multi-Agent Bug Hunting System

## Project: WA-Bulk Automated Testing Fleet

---

## Architecture

### Orchestrator (Agent 0)
**Role:** Central coordinator for 5 parallel agents

**Responsibilities:**
- Spawn/dispatch 5 agents concurrently
- Aggregate results into unified bug report
- Detect duplicate/cross-agent findings
- Coordinate test execution order (fast → slow)
- Manage resource limits (timeout, parallelism)

**Handlen:** `orchestrator` → `ultrawork` parallel coordination

### Agent 1: Static Analysis Agent
**Role:** Code-level defect detection

**Handlen:** `static-audit`
**Specializations:**
- Dead code & unreachable paths
- Security vulnerabilities (SQL injection, path traversal)
- Missing error handling
- Input validation gaps
- Type inconsistencies

**Tools:** `ruff`, `bandit`, `pylint` (linting-only)

### Agent 2: Test Coverage Agent
**Role:** Identify untested code paths

**Handlen:** `coverage-analysis`
**Specializations:**
- Branch coverage gaps
- Critical path testing (job submission → sending → reporting)
- Edge case discovery
- Test duplication analysis
- Missing integration tests

**Tools:** `pytest --cov`, `coverage.py`, custom analysis scripts

### Agent 3: Streamlit UI Agent
**Role:** Frontend workflow verification

**Handlen:** `ui-qa`
**Specializations:**
- Page navigation consistency
- Session state leakage
- Form validation gaps
- Sidebar menu functionality
- Dashboard data accuracy
- Job status updates

**Tools:** `playwright`, `streamlit-test`, manual smoke tests

### Agent 4: Integration & API Agent
**Role:** External system interaction testing

**Handlen:** `integration-tests`
**Specializations:**
- OpenWA API integration
- Webhook endpoint handling
- Database transaction integrity
- File upload/parsing
- Scheduled job execution

**Tools:** `pytest`, `httpx`, `responses` (mocks)

### Agent 5: Performance & Concurrency Agent
**Role:** Load and race condition testing

**Handlen:** `perf-concurrency`
**Specializations:**
- Job queue handling under load
- Database connection pooling
- Scheduler timing accuracy
- Memory leaks in long runs
- Concurrent job processing

**Tools:** `locust`, `pytest-timeout`, threading analysis

---

## Execution Plan

### Phase 1: Setup & Initialization
1. Orchestrator spawns 5 agents with unique IDs
2. Each agent reports readiness
3. Orchestrator broadcasts test scope
4. Shared test fixtures loaded

### Phase 2: Parallel Scanning
| Agent | Duration | Output |
|-------|----------|--------|
| Static | 5min | `static_bugs.json` |
| Coverage | 3min | `coverage_gaps.json` |
| UI | 10min | `ui_issues.json` |
| Integration | 8min | `integration_bugs.json` |
| Perf | 15min | `perf_issues.json` |

### Phase 3: Aggregation
1. Orchestrator collects all results
2. Deduplicates (same file/line/bug type)
3. Priority classification (critical/high/medium/low)
4. Generate unified report

### Phase 4: Report
**Format:** `bug_hunt_report.md`
- Executive summary
- Critical bugs (action required)
- High priority (should fix)
- Medium (nice to have)
- Low (cosmetic/debt)

---

## Acceptance Criteria

**Must Have:**
1. All 5 agents can spawn independently
2. Results aggregate within 2 minutes of last agent finishing
3. Report format matches template
4. Priority classification consistent across agents

**Verification Commands:**
```bash
# Test agent spawning
python -m agents.orchestrator --spawn --count 5

# Test report generation
python -m agents.orchestrator --aggregate --output bug_hunt_report.md

# Verify report exists and has content
ls -la bug_hunt_report.md && head -50 bug_hunt_report.md
```

---

## Resource Constraints

- **Max parallelism:** 5 agents
- **Timeout per agent:** 20 minutes
- **Total time target:** 30 minutes max
- **Output directory:** `agents/outputs/`

---

## Handoff Ready

**To Implementation (ultrawork):**
- Agent structure defined
- Integration points specified
- Test harness exists in `tests/unit/`

**To Review:**
- Plan validated against `src/` structure
- Existing tests (`tests/unit/`, `tests/integration/`) accounted for
- No changes to existing tests required (adds new agents only)
