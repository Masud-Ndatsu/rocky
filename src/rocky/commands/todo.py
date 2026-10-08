"""rocky todo — a checklist in each project's TODO.md."""

from __future__ import annotations

import argparse

from rocky import projects, todos
from rocky.util import RockyError, paint

NAME = "todo"
HELP = "per-project todo list (TODO.md): add | done | rm"

EPILOG = """\
examples:
  rocky todo                      open todos of the current project
  rocky todo add wire up auth     add an item
  rocky todo done 2 3             tick items off
  rocky todo rm 4                 delete an item
  rocky todo -a                   include finished items
  rocky todo -p bliz-api          work on another project from anywhere
"""


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.epilog = EPILOG
    parser.add_argument("-p", "--project", help="project name (default: the current one)")
    parser.add_argument("-a", "--all", action="store_true", help="also show finished items")
    parser.add_argument("words", nargs="*", metavar="add|done|rm ...")


def numbers(words: list[str]) -> list[int]:
    if not words:
        raise RockyError("give at least one todo number")
    try:
        return [int(word.lstrip("#")) for word in words]
    except ValueError:
        raise RockyError("todo numbers must be integers") from None


def show(project, show_all: bool) -> None:
    found = [item for item in todos.items(project) if show_all or not item.done]
    if not found:
        print("nothing to do" if not show_all else "no todos")
        return
    for item in found:
        box = paint("[x]", "2") if item.done else "[ ]"
        text = paint(item.text, "2") if item.done else item.text
        print(f"{item.number:>3} {box} {text}")


def run(args: argparse.Namespace) -> int:
    project = projects.find(args.project)
    action, *rest = args.words or ["list"]
    if action == "list":
        show(project, args.all)
    elif action == "add":
        item = todos.add(project, " ".join(rest))
        print(f"added #{item.number}: {item.text}")
    elif action in ("done", "x"):
        for number in numbers(rest):
            print(f"done #{number}: {todos.mark_done(project, number).text}")
    elif action in ("rm", "remove"):
        for number in sorted(numbers(rest), reverse=True):  # high first so numbers stay valid
            print(f"removed #{number}: {todos.remove(project, number).text}")
    else:
        raise RockyError(f"unknown action '{action}' (use add, done or rm)")
    return 0
