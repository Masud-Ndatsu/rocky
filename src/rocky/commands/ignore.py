"""rocky ignore — folders rocky should not treat as projects."""

from __future__ import annotations

import argparse

from rocky.util import RockyError, config_path, ignored_projects, save_ignored

NAME = "ignore"
HELP = "skip folders that are not real projects (rocky ignore [add|rm <name>])"

EPILOG = """\
Use a category/name label or a bare folder name. Ignored folders disappear from
list, status, open and audit.

examples:
  rocky ignore                       show the ignore list
  rocky ignore add clients/moonshine
  rocky ignore rm clients/moonshine
"""


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.epilog = EPILOG
    parser.add_argument("action", nargs="?", choices=("list", "add", "rm"), default="list")
    parser.add_argument("name", nargs="?")


def run(args: argparse.Namespace) -> int:
    current = ignored_projects()
    if args.action == "list":
        print("\n".join(current) or "nothing ignored")
        return 0
    if not args.name:
        raise RockyError(f"rocky ignore {args.action} needs a name")
    name = args.name.strip("/")
    if args.action == "add":
        if name in current:
            raise RockyError(f"already ignored: {name}")
        save_ignored([*current, name])
        print(f"ignoring {name}; config: {config_path()}")
    else:
        if name not in current:
            raise RockyError(f"not ignored: {name}")
        save_ignored([n for n in current if n != name])
        print(f"no longer ignoring {name}")
    return 0
