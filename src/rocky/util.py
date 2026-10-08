"""Shared helpers: errors, subprocess, fzf, paths."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from collections.abc import Iterable, Sequence
from pathlib import Path

CATEGORIES = ("personal", "work", "clients", "learning", "experiments")


class RockyError(Exception):
    """A user-facing error: printed as `rocky: <message>`, exit code 1."""


def projects_root() -> Path:
    """~/projects, or $PROJECTS_ROOT (used for scratch tests)."""
    return Path(os.environ.get("PROJECTS_ROOT") or Path.home() / "projects")


def info(message: str) -> None:
    print(f"\033[1;34m==>\033[0m {message}", flush=True)


def have(command: str) -> bool:
    return shutil.which(command) is not None


def require(command: str) -> None:
    if not have(command):
        raise RockyError(f"{command} not found")


def run(
    cmd: Sequence[str | Path],
    *,
    cwd: Path | None = None,
    capture: bool = False,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            [str(c) for c in cmd], cwd=cwd, check=check, text=True, capture_output=capture
        )
    except subprocess.CalledProcessError as exc:
        raise RockyError(f"command failed ({exc.returncode}): {' '.join(map(str, cmd))}") from exc


def git(path: Path, *args: str) -> str | None:
    """stdout of `git -C path args`, or None if git fails (not a repo, no upstream, ...)."""
    result = subprocess.run(
        ["git", "-C", str(path), *args], capture_output=True, text=True, check=False
    )
    return result.stdout if result.returncode == 0 else None


def paint(text: str, code: str) -> str:
    """Wrap `text` in an ANSI colour (e.g. "31" red, "33" yellow, "2" dim) when on a terminal."""
    return f"\033[{code}m{text}\033[0m" if sys.stdout.isatty() else text


def is_interactive() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


def pick(
    prompt: str,
    options: Iterable[str],
    *,
    multi: bool = False,
    query: str = "",
    header: str = "",
) -> list[str]:
    """Choose from `options` with fzf. Returns the selected lines ([] if cancelled)."""
    require("fzf")
    args = ["fzf", "--height=~15", "--reverse", f"--prompt={prompt} > "]
    if multi:
        args.append("--multi")
    if query:
        args += ["--query", query]
    if header:
        args += ["--header", header]
    result = subprocess.run(
        args, input="\n".join(options), text=True, stdout=subprocess.PIPE, check=False
    )
    if result.returncode != 0:
        return []
    return [line for line in result.stdout.splitlines() if line]
