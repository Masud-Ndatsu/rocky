"""rocky list — projects by category."""

from __future__ import annotations

import argparse
import subprocess

from rocky.projects import all_projects, path_of
from rocky.util import CATEGORIES, paint, projects_root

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
    main_root = projects_root()
    shown: set[str] = set()
    for label in all_projects():
        category, *middle, name = label.split("/")
        if args.category and category != args.category:
            continue
        if category not in shown:
            shown.add(category)
            print(category)
        indent = "  "
        if middle:
            group = f"{category}/{middle[0]}"
            if group not in shown:
                shown.add(group)
                print(f"  {middle[0]}/")
            indent = "    "
        path = path_of(label)
        where = "" if path.is_relative_to(main_root) else paint(f"  {path}", "2")
        print(f"{indent}{name:<{36 - len(indent)}} {last_commit(path)}{where}")
    return 0
