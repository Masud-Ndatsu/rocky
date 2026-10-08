"""rocky open — open a project in VS Code."""

from __future__ import annotations

import argparse

from rocky.projects import all_projects, path_of, resolve
from rocky.util import RockyError, is_interactive, open_in_code, pick, projects_root

NAME = "open"
HELP = "open a project in VS Code (rocky open <name>, or no name to pick with fzf)"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("query", nargs="?", default="", help="name, category/name or part of one")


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

    print(f"opening {choice}")
    open_in_code(path_of(choice))
    return 0
