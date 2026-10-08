"""A project's TODO.md: a markdown checklist. Items are numbered by position (1-based)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from rocky.util import RockyError

FILENAME = "TODO.md"
ITEM = re.compile(r"^(\s*- \[)([ xX])(\]\s+)(.*)$")


@dataclass(frozen=True)
class Item:
    number: int
    done: bool
    text: str


def parse(lines: list[str]) -> list[tuple[int, Item]]:
    """(line index, item) for each checklist line."""
    found = []
    for index, line in enumerate(lines):
        match = ITEM.match(line)
        if match:
            found.append((index, Item(len(found) + 1, match[2] != " ", match[4])))
    return found


def _read(project: Path) -> list[str]:
    path = project / FILENAME
    return path.read_text().splitlines() if path.exists() else []


def _write(project: Path, lines: list[str]) -> None:
    (project / FILENAME).write_text("\n".join(lines) + "\n")


def items(project: Path) -> list[Item]:
    return [item for _, item in parse(_read(project))]


def open_count(project: Path) -> int:
    return sum(not item.done for item in items(project))


def add(project: Path, text: str) -> Item:
    text = text.strip()
    if not text:
        raise RockyError("todo text is empty")
    lines = _read(project) or ["# TODO", ""]
    lines.append(f"- [ ] {text}")
    _write(project, lines)
    return parse(lines)[-1][1]


def _locate(lines: list[str], number: int) -> tuple[int, Item]:
    for index, item in parse(lines):
        if item.number == number:
            return index, item
    raise RockyError(f"no todo #{number}")


def mark_done(project: Path, number: int) -> Item:
    lines = _read(project)
    index, item = _locate(lines, number)
    lines[index] = ITEM.sub(r"\g<1>x\g<3>\g<4>", lines[index])
    _write(project, lines)
    return Item(item.number, True, item.text)


def remove(project: Path, number: int) -> Item:
    lines = _read(project)
    index, item = _locate(lines, number)
    del lines[index]
    _write(project, lines)
    return item
