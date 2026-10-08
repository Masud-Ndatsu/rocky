"""rocky audit — secrets and hygiene checks."""

from __future__ import annotations

import argparse
import subprocess
from dataclasses import dataclass
from pathlib import Path

from rocky import projects
from rocky.util import git, paint, projects_root

NAME = "audit"
HELP = "check projects for committed secrets and hygiene problems"

SAFE_MARKERS = (".example", ".sample", ".template", ".dist")
SECRET_PATTERNS = (
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    r"AKIA[0-9A-Z]{16}",
    r"gh[pousr]_[A-Za-z0-9]{36,}",
    r"github_pat_[A-Za-z0-9_]{20,}",
    r"sk_live_[A-Za-z0-9]{16,}",
    r"xox[baprs]-[A-Za-z0-9-]{10,}",
)
LOCKFILES = {
    "package.json": ("pnpm-lock.yaml", "package-lock.json", "yarn.lock", "bun.lock", "bun.lockb"),
    "pyproject.toml": ("uv.lock",),
}


@dataclass(frozen=True)
class Finding:
    severity: str  # "high" | "warn"
    message: str


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("project", nargs="?", help="default: the current project, else all")
    parser.add_argument("--all", action="store_true", help="audit every project")


def is_secret_file(path: str) -> bool:
    """True for .env files (not .env.example and friends), private keys and certificates."""
    name = path.rsplit("/", 1)[-1]
    if any(marker in name for marker in SAFE_MARKERS):
        return False
    return (
        name == ".env"
        or name.startswith(".env.")
        or name.endswith((".pem", ".key"))
        or name in ("id_rsa", "id_ed25519")
    )


def audit_project(path: Path) -> list[Finding]:
    findings: list[Finding] = []

    if not (path / ".git").exists():
        findings.append(Finding("warn", "not a git repository"))
    else:
        tracked = (git(path, "ls-files") or "").splitlines()
        tracked_secrets = [f for f in tracked if is_secret_file(f)]
        for name in tracked_secrets:
            findings.append(Finding("high", f"{name} is tracked by git"))

        history = git(path, "log", "--all", "--diff-filter=A", "--name-only", "--format=") or ""
        old = sorted({f for f in history.splitlines() if is_secret_file(f)} - set(tracked_secrets))
        for name in old:
            findings.append(Finding("high", f"{name} was committed in the past (still in history)"))
        if tracked_secrets or old:
            findings.append(Finding("warn", "rotate any secret that was committed"))

        if not (path / ".gitignore").exists():
            findings.append(Finding("warn", "no .gitignore"))
        elif subprocess.run(
            ["git", "-C", str(path), "check-ignore", "-q", ".env"], check=False
        ).returncode:
            findings.append(Finding("warn", ".env is not git-ignored"))

        grep = ["grep", "-nIE", "--no-color"]
        for pattern in SECRET_PATTERNS:
            grep += ["-e", pattern]
        for hit in (git(path, *grep) or "").splitlines():
            where = ":".join(hit.split(":", 2)[:2])  # file:line, never the secret itself
            findings.append(Finding("high", f"secret-looking value at {where}"))

    if (path / ".env").exists() and not (path / ".env.example").exists():
        findings.append(Finding("warn", ".env exists but there is no .env.example"))

    for folder in [path, *sorted((path / "services").glob("*"))]:
        for manifest, locks in LOCKFILES.items():
            if (folder / manifest).exists() and not any((folder / lock).exists() for lock in locks):
                where = folder.relative_to(path) / manifest
                findings.append(Finding("warn", f"{where} has no lockfile"))
    return findings


def run(args: argparse.Namespace) -> int:
    if args.all:
        targets = [projects_root() / name for name in projects.all_projects()]
    elif args.project:
        targets = [projects.find(args.project)]
    else:
        current = projects.current()
        targets = [current] if current else [projects_root() / n for n in projects.all_projects()]

    clean = high = 0
    for path in targets:
        findings = audit_project(path)
        if not findings:
            clean += 1
            continue
        print(paint(projects.label(path), "1"))
        for finding in findings:
            tag = paint("HIGH", "31") if finding.severity == "high" else paint("warn", "33")
            print(f"  {tag}  {finding.message}")
        high += any(f.severity == "high" for f in findings)
    print(f"\n{len(targets)} project(s) checked, {clean} clean, {high} with serious findings")
    return 1 if high else 0
