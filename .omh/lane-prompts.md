# Multi-Agent Bug Hunting System

## Phase TODO

1. [X] **lanes_defined** - All 5 agent prompts written (completed)
2. [ ] **orchestrator_impl** - Orchestrator implementation
3. [ ] **static_audit_impl** - Static analysis agent (Ruff/Bandit)
4. [ ] **coverage_impl** - Test coverage agent
5. [ ] **ui_qa_impl** - Streamlit UI testing agent
6. [ ] **integration_impl** - Integration test agent
7. [ ] **perf_impl** - Performance/concurrency agent
8. [ ] **integration_verification** - All tests pass after implementation

---

## Lane 1: Orchestrator

**TASK:** Implement orchestrator core (spawn, aggregate, report)

**DELIVERABLE:** `agents/orchestrator.py` (done - ready to implement)

**SCOPE:**
- Agent spawning with timeout control
- Result aggregation with deduplication
- Report generation (Markdown)

**VERIFY:**
```bash
python -m agents.orchestrator --dry-run
```

**STOP WHEN:**
- Command runs without import errors
- 5 agent tasks dispatched (mocked)
- Results aggregated to dict

---

## Lane 2: Static Audit Agent

**TASK:** Implement static code analysis agent

**DELIVERABLE:** `agents/static_audit.py`

**SCOPE:**
- Ruff integration (PEP8, simple bugs)
- Bandit integration (security vulnerabilities)
- Output to `agents/outputs/static_bugs.json`

**VERIFY:**
```bash
python -m agents.static_audit --run
```

**STOP WHEN:**
- Scans `src/` directory
- Finds 0+ issues (even if none)
- Writes JSON output

---

## Lane 3: Coverage Agent

**TASK:** Implement test coverage analysis agent

**DELIVERABLE:** `agents/coverage_agent.py`

**SCOPE:**
- Parse `coverage.xml` or pytest coverage
- Identify branches with 0% coverage
- Flag critical paths (job flow, payment, etc.)
- Output to `agents/outputs/coverage_gaps.json`

**VERIFY:**
```bash
python -m agents.coverage_agent --run
```

**STOP WHEN:**
- Runs pytest with coverage (if needed)
- Identifies untested functions
- Writes JSON output

---

## Lane 4: UI QA Agent

**TASK:** Implement Streamlit UI testing agent

**DELIVERABLE:** `agents/ui_qa.py`

**SCOPE:**
- Page navigation validation
- Session state checks
- Form flow testing
- Output to `agents/outputs/ui_issues.json`

**VERIFY:**
```bash
python -m agents.ui_qa --run
```

**STOP WHEN:**
- Launches Streamlit app (headless)
- Navigates all pages
- Captures navigation errors

---

## Lane 5: Integration Agent

**TASK:** Implement integration test agent

**DELIVERABLE:** `agents/integration_agent.py`

**SCOPE:**
- Test OpenWA webhook integration
- Test database transactions
- Test file parsing
- Output to `agents/outputs/integration_bugs.json`

**VERIFY:**
```bash
pytest tests/integration/ --agent-mode
```

**STOP WHEN:**
- Integration tests run
- Failures captured with context
- JSON report written

---

## Lane 6: Performance Agent

**TASK:** Implement performance/concurrency agent

**DELIVERABLE:** `agents/perf_agent.py`

**SCOPE:**
- Multi-job concurrency stress test
- Memory leak detection
- Database connection pool testing
- Output to `agents/outputs/perf_issues.json`

**VERIFY:**
```bash
python -m agents.perf_agent --stress --duration 60
```

**STOP WHEN:**
- Stress test completes
- Memory/CPUs reported
- Issues logged

---

## Integration Verification

**COMMAND:**
```bash
pytest tests/ -x
```

**EXPECTED:** All tests pass (original + new agent tests)

**ARTIFACT:** `agents/outputs/merged_report.md`
