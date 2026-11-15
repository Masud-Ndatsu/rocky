"""rocky new — create a project (monolith | monorepo | microservices)."""

from __future__ import annotations

import argparse

from rocky import projects, scaffold
from rocky.spec import ARCHS, PMS, Spec, split_csv
from rocky.util import CATEGORIES, RockyError, have, info, is_interactive, pick, require
from rocky.util import run as sh

NAME = "new"
ALIASES = ("np", "newproject", "newproj")
HELP = "create a project (monolith | monorepo | microservices)"

EPILOG = """\
architectures:
  monolith       one app. Stacks: next (Next.js), api (Node+TS), nest (NestJS), py (uv), go,
                 expo (React Native mobile app)
  monorepo       pnpm workspace + Turborepo: apps/web, apps/api, apps/worker
  microservices  services/<name>/ each standalone (api | go | py) + Dockerfile,
                 all wired in docker-compose.yaml (ports 3001, 3002, ...)

examples:
  rocky new                          interactive menus
  rocky new my-app
  rocky new shop -a monorepo --apps web,api,worker --pg --redis
  rocky new intera-crm -c work -g Intera --pg     work/Intera/intera-crm
  rocky new platform -c work -a microservices -t go --services auth,orders --pg --gh
"""


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.epilog = EPILOG
    parser.add_argument("name", nargs="?", help="kebab-case project name (omit for menus)")
    parser.add_argument("-c", "--category", choices=CATEGORIES, help="default: personal")
    parser.add_argument(
        "-g", "--group", help="put it in a group folder: <category>/<group>/<name> (e.g. Intera)"
    )
    parser.add_argument("-a", "--arch", choices=ARCHS, help="default: monolith")
    parser.add_argument("-t", "--type", dest="stack", help="stack: next api nest py go expo")
    parser.add_argument("--pm", choices=PMS, help="package manager (monolith next/api only)")
    parser.add_argument("--apps", help="monorepo apps, comma-separated: web,api,worker")
    parser.add_argument("--services", help="microservice names, comma-separated")
    parser.add_argument("--pg", action="store_true", help="PostgreSQL via docker compose")
    parser.add_argument("--redis", action="store_true", help="Redis via docker compose")
    parser.add_argument("--gh", action="store_true", help="create a private GitHub repo (no push)")
    parser.add_argument("--no-git", dest="git", action="store_false", help="skip git init")
    parser.add_argument(
        "--code",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="open the project in VS Code when done (default: yes)",
    )
    parser.add_argument("-i", "--interactive", action="store_true", help="pick from menus")


def first_word(line: str) -> str:
    return line.split()[0]


def choose(prompt: str, options: list[str]) -> str:
    picked = pick(prompt, options)
    if not picked:
        raise RockyError("cancelled")
    return first_word(picked[0])


def build_spec(args: argparse.Namespace) -> Spec:
    name, category, arch, stack = args.name, args.category, args.arch, args.stack
    pm, apps, services = args.pm, args.apps, args.services
    group = args.group
    pg, redis, gh, git, open_code = args.pg, args.redis, args.gh, args.git, args.code

    if stack == "monorepo":  # legacy: -t monorepo
        arch, stack = arch or "monorepo", None

    if args.interactive or not name:
        if not is_interactive():
            raise RockyError("interactive mode needs a terminal; pass a name and flags")
        require("fzf")
        if not name:
            name = input("Project name (kebab-case): ").strip()
        if not category:
            category = choose("category", list(CATEGORIES))
        if not group and (existing := projects.groups(category or "personal")):
            picked = choose("group", ["(none)", *existing])
            group = None if picked == "(none)" else picked
        if not arch:
            arch = choose(
                "architecture",
                [
                    "monolith       one app",
                    "monorepo       workspace of apps + shared packages (Turborepo)",
                    "microservices  independent services + docker compose",
                ],
            )
        if arch == "monolith":
            if not stack:
                stack = choose(
                    "stack",
                    [
                        "next  Next.js (TS, Tailwind, App Router)",
                        "api   Node + TypeScript API",
                        "nest  NestJS API",
                        "expo  Expo (React Native) mobile app",
                        "py    Python with uv",
                        "go    Go module",
                    ],
                )
            if not pm and stack in ("next", "api", "nest"):
                available = ["pnpm"] + [p for p in ("npm", "yarn", "bun") if have(p)]
                pm = choose("package manager", available)
        elif arch == "monorepo" and not apps:
            picked = pick(
                "apps (Tab = select, Enter = confirm)",
                [
                    "web     Next.js frontend",
                    "api     Node + TS HTTP API",
                    "worker  Node + TS background worker",
                ],
                multi=True,
            )
            if not picked:
                raise RockyError("select at least one app")
            apps = ",".join(first_word(line) for line in picked)
        elif arch == "microservices":
            if not stack:
                stack = choose(
                    "service stack",
                    ["api  Node + TypeScript", "go   Go", "py   Python (uv)"],
                )
            if not services:
                services = input("Service names, comma-separated (e.g. auth,orders): ").strip()

        extras = pick(
            "extras (Tab = select, Enter = confirm)",
            [
                "pg       PostgreSQL (docker compose)",
                "redis    Redis (docker compose)",
                "gh       Create private GitHub repo",
                "no-code  Do not open in VS Code when done",
                "no-git   Skip git init",
            ],
            multi=True,
            header="none selected = just the basics",
        )
        chosen = {first_word(line) for line in extras}
        pg, redis, gh = pg or "pg" in chosen, redis or "redis" in chosen, gh or "gh" in chosen
        open_code = open_code and "no-code" not in chosen
        git = git and "no-git" not in chosen

    arch = arch or "monolith"
    if not stack:
        stack = "api" if arch == "microservices" else "next"
    return Spec(
        name=name or "",
        category=category or "personal",
        arch=arch,
        stack=stack,
        pm=pm or "pnpm",
        apps=split_csv(apps) if apps else ["web", "api"],
        services=split_csv(services) if services else [],
        pg=pg,
        redis=redis,
        gh=gh,
        git=git,
        open_code=open_code,
        group=group,
    )


def run(args: argparse.Namespace) -> int:
    spec = build_spec(args)
    spec.validate()
    for tool in spec.required_tools():
        require(tool)

    path = scaffold.create(spec)

    print()
    info(f"created {path}")
    if spec.open_code:
        if have("code"):
            sh(["code", path])
        else:
            print("(VS Code 'code' command not found; skipping open)")
    print(f"  cd {str(path).replace(str(path.home()), '~', 1)}")
    return 0
