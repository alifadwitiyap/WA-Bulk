"""Agent 2: Test coverage analysis."""

from __future__ import annotations

import json
from pathlib import Path


class CoverageAgent:
    """Agent 2: Test coverage analysis."""

    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.bugs: list[dict] = []

    def scan(self) -> list[dict]:
        """Analyze test coverage and identify gaps."""
        coverage_file = self.project_root / "coverage.xml"

        if not coverage_file.exists():
            self.bugs.append({
                "agent": "coverage-analysis",
                "severity": "low",
                "category": "setup",
                "file": str(coverage_file),
                "line": None,
                "description": "Coverage report not found. Run 'pytest --cov' first.",
            })
            return self.bugs

        try:
            import xml.etree.ElementTree as ET
            tree = ET.parse(coverage_file)
            root = tree.getroot()

            # Find packages and classes
            for package in root.findall(".//package"):
                package_name = package.get("name", "")
                for class_elem in package.findall("class"):
                    class_name = class_elem.get("name", "")
                    line_rate = class_elem.get("line-rate", "1")

                    if float(line_rate) < 0.5:
                        self.bugs.append({
                            "agent": "coverage-analysis",
                            "severity": "medium",
                            "category": "coverage",
                            "file": f"{package_name}/{class_name}",
                            "line": None,
                            "description": f"Low coverage: {float(line_rate)*100:.1f}%",
                        })

            # Check for completely uncovered files
            for class_elem in root.findall(".//class"):
                if class_elem.get("line-rate") == "0":
                    self.bugs.append({
                        "agent": "coverage-analysis",
                        "severity": "high",
                        "category": "coverage",
                        "file": class_elem.get("filename", ""),
                        "line": None,
                        "description": "Completely uncovered file",
                    })

        except Exception as e:
            self.bugs.append({
                "agent": "coverage-analysis",
                "severity": "medium",
                "category": "error",
                "file": str(coverage_file),
                "line": None,
                "description": f"Failed to parse coverage report: {e}",
            })

        print(f"Found {len(self.bugs)} coverage gaps")
        return self.bugs


def main():
    """Entry point for coverage agent."""
    project_root = Path(__file__).parent.parent
    agent = CoverageAgent(project_root)
    gaps = agent.scan()

    output_path = project_root / "agents" / "outputs" / "coverage_gaps.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w") as f:
        json.dump(gaps, f, indent=2)

    print(f"Report written to: {output_path}")


if __name__ == "__main__":
    main()
