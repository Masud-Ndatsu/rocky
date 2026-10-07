"""rocky open — open a project in VS Code."""

from __future__ import annotations

import argparse

from rocky.util import RockyError, have, is_interactive, pick, projects_root
from rocky.util import run as sh

NAME = "open"
HELP = "open a project in VS Code (rocky open <name>, or no name to pick with fzf)"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("query", nargs="?", default="", help="name, category/name or part of one")


def all_projects() -> list[str]:
    root = projects_root()
    found = (
        [
            f"{cat.name}/{proj.name}"
            for cat in root.iterdir()
            if cat.is_dir() and cat.name[0] != "."
            for proj in cat.iterdir()
            if proj.is_dir() and proj.name[0] != "."
        ]
        if root.is_dir()
        else []
    )
    return sorted(found)


def resolve(query: str, projects: list[str]) -> list[str]:
    """Candidates for `query`: an exact name/category-name match wins, else partial matches."""
    if not query:
        return projects
    exact = [p for p in projects if p == query or p.split("/", 1)[1] == query]
    if len(exact) == 1:
        return exact
    q = query.lower()
    partial = [p for p in projects if q in p.lower()]
    return exact if len(exact) > 1 else partial


def run(args: argparse.Namespace) -> int:
    projects = all_projects()
    if not projects:
        raise RockyError(f"no projects under {projects_root()}")
    candidates = resolve(args.query, projects)
    if not candidates:
        raise RockyError(f"no project matching '{args.query}' (try: rocky list)")

    if len(candidates) == 1 and args.query:
        choice = candidates[0]
    else:
        if not is_interactive():
            lines = "\n".join(f"  {c}" for c in candidates)
            raise RockyError(f"several matches; pass category/name:\n{lines}")
        picked = pick("open", candidates)
        if not picked:
            return 0
        choice = picked[0]

    if not have("code"):
        raise RockyError("VS Code 'code' command not found")
    print(f"opening {choice}")
    sh(["code", projects_root() / choice])
    return 0
