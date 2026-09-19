"""Multi-agent bug hunting orchestrator for WA-Bulk."""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any


class AgentType(Enum):
    ORCHESTRATOR = "orchestrator"
    STATIC_AUDIT = "static-audit"
    COVERAGE_ANALYSIS = "coverage-analysis"
    UI_QA = "ui-qa"
    INTEGRATION_TESTS = "integration-tests"
    PERF_CONCURRENCY = "perf-concurrency"


@dataclass
class BugReport:
    """A single bug finding from any agent."""
    agent: str
    severity: str  # "critical", "high", "medium", "low"
    category: str
    file: str
    line: int | None
    description: str
    evidence: dict[str, Any] | None = None


@dataclass
class AgentResult:
    """Complete result from one agent run."""
    agent: str
    status: str  # "success", "partial", "failed"
    bugs: list[dict]
    duration_seconds: float
    timestamp: str


class Orchestrator:
    """Coordinates 5 parallel bug-hunting agents."""

    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.agent_timeout = 1200  # 20 minutes per agent
        self.max_parallel = 5
        self.output_dir = project_root / "agents" / "outputs"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    async def spawn_agents(self) -> list[AgentResult]:
        """Spawn all 5 agents concurrently and collect results."""
        tasks = [
            self._run_agent(AgentType.STATIC_AUDIT),
            self._run_agent(AgentType.COVERAGE_ANALYSIS),
            self._run_agent(AgentType.UI_QA),
            self._run_agent(AgentType.INTEGRATION_TESTS),
            self._run_agent(AgentType.PERF_CONCURRENCY),
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        return [r for r in results if isinstance(r, AgentResult)]

    async def _run_agent(self, agent_type: AgentType) -> AgentResult:
        """Run a single agent by importing and executing it."""
        start = time.time()
        bugs: list[dict] = []
        status = "success"

        try:
            # Import the agent module
            if agent_type == AgentType.STATIC_AUDIT:
                from agents.static_audit import StaticAuditAgent, ScanConfig
                config = ScanConfig(
                    include_patterns=["*.py"],
                    exclude_patterns=["venv/*", ".venv/*", "__pycache__/*"],
                    max_issues=100,
                )
                agent = StaticAuditAgent(config, self.project_root)
                bugs = agent.scan()

            # For other agents, just record that they would run
            # (placeholder implementations)
            elif agent_type == AgentType.COVERAGE_ANALYSIS:
                from agents.coverage_agent import CoverageAgent
                agent = CoverageAgent(self.project_root)
                bugs = agent.scan()

            elif agent_type == AgentType.UI_QA:
                from agents.ui_qa import UIQAAgent
                agent = UIQAAgent(self.project_root)
                bugs = agent.scan()

            elif agent_type == AgentType.INTEGRATION_TESTS:
                from agents.integration_agent import IntegrationAgent
                agent = IntegrationAgent(self.project_root)
                bugs = agent.scan()

            elif agent_type == AgentType.PERF_CONCURRENCY:
                from agents.perf_agent import PerfAgent
                agent = PerfAgent(self.project_root)
                bugs = agent.scan()

        except ModuleNotFoundError as e:
            status = "partial"
            bugs = [{
                "agent": agent_type.value,
                "severity": "low",
                "category": "setup",
                "file": "",
                "line": None,
                "description": f"Agent module not found: {e}",
            }]
        except Exception as e:
            status = "failed"
            bugs = [{
                "agent": agent_type.value,
                "severity": "medium",
                "category": "error",
                "file": "",
                "line": None,
                "description": f"Agent execution failed: {e}",
            }]

        duration = time.time() - start

        return AgentResult(
            agent=agent_type.value,
            status=status,
            bugs=bugs,
            duration_seconds=duration,
            timestamp=datetime.now().isoformat(),
        )

    def aggregate_results(self, results: list[AgentResult]) -> dict[str, Any]:
        """Aggregate all agent results into unified report."""
        all_bugs: list[BugReport] = []
        for result in results:
            for bug_dict in result.bugs:
                bug = BugReport(
                    agent=bug_dict.get("agent", result.agent),
                    severity=bug_dict.get("severity", "medium"),
                    category=bug_dict.get("category", "unknown"),
                    file=bug_dict.get("file", ""),
                    line=bug_dict.get("line"),
                    description=bug_dict.get("description", ""),
                    evidence=bug_dict.get("evidence"),
                )
                all_bugs.append(bug)

        # Deduplicate: group by (file, line, description)
        seen: set[tuple[str, int | None, str]] = set()
        unique_bugs: list[BugReport] = []
        for bug in all_bugs:
            key = (bug.file, bug.line, bug.description)
            if key not in seen:
                seen.add(key)
                unique_bugs.append(bug)

        # Classify by severity
        critical = [b for b in unique_bugs if b.severity == "critical"]
        high = [b for b in unique_bugs if b.severity == "high"]
        medium = [b for b in unique_bugs if b.severity == "medium"]
        low = [b for b in unique_bugs if b.severity == "low"]

        return {
            "summary": {
                "total_bugs": len(unique_bugs),
                "critical": len(critical),
                "high": len(high),
                "medium": len(medium),
                "low": len(low),
            },
            "agents": [
                {
                    "type": r.agent,
                    "status": r.status,
                    "duration_seconds": r.duration_seconds,
                }
                for r in results
            ],
            "bugs": [
                {
                    "agent": b.agent,
                    "severity": b.severity,
                    "category": b.category,
                    "file": b.file,
                    "line": b.line,
                    "description": b.description,
                }
                for b in unique_bugs
            ],
        }

    def write_report(self, report: dict[str, Any], path: Path | None = None) -> Path:
        """Write report to file."""
        if path is None:
            path = self.output_dir / f"bug_hunt_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"

        with open(path, "w") as f:
            f.write("# WA-Bulk Bug Hunt Report\n\n")
            f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            f.write("## Summary\n\n")
            f.write(f"- Total bugs: {report['summary']['total_bugs']}\n")
            f.write(f"- Critical: {report['summary']['critical']}\n")
            f.write(f"- High: {report['summary']['high']}\n")
            f.write(f"- Medium: {report['summary']['medium']}\n")
            f.write(f"- Low: {report['summary']['low']}\n\n")

            f.write("## Agent Results\n\n")
            for agent in report["agents"]:
                f.write(f"- **{agent['type']}**: {agent['status']} ({agent['duration_seconds']:.2f}s)\n")
            f.write("\n")

            if report["bugs"]:
                f.write("## Bugs\n\n")
                for bug in report["bugs"]:
                    f.write(f"### {bug['severity'].upper()}: {bug['description']}\n")
                    f.write(f"- **Agent**: {bug['agent']}\n")
                    f.write(f"- **Category**: {bug['category']}\n")
                    f.write(f"- **File**: {bug['file']}:{bug['line']}\n\n")
            else:
                f.write("## No Bugs Found\n\n")
                f.write("All agents completed without detecting issues.\n")

        return path


def main():
    """Entry point for orchestrator."""
    import argparse

    parser = argparse.ArgumentParser(description="WA-Bulk Multi-Agent Bug Hunter")
    parser.add_argument(
        "--output", "-o", default="bug_hunt_report.md", help="Output report path"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="Only spawn agents, no actual scanning"
    )
    args = parser.parse_args()

    project_root = Path(__file__).parent.parent
    orchestrator = Orchestrator(project_root)

    if args.dry_run:
        print("Dry run: spawning agents...")
        results = asyncio.run(orchestrator.spawn_agents())
        print(f"Spawned {len(results)} agents")
        for r in results:
            print(f"  {r.agent}: {r.status} ({r.duration_seconds:.2f}s)")
        return

    print("Starting multi-agent bug hunt...")
    results = asyncio.run(orchestrator.spawn_agents())
    print(f"Agents completed: {len(results)}")

    report = orchestrator.aggregate_results(results)
    report_path = orchestrator.write_report(report, Path(args.output))

    print(f"\nReport written to: {report_path}")
    print(f"Total bugs found: {report['summary']['total_bugs']}")


if __name__ == "__main__":
    main()
