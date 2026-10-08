"""Finding projects under ~/projects/<category>/<name>."""

from __future__ import annotations

from pathlib import Path

from rocky.util import RockyError, projects_root


def all_projects() -> list[str]:
    """Every project as "category/name", sorted."""
    root = projects_root()
    if not root.is_dir():
        return []
    return sorted(
        f"{cat.name}/{proj.name}"
        for cat in root.iterdir()
        if cat.is_dir() and cat.name[0] != "."
        for proj in cat.iterdir()
        if proj.is_dir() and proj.name[0] != "."
    )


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


def current() -> Path | None:
    """The project containing the working directory, if any."""
    try:
        parts = Path.cwd().resolve().relative_to(projects_root().resolve()).parts
    except ValueError:
        return None
    if len(parts) < 2 or parts[0][0] == "." or parts[1][0] == ".":
        return None
    path = projects_root() / parts[0] / parts[1]
    return path if path.is_dir() else None


def label(path: Path) -> str:
    return f"{path.parent.name}/{path.name}"


def find(query: str | None) -> Path:
    """One project: by name (exact or partial) or, with no query, the one we are inside."""
    if not query:
        path = current()
        if path is None:
            raise RockyError("not inside a project; pass a project name")
        return path
    candidates = resolve(query, all_projects())
    if not candidates:
        raise RockyError(f"no project matching '{query}' (try: rocky list)")
    if len(candidates) > 1:
        lines = "\n".join(f"  {c}" for c in candidates)
        raise RockyError(f"several matches; pass category/name:\n{lines}")
    return projects_root() / candidates[0]
