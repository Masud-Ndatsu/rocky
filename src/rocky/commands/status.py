"""rocky status — git and todo state across projects."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path

from rocky import projects, todos
from rocky.util import git, paint, projects_root

NAME = "status"
ALIASES = ("st",)
HELP = "git and todo state of your projects (rocky status [project])"


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("project", nargs="?", help="show one project in detail")
    parser.add_argument(
        "-d", "--dirty", action="store_true", help="only projects that need attention"
    )


@dataclass
class Status:
    branch: str = "-"
    upstream: str | None = None
    ahead: int = 0
    behind: int = 0
    changed: int = 0
    untracked: int = 0


def parse_status(text: str) -> Status:
    """Parse `git status --porcelain=v2 --branch`."""
    st = Status()
    for line in text.splitlines():
        if line.startswith("# branch.head "):
            st.branch = line.removeprefix("# branch.head ")
        elif line.startswith("# branch.upstream "):
            st.upstream = line.removeprefix("# branch.upstream ")
        elif line.startswith("# branch.ab "):
            ahead, behind = line.removeprefix("# branch.ab ").split()
            st.ahead, st.behind = int(ahead[1:]), int(behind[1:])
        elif line.startswith("?"):
            st.untracked += 1
        elif line[:1] in "12u":
            st.changed += 1
    return st


def flags(st: Status, has_remote: bool) -> list[str]:
    out = []
    if st.changed:
        out.append(f"~{st.changed} changed")
    if st.untracked:
        out.append(f"?{st.untracked} untracked")
    if st.ahead:
        out.append(f"↑{st.ahead} to push")
    if st.behind:
        out.append(f"↓{st.behind} to pull")
    if has_remote and st.upstream is None:
        out.append("no upstream")
    return out


def inspect(path: Path) -> tuple[Status | None, bool]:
    """(status, has_remote); status is None when the folder is not a git repo."""
    text = git(path, "status", "--porcelain=v2", "--branch")
    if text is None or not (path / ".git").exists():
        return None, False
    return parse_status(text), bool((git(path, "remote") or "").strip())


def show_one(path: Path) -> None:
    st, has_remote = inspect(path)
    print(paint(projects.label(path), "1"))
    open_todos = todos.open_count(path)
    if st is None:
        print("  not a git repository")
    else:
        where = f"{st.branch} → {st.upstream}" if st.upstream else st.branch
        print(f"  branch   {where}" + ("" if has_remote else "  (local only)"))
        print(f"  last     {(git(path, 'log', '-1', '--format=%cs  %s') or '-').strip()}")
        print(f"  state    {', '.join(flags(st, has_remote)) or 'clean'}")
        changes = (git(path, "status", "--short") or "").rstrip()
        if changes:
            print("\n" + "\n".join(f"    {line}" for line in changes.splitlines()))
        unpushed = (git(path, "log", "@{u}..HEAD", "--oneline") or "").rstrip()
        if unpushed:
            print("\n  unpushed:\n" + "\n".join(f"    {line}" for line in unpushed.splitlines()))
    print(f"  todos    {open_todos} open")


def run(args: argparse.Namespace) -> int:
    if args.project:
        show_one(projects.find(args.project))
        return 0

    paths = [projects_root() / name for name in projects.all_projects()]
    rows = []
    for path in paths:
        st, has_remote = inspect(path)
        if st is None:
            problems, state = ["no git"], "no git"
        else:
            problems = flags(st, has_remote)
            state = ", ".join(problems) or ("clean" if has_remote else "clean (local only)")
        if args.dirty and not problems:
            continue
        branch = st.branch if st else "-"
        last = (git(path, "log", "-1", "--format=%cs") or "-").strip() if st else "-"
        rows.append((projects.label(path), branch, last, todos.open_count(path), state, problems))

    if not rows:
        print("all clear" if args.dirty else f"no projects under {projects_root()}")
        return 0
    width = max(len(row[0]) for row in rows)
    for name, branch, last, open_todos, state, problems in rows:
        todo = f"{open_todos} todo" if open_todos else ""
        line = f"{name:<{width}}  {branch:<12.12} {last:<10} {todo:<8} "
        print(line + paint(state, "33" if problems else "2"))
    return 0
