"""What to build (Spec) and the rules for whether it is valid."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from rocky.util import CATEGORIES, RockyError, projects_root

ARCHS = ("monolith", "monorepo", "microservices")
STACKS = ("next", "api", "py", "go")  # monolith stacks
SERVICE_STACKS = ("api", "go", "py")  # microservice stacks
APPS = ("web", "api", "worker")  # monorepo apps
PMS = ("pnpm", "npm", "yarn", "bun")

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def split_csv(text: str) -> list[str]:
    return [part.strip() for part in text.split(",") if part.strip()]


@dataclass
class Spec:
    name: str
    category: str = "personal"
    arch: str = "monolith"
    stack: str = "next"
    pm: str = "pnpm"
    apps: list[str] = field(default_factory=lambda: ["web", "api"])
    services: list[str] = field(default_factory=list)
    pg: bool = False
    redis: bool = False
    gh: bool = False
    git: bool = True
    open_code: bool = True

    @property
    def dir(self) -> Path:
        return projects_root() / self.category / self.name

    @property
    def node_pm(self) -> bool:
        """True when a JS package manager choice applies (monolith next/api)."""
        return self.arch == "monolith" and self.stack in ("next", "api")

    def validate(self) -> None:
        if not NAME_RE.match(self.name):
            raise RockyError(f"name must be kebab-case (a-z, 0-9, -): '{self.name}'")
        if self.category not in CATEGORIES:
            raise RockyError(f"category must be one of: {' '.join(CATEGORIES)}")
        if self.arch not in ARCHS:
            raise RockyError(f"arch must be one of: {' '.join(ARCHS)}")
        if self.pm not in PMS:
            raise RockyError(f"pm must be one of: {' '.join(PMS)}")
        if self.gh and not self.git:
            raise RockyError("--gh needs git (drop --no-git)")

        if self.arch == "monolith":
            if self.stack not in STACKS:
                raise RockyError(f"type must be one of: {' '.join(STACKS)}")
        elif self.arch == "monorepo":
            if self.pm != "pnpm":
                raise RockyError("monorepo uses pnpm only")
            if not self.apps:
                raise RockyError("--apps needs at least one of: web,api,worker")
            for app in self.apps:
                if app not in APPS:
                    raise RockyError(f"unknown app '{app}' ({', '.join(APPS)})")
            if len(set(self.apps)) != len(self.apps):
                raise RockyError("duplicate app in --apps")
        else:  # microservices
            if self.stack not in SERVICE_STACKS:
                raise RockyError(f"microservices stack must be one of: {' '.join(SERVICE_STACKS)}")
            if self.pm != "pnpm":
                raise RockyError("microservices Node services use pnpm only")
            if not self.services:
                raise RockyError("--services needs at least one name (e.g. auth,orders)")
            seen: set[str] = set()
            for svc in self.services:
                if not NAME_RE.match(svc):
                    raise RockyError(f"service name must be kebab-case: '{svc}'")
                if svc in seen:
                    raise RockyError(f"duplicate service: {svc}")
                seen.add(svc)

        if self.dir.exists():
            raise RockyError(f"already exists: {self.dir}")

    def required_tools(self) -> list[str]:
        tools = ["git"]
        if self.arch == "monolith":
            tools.append({"next": self.pm, "api": self.pm, "py": "uv", "go": "go"}[self.stack])
        elif self.arch == "monorepo":
            tools += ["pnpm", "node"]
        else:
            tools.append({"api": "pnpm", "go": "go", "py": "uv"}[self.stack])
        if "node" not in tools and (self.stack in ("next", "api") or self.arch == "monorepo"):
            tools.append("node")
        if self.gh:
            tools.append("gh")
        return tools
