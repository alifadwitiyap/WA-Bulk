"""Regression test: shell scripts copied into a Docker image must use LF line endings.

A CRLF (#!\r\n) shebang in a shell script causes the kernel to search for
`/bin/bash\\r` instead of `/bin/bash`, producing:

    exec /usr/local/bin/docker-entrypoint.sh: no such file or directory

This is a silent corruption on repos cloned with git's default crlf autocrlf
on Windows hosts. The test asserts that every .sh file in scripts/ and OpenWA/
contains no carriage-return characters.
"""
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def _find_shell_scripts(root: Path) -> list[Path]:
    """All .sh files under scripts/ and OpenWA/ at repo root."""
    candidates = [root / "scripts", root / "OpenWA"]
    found = []
    for base in candidates:
        if base.is_dir():
            found.extend(base.rglob("*.sh"))
    return sorted(f for f in found if f.is_file())


def test_shell_scripts_have_lf_only():
    """Every committed .sh script must not contain CR (\\r) bytes."""
    scripts = _find_shell_scripts(REPO_ROOT)
    offenders = []
    for script in scripts:
        data = script.read_bytes()
        if b"\r" in data:
            offenders.append(script.relative_to(REPO_ROOT))
    assert not offenders, (
        "CRLF detected in shell script(s) — Docker cannot exec the shebang:\n  "
        + "\n  ".join(str(p) for p in offenders)
    )
