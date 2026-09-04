# Test Plan — Bootstrap Repository & Tooling (E1)

## Test Case 1: Folder Structure
- Description: Verify that all required directories exist.
- Steps:
  1. Check existence of directories: src/, tests/, docs/, data/, logs/, scripts/
  2. Check subdirectories under src/: config, domain, services, repositories, integrations, scheduler, webhook, ui, utils
  3. Check subdirectories under tests/: unit, integration, fixtures
- Expected Output: All directories exist.

## Test Case 2: Root Configuration Files
- Description: Verify that pyproject.toml, README.md, .env.example, and app.py exist and have expected content.
- Steps:
  1. Check existence of each file.
  2. For pyproject.toml: verify it contains dependencies: streamlit, pandas, openpyxl, sqlalchemy, pydantic, python-dotenv, apscheduler, httpx.
  3. For .env.example: verify it matches the example from Section 14 (APP_ENV, APP_TIMEZONE, DATABASE_URL, LOG_LEVEL, OPENWA_BASE_URL, OPENWA_API_KEY, OPENWA_TIMEOUT_SECONDS, WEBHOOK_SECRET, WEBHOOK_PUBLIC_URL, SCHEDULER_POLL_SECONDS, MAX_MESSAGES_PER_MINUTE, MAX_MESSAGES_PER_HOUR, MAX_MESSAGES_PER_DAY, MIN_DELAY_SECONDS, MAX_DELAY_SECONDS, BATCH_SIZE, COOLDOWN_AFTER_CONSECUTIVE_FAILURES, COOLDOWN_SECONDS, MAX_RETRIES, RETRY_BACKOFF_SECONDS, WORKING_HOURS_ENABLED, WORKING_HOURS_START, WORKING_HOURS_END, WORKING_DAYS).
  4. For app.py: verify it can be run with `streamlit run app.py` without error (should show Streamlit UI).
  5. For README.md: verify it contains project overview and instructions.
- Expected Output: All files exist and content matches expectations.

## Test Case 3: Linting, Formatting, Testing Configuration
- Description: Verify that ruff, pytest, and pre-commit are configured.
- Steps:
  1. Run `ruff check .` and expect it to pass (no errors) on the empty project.
  2. Run `pytest tests/` and expect it to collect 0 tests (no tests yet) and exit with code 0.
  3. Verify that pre-commit hooks are configured (optional: check for .pre-commit-config.yaml; if not present, note that it's to be set up in E1.T3).
- Expected Output: ruff check passes, pytest runs without error, pre-commit configuration present or noted as pending.

## Test Case 4: Logging Configuration (Placeholder)
- Description: Logging configuration is to be implemented in E1.T4. For now, note that this test will be performed after logging is set up.
- Steps: N/A
- Expected Output: N/A (to be implemented later)

## Test Case 5: Application Entry Point Runs
- Description: Verify that the Streamlit app can be started.
- Steps:
  1. Run `streamlit run app.py` in the background.
  2. Wait a few seconds for the server to start.
  3. Check that the process is listening on a port (default 8501).
  4. Stop the server.
- Expected Output: Streamlit server starts without error and serves the default page.

## Overall Success Criteria
All test cases pass (or are noted as pending for future tasks). Any blocking issues should be recorded and addressed before moving to next epic.