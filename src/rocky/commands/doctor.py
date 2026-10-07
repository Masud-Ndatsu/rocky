"""rocky doctor — check the dev toolchain."""

from __future__ import annotations

import argparse
import subprocess

from rocky.util import have

NAME = "doctor"
HELP = "check that your dev toolchain is installed"

TOOLS: dict[str, list[str]] = {
    "git": ["git", "--version"],
    "node": ["node", "-v"],
    "pnpm": ["pnpm", "-v"],
    "uv": ["uv", "--version"],
    "go": ["go", "version"],
    "docker": ["docker", "--version"],
    "gh": ["gh", "--version"],
    "jq": ["jq", "--version"],
    "rg": ["rg", "--version"],
    "fd": ["fd", "--version"],
    "fzf": ["fzf", "--version"],
    "code": ["code", "--version"],
}


def add_arguments(parser: argparse.ArgumentParser) -> None:
    pass


def check(argv: list[str]) -> str | None:
    """Return the first line of the tool's version output, or None if unavailable."""
    if not have(argv[0]):
        return None
    try:
        out = subprocess.run(argv, capture_output=True, text=True, timeout=15, check=False)
    except OSError, subprocess.TimeoutExpired:
        return None
    lines = (out.stdout or out.stderr).strip().splitlines()
    return lines[0] if lines else ""


def run(args: argparse.Namespace) -> int:
    missing = 0
    for name, argv in TOOLS.items():
        version = check(argv)
        if version is None:
            print(f"  \033[31m✗\033[0m {name:<8} missing")
            missing += 1
        else:
            print(f"  \033[32m✓\033[0m {name:<8} {version}")
    print(f"\n{len(TOOLS) - missing} ok, {missing} missing")
    return 1 if missing else 0
