"""Finding projects under ~/projects/<category>/<name> or <category>/<group>/<name>."""

from __future__ import annotations

from pathlib import Path

from rocky.util import RockyError, ignored_projects, project_roots, projects_root

MARKERS = ("package.json", "pyproject.toml", "go.mod", "Cargo.toml", "compose.yaml")


def _subdirs(path: Path) -> list[Path]:
    return sorted(p for p in path.iterdir() if p.is_dir() and p.name[0] != ".")


def is_project(path: Path) -> bool:
    return (path / ".git").exists() or any((path / marker).exists() for marker in MARKERS)


def _scan(root: Path) -> list[Path]:
    found = []
    for category in _subdirs(root):
        for entry in _subdirs(category):
            members = [] if is_project(entry) else [m for m in _subdirs(entry) if is_project(m)]
            found += members or [entry]
    return found


def is_ignored(label_: str, ignore: list[str]) -> bool:
    return label_ in ignore or label_.rsplit("/", 1)[-1] in ignore


def project_paths() -> list[Path]:
    """Every project under every root, minus ignored ones. Layout: <category>/<project>, or
    <category>/<group>/<project> where a group is a folder that is not itself a project but
    contains some."""
    return list(_labels().values())


def _labels() -> dict[str, Path]:
    """label -> path. Labels are relative to the root; a clash gets the root's name prefixed."""
    ignore = ignored_projects()
    labels: dict[str, Path] = {}
    for root in project_roots():
        for path in _scan(root) if root.is_dir() else []:
            name = path.relative_to(root).as_posix()
            if is_ignored(name, ignore):
                continue
            if name in labels:
                name = f"{root.name}/{name}"
            labels[name] = path
    return labels


def all_projects() -> list[str]:
    """Every project as "category/name" or "category/group/name", sorted."""
    return sorted(_labels())


def path_of(label_: str) -> Path:
    return _labels()[label_]


def resolve(query: str, projects: list[str]) -> list[str]:
    """Candidates for `query`: an exact match (full path or trailing part) wins, else partial."""
    if not query:
        return projects
    exact = [p for p in projects if p == query or p.endswith(f"/{query}")]
    if len(exact) == 1:
        return exact
    q = query.lower()
    partial = [p for p in projects if q in p.lower()]
    return exact if len(exact) > 1 else partial


def current() -> Path | None:
    """The project containing the working directory, if any."""
    cwd = Path.cwd().resolve()
    for path in project_paths():
        if cwd == path.resolve() or path.resolve() in cwd.parents:
            return path
    return None


def label(path: Path) -> str:
    for name, found in _labels().items():
        if found == path:
            return name
    return path.name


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
    return path_of(candidates[0])


def groups(category: str) -> list[str]:
    """Existing groups in a category of the main root (where `rocky new` creates things)."""
    base = projects_root() / category
    if not base.is_dir():
        return []
    return [
        d.name for d in _subdirs(base) if not is_project(d) and any(map(is_project, _subdirs(d)))
    ]
