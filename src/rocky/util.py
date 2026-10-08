"""Shared helpers: errors, subprocess, fzf, paths."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Iterable, Sequence
from pathlib import Path

CATEGORIES = ("personal", "work", "clients", "learning", "experiments")


class RockyError(Exception):
    """A user-facing error: printed as `rocky: <message>`, exit code 1."""


def projects_root() -> Path:
    """~/projects, or $PROJECTS_ROOT (used for scratch tests)."""
    return Path(os.environ.get("PROJECTS_ROOT") or Path.home() / "projects")


def config_path() -> Path:
    """~/.config/rocky/config.toml, or $ROCKY_CONFIG (used for scratch tests)."""
    return Path(os.environ.get("ROCKY_CONFIG") or Path.home() / ".config" / "rocky" / "config.toml")


def extra_roots() -> list[Path]:
    """Additional project roots from the config file (same category/[group/]name layout)."""
    path = config_path()
    if not path.exists():
        return []
    try:
        roots = tomllib.loads(path.read_text()).get("roots", [])
    except tomllib.TOMLDecodeError as exc:
        raise RockyError(f"bad config {path}: {exc}") from exc
    return [Path(r).expanduser() for r in roots]


def save_extra_roots(roots: Sequence[Path]) -> None:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    items = "".join(f'    "{r}",\n' for r in roots)
    path.write_text(f"roots = [\n{items}]\n" if roots else "roots = []\n")


def project_roots() -> list[Path]:
    """The main root first, then configured extra roots that exist."""
    roots = [projects_root()]
    for root in extra_roots():
        if root.is_dir() and root not in roots:
            roots.append(root)
    return roots


def open_in_code(path: Path) -> None:
    """Open `path` in VS Code. Folders on the Windows drives open in Windows VS Code."""
    if str(path).startswith("/mnt/") and have("powershell.exe") and have("wslpath"):
        win = run(["wslpath", "-w", path], capture=True).stdout.strip()
        run(["powershell.exe", "-NoProfile", "-Command", "code", win])
    else:
        require("code")
        run(["code", path])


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
