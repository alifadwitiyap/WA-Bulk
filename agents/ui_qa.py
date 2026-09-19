"""Agent 3: Streamlit UI testing."""

from __future__ import annotations

from pathlib import Path


class UIQAAgent:
    """Agent 3: Streamlit UI testing."""

    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.bugs: list[dict] = []

    def scan(self) -> list[dict]:
        """Run UI tests using playwright or check page structure."""
        app_file = self.project_root / "app.py"

        if not app_file.exists():
            self.bugs.append({
                "agent": "ui-qa",
                "severity": "high",
                "category": "setup",
                "file": str(app_file),
                "line": None,
                "description": "Main app.py not found",
            })
            return self.bugs

        # Check for Streamlit imports
        try:
            content = app_file.read_text()
            if "streamlit" not in content.lower():
                self.bugs.append({
                    "agent": "ui-qa",
                    "severity": "high",
                    "category": "dependency",
                    "file": str(app_file),
                    "line": None,
                    "description": "Streamlit not imported in app.py",
                })

            # Check for common UI patterns
            if "st.session_state" in content:
                self.bugs.append({
                    "agent": "ui-qa",
                    "severity": "low",
                    "category": "state",
                    "file": str(app_file),
                    "line": None,
                    "description": "Uses session_state - check for potential leaks",
                })

            if "st.markdown" in content:
                self.bugs.append({
                    "agent": "ui-qa",
                    "severity": "low",
                    "category": "content",
                    "file": str(app_file),
                    "line": None,
                    "description": "Uses markdown - verify HTML sanitization",
                })

        except Exception as e:
            self.bugs.append({
                "agent": "ui-qa",
                "severity": "medium",
                "category": "error",
                "file": str(app_file),
                "line": None,
                "description": f"Failed to analyze app: {e}",
            })

        print(f"Found {len(self.bugs)} UI issues")
        return self.bugs


def main():
    """Entry point for UI QA agent."""
    project_root = Path(__file__).parent.parent
    agent = UIQAAgent(project_root)
    issues = agent.scan()

    output_path = project_root / "agents" / "outputs" / "ui_issues.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w") as f:
        json.dump(issues, f, indent=2)

    print(f"Report written to: {output_path}")


if __name__ == "__main__":
    main()
