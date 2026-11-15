"""rocky status — git and todo state across projects."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from rocky import projects, todos
from rocky.util import GitTimeout, git, paint, projects_root

GIT_TIMEOUT = 20  # seconds per git call in the dashboard (repos on /mnt drives can be very slow)
WORKERS = 8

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
    timed_out: bool = False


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
    if st.timed_out:
        return [f"timed out after {GIT_TIMEOUT}s (slow drive; try: rocky status <project>)"]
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


def inspect(path: Path, timeout: float | None = None) -> tuple[Status | None, bool]:
    """(status, has_remote); status is None when the folder is not a git repo. With a timeout,
    a git call that takes too long gives Status(timed_out=True)."""
    if not (path / ".git").exists():
        return None, False
    try:
        text = git(path, "status", "--porcelain=v2", "--branch", timeout=timeout)
        if text is None:
            return None, False
        return parse_status(text), bool((git(path, "remote", timeout=timeout) or "").strip())
    except GitTimeout:
        return Status(timed_out=True), False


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


def summarize(path: Path) -> tuple[str, str, str, int, str, list[str]]:
    """One dashboard row: (label, branch, last commit date, open todos, state, problems)."""
    st, has_remote = inspect(path, GIT_TIMEOUT)
    if st is None:
        problems, state = ["no git"], "no git"
    else:
        problems = flags(st, has_remote)
        state = ", ".join(problems) or ("clean" if has_remote else "clean (local only)")
    last = "-"
    if st is not None and not st.timed_out:
        try:
            last = (git(path, "log", "-1", "--format=%cs", timeout=GIT_TIMEOUT) or "-").strip()
        except GitTimeout:
            pass
    return (
        projects.label(path),
        st.branch if st else "-",
        last,
        todos.open_count(path),
        state,
        problems,
    )


def run(args: argparse.Namespace) -> int:
    if args.project:
        show_one(projects.find(args.project))
        return 0

    with ThreadPoolExecutor(WORKERS) as pool:
        collected = list(pool.map(summarize, projects.project_paths()))
    rows = [row for row in collected if not args.dirty or row[5]]

    if not rows:
        print("all clear" if args.dirty else f"no projects under {projects_root()}")
        return 0
    width = max(len(row[0]) for row in rows)
    for name, branch, last, open_todos, state, problems in rows:
        todo = f"{open_todos} todo" if open_todos else ""
        line = f"{name:<{width}}  {branch:<12.12} {last:<10} {todo:<8} "
        print(line + paint(state, "33" if problems else "2"))
    return 0
