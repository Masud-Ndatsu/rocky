"""rocky root — extra folders rocky scans for projects."""

from __future__ import annotations

import argparse
from pathlib import Path

from rocky import projects
from rocky.util import RockyError, config_path, extra_roots, projects_root, save_extra_roots

NAME = "root"
HELP = "extra project folders to scan (rocky root [add|rm <path>])"

EPILOG = """\
A root holds projects as <category>/<name> (or <category>/<group>/<name>), like ~/projects.

examples:
  rocky root                                list roots
  rocky root add /mnt/c/Users/HP/Projects   scan the Windows projects folder too
  rocky root rm /mnt/c/Users/HP/Projects
"""


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.epilog = EPILOG
    parser.add_argument("action", nargs="?", choices=("list", "add", "rm"), default="list")
    parser.add_argument("path", nargs="?")


def run(args: argparse.Namespace) -> int:
    roots = extra_roots()
    if args.action == "list":
        print(f"{projects_root()}  (main)")
        for root in roots:
            note = "" if root.is_dir() else "  (missing)"
            print(f"{root}{note}")
        return 0

    if not args.path:
        raise RockyError(f"rocky root {args.action} needs a path")
    path = Path(args.path).expanduser().resolve()
    if args.action == "add":
        if not path.is_dir():
            raise RockyError(f"not a folder: {path}")
        if path == projects_root().resolve() or path in roots:
            raise RockyError(f"already scanned: {path}")
        save_extra_roots([*roots, path])
        found = [p for p in projects.project_paths() if p.is_relative_to(path)]
        print(f"added {path} ({len(found)} project(s) found); config: {config_path()}")
    else:
        if path not in roots:
            raise RockyError(f"not a configured root: {path}")
        save_extra_roots([r for r in roots if r != path])
        print(f"removed {path}")
    return 0
