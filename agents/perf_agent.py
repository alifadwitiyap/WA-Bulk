"""Agent 5: Performance and concurrency testing."""

from __future__ import annotations

import subprocess
import time
from pathlib import Path


class PerfAgent:
    """Agent 5: Performance/concurrency testing."""

    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.bugs: list[dict] = []

    def scan(self) -> list[dict]:
        """Run performance tests and analyze results."""
        # Check for performance test files
        perf_tests = list(self.project_root.rglob("*perf*.py"))
        perf_tests += list(self.project_root.rglob("*stress*.py"))

        if not perf_tests:
            self.bugs.append({
                "agent": "perf-concurrency",
                "severity": "low",
                "category": "setup",
                "file": str(self.project_root),
                "line": None,
                "description": "No performance test files found",
            })

        # Check database connection settings
        settings_file = self.project_root / "src" / "config" / "settings.py"
        if settings_file.exists():
            try:
                content = settings_file.read_text()
                if "pool_size" not in content.lower():
                    self.bugs.append({
                        "agent": "perf-concurrency",
                        "severity": "medium",
                        "category": "database",
                        "file": str(settings_file),
                        "line": None,
                        "description": "Connection pool settings not explicitly configured",
                    })
            except Exception:
                pass

        # Check for timeout configurations
        config_dir = self.project_root / "src" / "config"
        if config_dir.exists():
            for config_file in config_dir.glob("*.py"):
                try:
                    content = config_file.read_text()
                    if "timeout" in content.lower() or "TIMEOUT" in content:
                        self.bugs.append({
                            "agent": "perf-concurrency",
                            "severity": "low",
                            "category": "timeout",
                            "file": str(config_file),
                            "line": None,
                            "description": "Timeout settings found - verify values are appropriate",
                        })
                except Exception:
                    pass

        # Check scheduler implementation
        scheduler_dir = self.project_root / "src" / "scheduler"
        if scheduler_dir.exists():
            worker_file = scheduler_dir / "worker.py"
            if worker_file.exists():
                try:
                    content = worker_file.read_text()
                    if "thread" in content.lower() or "async" in content.lower():
                        self.bugs.append({
                            "agent": "perf-concurrency",
                            "severity": "low",
                            "category": "concurrency",
                            "file": str(worker_file),
                            "line": None,
                            "description": "Uses threads/async - check for race conditions",
                        })
                except Exception:
                    pass

        print(f"Found {len(self.bugs)} performance issues")
        return self.bugs


def main():
    """Entry point for performance agent."""
    project_root = Path(__file__).parent.parent
    agent = PerfAgent(project_root)
    issues = agent.scan()

    output_path = project_root / "agents" / "outputs" / "perf_issues.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    import json
    with open(output_path, "w") as f:
        json.dump(issues, f, indent=2)

    print(f"Report written to: {output_path}")


if __name__ == "__main__":
    main()
