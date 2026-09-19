"""Agent 1: Static code analysis using Ruff and Bandit."""

from __future__ import annotations

import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class ScanConfig:
    """Configuration for static analysis agent."""
    include_patterns: list[str]
    exclude_patterns: list[str]
    max_issues: int


class StaticAuditAgent:
    """Agent 1: Static code analysis."""

    def __init__(self, config: ScanConfig, project_root: Path):
        self.config = config
        self.project_root = project_root
        self.bugs: list[dict] = []

    def find_files(self) -> list[Path]:
        """Find all Python files to analyze."""
        files: list[Path] = []
        for pattern in self.config.include_patterns:
            for f in self.project_root.rglob(pattern):
                if not any(f.match(p) for p in self.config.exclude_patterns):
                    if f.suffix == ".py":
                        files.append(f)
        return files

    def run_ruff(self, files: list[Path]) -> list[dict]:
        """Run Ruff for PEP8 and simple bug detection."""
        results: list[dict] = []
        if not files:
            return results

        # Run ruff check on files
        try:
            cmd = ["ruff", "check", "--output-format", "json"]
            cmd.extend(str(f) for f in files[:50])  # Limit to first 50 files

            result = subprocess.run(
                cmd,
                cwd=str(self.project_root),
                capture_output=True,
                text=True,
                timeout=300,
            )

            if result.returncode == 0 and result.stdout.strip():
                try:
                    issues = json.loads(result.stdout)
                    for issue in issues:
                        results.append({
                            "agent": "static-audit",
                            "severity": self._severity_from_code(issue.get("code", "")),
                            "category": "ruff",
                            "file": issue.get("filename", ""),
                            "line": issue.get("location", {}).get("row"),
                            "description": issue.get("message", ""),
                            "evidence": {"code": issue.get("code")},
                        })
                except json.JSONDecodeError:
                    pass
        except subprocess.TimeoutExpired:
            pass
        except Exception:
            pass

        return results

    def run_bandit(self, files: list[Path]) -> list[dict]:
        """Run Bandit for security vulnerability detection."""
        results: list[dict] = []
        if not files:
            return results

        try:
            cmd = ["bandit", "-f", "json", "-o", "-"]
            cmd.extend(str(f) for f in files[:50])

            result = subprocess.run(
                cmd,
                cwd=str(self.project_root),
                capture_output=True,
                text=True,
                timeout=300,
            )

            if result.returncode in (0, 1):  # 1 means issues found
                try:
                    issues = json.loads(result.stdout)
                    for issue in issues.get("results", []):
                        results.append({
                            "agent": "static-audit",
                            "severity": "high" if self._is_security_critical(issue) else "medium",
                            "category": "security",
                            "file": issue.get("filename", ""),
                            "line": issue.get("linenum"),
                            "description": issue.get("issue_text", ""),
                            "evidence": {"code": issue.get("issue_code"), "severity": issue.get("issue_severity")},
                        })
                except json.JSONDecodeError:
                    pass
        except subprocess.TimeoutExpired:
            pass
        except Exception:
            pass

        return results

    def _severity_from_code(self, code: str) -> str:
        """Convert Ruff error code to severity."""
        if code.startswith(("S", "E402", "E70")):
            return "high"
        if code.startswith(("E", "F", "W")):
            return "medium"
        return "low"

    def _is_security_critical(self, issue: dict) -> bool:
        """Check if Bandit issue is security critical."""
        critical_codes = ["B101", "B102", "B301", "B308", "B401"]
        return issue.get("issue_code", "") in critical_codes

    def scan(self) -> list[dict]:
        """Run static analysis and return all findings."""
        files = self.find_files()
        print(f"Scanning {len(files)} Python files...")

        ruff_bugs = self.run_ruff(files)
        bandit_bugs = self.run_bandit(files)

        all_bugs = ruff_bugs + bandit_bugs

        # Limit to max_issues
        if len(all_bugs) > self.config.max_issues:
            all_bugs = all_bugs[:self.config.max_issues]

        print(f"Found {len(all_bugs)} issues")
        return all_bugs


def main():
    """Entry point for static audit agent."""
    config = ScanConfig(
        include_patterns=["*.py"],
        exclude_patterns=["venv/*", ".venv/*", "__pycache__/*", "*.egg-info/*"],
        max_issues=100,
    )
    project_root = Path(__file__).parent.parent
    agent = StaticAuditAgent(config, project_root)

    issues = agent.scan()
    output_path = project_root / "agents" / "outputs" / "static_bugs.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w") as f:
        json.dump(issues, f, indent=2)

    print(f"Report written to: {output_path}")


if __name__ == "__main__":
    main()
