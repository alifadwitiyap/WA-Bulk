"""Agent 4: Integration testing."""

from __future__ import annotations

import subprocess
from pathlib import Path


class IntegrationAgent:
    """Agent 4: Integration test runner."""

    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.bugs: list[dict] = []

    def scan(self) -> list[dict]:
        """Run integration tests and capture failures."""
        tests_dir = self.project_root / "tests" / "integration"

        if not tests_dir.exists():
            self.bugs.append({
                "agent": "integration-tests",
                "severity": "low",
                "category": "setup",
                "file": str(tests_dir),
                "line": None,
                "description": "Integration tests directory not found",
            })
            return self.bugs

        try:
            result = subprocess.run(
                ["pytest", str(tests_dir), "-v", "--tb=short"],
                cwd=str(self.project_root),
                capture_output=True,
                text=True,
                timeout=300,
            )

            if result.returncode != 0:
                # Parse test failures
                for line in result.stdout.split("\n"):
                    if "FAILED" in line or "ERROR" in line:
                        self.bugs.append({
                            "agent": "integration-tests",
                            "severity": "high",
                            "category": "test",
                            "file": "",
                            "line": None,
                            "description": line.strip(),
                        })

            if "no tests ran" in result.stdout.lower():
                self.bugs.append({
                    "agent": "integration-tests",
                    "severity": "medium",
                    "category": "test",
                    "file": str(tests_dir),
                    "line": None,
                    "description": "No integration tests found to run",
                })

        except subprocess.TimeoutExpired:
            self.bugs.append({
                "agent": "integration-tests",
                "severity": "medium",
                "category": "test",
                "file": str(tests_dir),
                "line": None,
                "description": "Test run timed out",
            })
        except Exception as e:
            self.bugs.append({
                "agent": "integration-tests",
                "severity": "medium",
                "category": "error",
                "file": str(tests_dir),
                "line": None,
                "description": f"Failed to run integration tests: {e}",
            })

        print(f"Found {len(self.bugs)} integration issues")
        return self.bugs


def main():
    """Entry point for integration agent."""
    project_root = Path(__file__).parent.parent
    agent = IntegrationAgent(project_root)
    issues = agent.scan()

    output_path = project_root / "agents" / "outputs" / "integration_bugs.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    import json
    with open(output_path, "w") as f:
        json.dump(issues, f, indent=2)

    print(f"Report written to: {output_path}")


if __name__ == "__main__":
    main()
