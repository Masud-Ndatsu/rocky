"""rocky list — projects by category."""

from __future__ import annotations

import argparse
import subprocess

from rocky.util import CATEGORIES, projects_root

NAME = "list"
ALIASES = ("ls", "projects")
HELP = "list your projects by category (rocky list [category])"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("category", nargs="?", choices=CATEGORIES)


def last_commit(path) -> str:
    if not (path / ".git").exists():
        return "-"
    out = subprocess.run(
        ["git", "-C", str(path), "log", "-1", "--format=%cs"],
        capture_output=True,
        text=True,
        check=False,
    )
    return out.stdout.strip() or "-"


def run(args: argparse.Namespace) -> int:
    root = projects_root()
    for category in [args.category] if args.category else CATEGORIES:
        folder = root / category
        if not folder.is_dir():
            continue
        print(category)
        for project in sorted(p for p in folder.iterdir() if p.is_dir() and p.name[0] != "."):
            print(f"  {project.name:<34} {last_commit(project)}")
    return 0
