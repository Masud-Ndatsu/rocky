"""Builds the files and runs the tools for a Spec."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from rocky.spec import Spec
from rocky.util import RockyError, info, run

GH_USER = "Masud-Ndatsu"

# ---------- small helpers ----------


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def write_if_missing(path: Path, text: str) -> None:
    if not path.exists():
        write(path, text)


def node_major() -> str:
    return run(["node", "-p", "process.versions.node.split('.')[0]"], capture=True).stdout.strip()


def pm_version(pm: str) -> str:
    return run([pm, "--version"], capture=True).stdout.strip().splitlines()[0]


def dlx(pm: str) -> list[str]:
    return {"pnpm": ["pnpm", "dlx"], "npm": ["npx"], "yarn": ["yarn", "dlx"], "bun": ["bunx"]}[pm]


def add_dev(pm: str, cwd: Path, *packages: str) -> None:
    cmd = ["npm", "install", "-D"] if pm == "npm" else [pm, "add", "-D"]
    run([*cmd, *packages], cwd=cwd)


def run_script(pm: str) -> str:
    return "npm run" if pm == "npm" else pm


def set_package_name(package_json: Path, name: str) -> None:
    data = json.loads(package_json.read_text())
    data["name"] = name
    package_json.write_text(json.dumps(data, indent=2) + "\n")


# ---------- templates ----------

TSCONFIG = """{
  "compilerOptions": {
    "target": "ES2023",
    "module": "NodeNext",
    "moduleResolution": "NodeNext",
    "strict": true,
    "noUncheckedIndexedAccess": true,
    "esModuleInterop": true,
    "skipLibCheck": true,
    "types": ["node"],
    "outDir": "dist",
    "rootDir": "src"
  },
  "include": ["src"]
}
"""

API_INDEX = """import { createServer } from "node:http";

const port = Number(process.env.PORT ?? 3000);

createServer((req, res) => {
  if (req.url === "/health") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ status: "ok" }));
    return;
  }
  res.writeHead(404).end();
}).listen(port, () => console.log(`listening on :${port}`));
"""

WORKER_INDEX = """const intervalMs = Number(process.env.WORKER_INTERVAL_MS ?? 5000);

async function tick(): Promise<void> {
  console.log(`[worker] tick ${new Date().toISOString()}`);
}

setInterval(() => void tick().catch(console.error), intervalMs);
console.log("[worker] started");
"""

NODE_DOCKERFILE = """FROM node:24-alpine
WORKDIR /app
RUN corepack enable
COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY . .
RUN pnpm build
ENV NODE_ENV=production PORT=3000
EXPOSE 3000
CMD ["node", "dist/index.js"]
"""

GO_MAIN_HELLO = """package main

import "fmt"

func main() {
\tfmt.Println("hello")
}
"""

GO_MAIN_SERVICE = """package main

import (
\t"fmt"
\t"log"
\t"net/http"
\t"os"
)

func main() {
\tport := os.Getenv("PORT")
\tif port == "" {
\t\tport = "3000"
\t}
\thttp.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
\t\tw.Header().Set("Content-Type", "application/json")
\t\tfmt.Fprint(w, `{"status":"ok"}`)
\t})
\tlog.Fatal(http.ListenAndServe(":"+port, nil))
}
"""

GO_DOCKERFILE = """FROM golang:1.27-alpine AS build
WORKDIR /src
COPY go.mod ./
RUN go mod download
COPY . .
RUN CGO_ENABLED=0 go build -o /out/app .

FROM alpine:3.22
COPY --from=build /out/app /app
ENV PORT=3000
EXPOSE 3000
CMD ["/app"]
"""

PY_MAIN_SERVICE = """import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            body = json.dumps({"status": "ok"}).encode()
            self.send_response(200)
            self.send_header("content-type", "application/json")
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()


HTTPServer(("0.0.0.0", int(os.environ.get("PORT", "3000"))), Handler).serve_forever()
"""

PY_DOCKERFILE = """FROM python:3.14-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY . .
ENV PORT=3000
EXPOSE 3000
CMD ["uv", "run", "--no-dev", "main.py"]
"""

TURBO_JSON = """{
  "$schema": "https://turborepo.dev/schema.json",
  "tasks": {
    "build": { "dependsOn": ["^build"], "outputs": ["dist/**", ".next/**", "!.next/cache/**"] },
    "dev": { "cache": false, "persistent": true },
    "lint": { "dependsOn": ["^lint"] },
    "check-types": { "dependsOn": ["^check-types"] },
    "test": { "dependsOn": ["^build"] }
  }
}
"""

BASE_GITIGNORE = """node_modules/
dist/
build/
coverage/
.turbo/
.next/
.venv/
__pycache__/
*.log
.DS_Store
"""

SECRETS_GITIGNORE = """
# secrets — never commit
.env
.env.*
!.env.example
*.pem
*.key
"""

EDITORCONFIG = """root = true

[*]
charset = utf-8
end_of_line = lf
indent_style = space
indent_size = 2
insert_final_newline = true
trim_trailing_whitespace = true

[*.{py,go}]
indent_size = 4

[Makefile]
indent_style = tab
"""

POSTGRES_SERVICE = """  postgres:
    image: postgres:17
    restart: unless-stopped
    environment:
      POSTGRES_USER: ${POSTGRES_USER:-postgres}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?set POSTGRES_PASSWORD in .env}
      POSTGRES_DB: ${POSTGRES_DB:-app}
    ports:
      - "${POSTGRES_PORT:-5432}:5432"
    volumes:
      - postgres_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER:-postgres}"]
      interval: 5s
      timeout: 3s
      retries: 10
"""

REDIS_SERVICE = """  redis:
    image: redis:8
    restart: unless-stopped
    ports:
      - "${REDIS_PORT:-6379}:6379"
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
"""

# ---------- generated config files (pure functions: easy to test) ----------


def env_example(spec: Spec) -> str:
    db = spec.name.replace("-", "_")
    lines = ["# Copy to .env and fill in. Placeholders only — never real secrets."]
    if spec.pg:
        lines += [
            "POSTGRES_USER=postgres",
            "POSTGRES_PASSWORD=change-me",
            f"POSTGRES_DB={db}",
            "POSTGRES_PORT=5432",
            f"DATABASE_URL=postgresql://postgres:change-me@localhost:5432/{db}",
        ]
    if spec.redis:
        lines += ["REDIS_PORT=6379", "REDIS_URL=redis://localhost:6379"]
    if spec.arch == "monolith" and spec.stack in ("api", "nest"):
        lines.append("PORT=3000")
    if spec.arch == "monolith" and spec.stack == "expo":
        lines.append(
            "# Only EXPO_PUBLIC_* values are bundled into the app (public). No secrets here."
        )
        lines.append("EXPO_PUBLIC_API_URL=http://localhost:3000")
    return "\n".join(lines) + "\n"


def compose(spec: Spec) -> str | None:
    """docker-compose.yaml text, or None when the project needs none."""
    micro = spec.arch == "microservices"
    if not (spec.pg or spec.redis or micro):
        return None
    out = [f"name: {spec.name}", "services:"]
    if micro:
        for index, svc in enumerate(spec.services):
            out += [
                f"  {svc}:",
                f"    build: ./services/{svc}",
                "    restart: unless-stopped",
                "    environment:",
                '      PORT: "3000"',
            ]
            if spec.pg:
                out.append(
                    "      DATABASE_URL: postgresql://${POSTGRES_USER:-postgres}:"
                    "${POSTGRES_PASSWORD:?set POSTGRES_PASSWORD in .env}"
                    "@postgres:5432/${POSTGRES_DB:-app}"
                )
            if spec.redis:
                out.append("      REDIS_URL: redis://redis:6379")
            out += ["    ports:", f'      - "{3001 + index}:3000"']
            if spec.pg or spec.redis:
                out.append("    depends_on:")
                if spec.pg:
                    out.append("      postgres: { condition: service_healthy }")
                if spec.redis:
                    out.append("      redis: { condition: service_healthy }")
    text = "\n".join(out) + "\n"
    if spec.pg:
        text += POSTGRES_SERVICE
    if spec.redis:
        text += REDIS_SERVICE
    if spec.pg or spec.redis:
        text += "volumes:\n"
        if spec.pg:
            text += "  postgres_data:\n"
        if spec.redis:
            text += "  redis_data:\n"
    return text


def workspace_yaml(spec: Spec) -> str:
    # pnpm 11 blocks dependency build scripts unless they are listed here.
    allowed = ["esbuild"]
    if "web" in spec.apps:
        allowed += ["sharp", "unrs-resolver"]
    builds = "".join(f"  {pkg}: true\n" for pkg in allowed)
    return f'packages:\n  - "apps/*"\n  - "packages/*"\nallowBuilds:\n{builds}'


def doc_info(spec: Spec) -> dict[str, str]:
    """Commands and layout text shared by README.md and CLAUDE.md."""
    if spec.arch == "monolith":
        r = run_script(spec.pm)
        if spec.stack == "next":
            dev, checks = f"{r} dev", f"{r} lint && {r} build"
        elif spec.stack == "api":
            dev, checks = f"{r} dev", f"{r} check-types"
        elif spec.stack == "nest":
            dev, checks = f"{r} start:dev", f"{r} lint && {r} test && {r} build"
        elif spec.stack == "expo":
            dev, checks = "npx expo start", "npm run lint"
        elif spec.stack == "py":
            dev, checks = "uv run main.py", "uv run ruff check . && uv run pytest"
        else:
            dev, checks = "go run .", "go vet ./... && go test ./..."
        layout = "single app"
        label = {"py": "uv", "go": "go modules", "expo": "npm"}.get(spec.stack, spec.pm)
    elif spec.arch == "monorepo":
        dev, checks = "pnpm dev", "pnpm lint && pnpm check-types && pnpm test"
        layout = (
            f"pnpm workspace + Turborepo; apps: {', '.join(spec.apps)} (apps/*), "
            "shared code in packages/*"
        )
        label = "pnpm"
    else:
        dev = "docker compose up --build"
        checks = {
            "api": "(cd services/<svc> && pnpm check-types)",
            "go": "(cd services/<svc> && go vet ./... && go test ./...)",
            "py": "(cd services/<svc> && uv run ruff check . && uv run pytest)",
        }[spec.stack]
        layout = (
            f"independent services in services/: {', '.join(spec.services)} ({spec.stack}); "
            "each has its own Dockerfile; ports 3001+ map to :3000"
        )
        label = {"py": "uv", "go": "go modules"}.get(spec.stack, "pnpm")
    return {"dev": dev, "checks": checks, "layout": layout, "label": label}


def readme(spec: Spec) -> str:
    d = doc_info(spec)
    infra = "docker compose up -d\n" if (spec.pg or spec.redis) else ""
    return (
        f"# {spec.name}\n\n"
        f"Architecture: **{spec.arch}** — {d['layout']}\n\n"
        "## Getting started\n\n"
        f"```bash\ncp .env.example .env\n{infra}{d['dev']}\n```\n\n"
        f"## Checks\n\n```bash\n{d['checks']}\n```\n"
    )


def claude_md(spec: Spec) -> str:
    d = doc_info(spec)
    return (
        f"# {spec.name}\n\n"
        f"Architecture: {spec.arch} · Category: {spec.category}\n"
        f"Layout: {d['layout']}\n\n"
        "## Commands\n"
        f"- Dev: `{d['dev']}`\n"
        f"- Checks: `{d['checks']}`\n\n"
        "## Conventions\n"
        "- Never commit `.env`; keep `.env.example` up to date with placeholders.\n"
        f"- Package manager: {d['label']}.\n"
    )


# ---------- node app (api | worker) ----------


def node_app(spec: Spec, path: Path, package: str, kind: str, *, standalone: bool) -> None:
    scripts = {
        "dev": "tsx watch src/index.ts",
        "build": "tsc -p tsconfig.json",
        "start": "node dist/index.js",
        "check-types": "tsc --noEmit",
    }
    data: dict[str, object] = {
        "name": package,
        "version": "0.1.0",
        "private": True,
        "type": "module",
        "scripts": scripts,
    }
    if standalone:
        if spec.pm != "bun":
            data["packageManager"] = f"{spec.pm}@{pm_version(spec.pm)}"
        data["engines"] = {"node": f">={node_major()}"}
        if spec.pm == "pnpm":
            write(path / "pnpm-workspace.yaml", "allowBuilds:\n  esbuild: true\n")
    write(path / "package.json", json.dumps(data, indent=2) + "\n")
    write(path / "tsconfig.json", TSCONFIG)
    write(path / "src" / "index.ts", API_INDEX if kind == "api" else WORKER_INDEX)


# ---------- architectures ----------


def scaffold_monolith(spec: Spec) -> None:
    root = spec.dir
    if spec.stack == "next":
        info("create-next-app")
        run(
            [
                *dlx(spec.pm), "create-next-app@latest", spec.name,
                "--ts", "--tailwind", "--eslint", "--app", "--src-dir",
                "--import-alias", "@/*", f"--use-{spec.pm}", "--disable-git", "--yes",
            ],
            cwd=root.parent,
        )  # fmt: skip
    elif spec.stack == "nest":
        info("nest new")
        run(
            [
                *dlx(spec.pm), "@nestjs/cli@latest", "new", spec.name,
                "--package-manager", spec.pm, "--skip-git", "--strict",
            ],
            cwd=root.parent,
        )  # fmt: skip
    elif spec.stack == "expo":
        info("create-expo-app")
        run(["npx", "--yes", "create-expo-app@latest", spec.name, "--yes"], cwd=root.parent)
        shutil.rmtree(root / ".git", ignore_errors=True)  # rocky makes the initial commit itself
    elif spec.stack == "api":
        node_app(spec, root, spec.name, "api", standalone=True)
        info(f"{spec.pm}: add typescript tsx @types/node")
        add_dev(spec.pm, root, "typescript", "tsx", "@types/node", "prettier")
    elif spec.stack == "py":
        info("uv init")
        run(
            ["uv", "init", "--app", "--no-package", "--no-workspace", "--vcs", "none", spec.name],
            cwd=root.parent,
        )
        run(["uv", "add", "--dev", "ruff", "pytest"], cwd=root)
    else:  # go
        root.mkdir(parents=True)
        run(["go", "mod", "init", f"github.com/{GH_USER}/{spec.name}"], cwd=root)
        write(root / "main.go", GO_MAIN_HELLO)


def scaffold_monorepo(spec: Spec) -> None:
    root = spec.dir
    (root / "apps").mkdir(parents=True)
    write(root / "packages" / ".gitkeep", "")
    package = {
        "name": spec.name,
        "private": True,
        "scripts": {
            "build": "turbo run build",
            "dev": "turbo run dev",
            "lint": "turbo run lint",
            "check-types": "turbo run check-types",
            "test": "turbo run test",
            "format": 'prettier --write "**/*.{ts,tsx,md,json}"',
        },
        "packageManager": f"pnpm@{pm_version('pnpm')}",
        "engines": {"node": f">={node_major()}"},
    }
    write(root / "package.json", json.dumps(package, indent=2) + "\n")
    write(root / "pnpm-workspace.yaml", workspace_yaml(spec))
    write(root / "turbo.json", TURBO_JSON)

    node_packages: list[str] = []
    for app in spec.apps:
        if app == "web":
            info("apps/web: create-next-app")
            run(
                [
                    "pnpm", "dlx", "create-next-app@latest", "web",
                    "--ts", "--tailwind", "--eslint", "--app", "--src-dir",
                    "--import-alias", "@/*", "--use-pnpm", "--skip-install",
                    "--disable-git", "--yes",
                ],
                cwd=root / "apps",
            )  # fmt: skip
            web = root / "apps" / "web"
            set_package_name(web / "package.json", f"@{spec.name}/web")
            for stray in ("pnpm-lock.yaml", "pnpm-workspace.yaml"):
                (web / stray).unlink(missing_ok=True)
        else:
            info(f"apps/{app}")
            package_name = f"@{spec.name}/{app}"
            node_app(spec, root / "apps" / app, package_name, app, standalone=False)
            node_packages.append(package_name)

    info("pnpm install (workspace)")
    run(["pnpm", "add", "-D", "-w", "turbo", "typescript", "prettier"], cwd=root)
    run(["pnpm", "install"], cwd=root)
    for package_name in node_packages:
        run(
            ["pnpm", "--filter", package_name, "add", "-D", "typescript", "tsx", "@types/node"],
            cwd=root,
        )


def scaffold_microservices(spec: Spec) -> None:
    services = spec.dir / "services"
    services.mkdir(parents=True)
    for svc in spec.services:
        path = services / svc
        info(f"services/{svc} ({spec.stack})")
        if spec.stack == "api":
            node_app(spec, path, svc, "api", standalone=True)
            add_dev(spec.pm, path, "typescript", "tsx", "@types/node")
            write(path / "Dockerfile", NODE_DOCKERFILE)
            write(path / ".dockerignore", "node_modules\ndist\n.env\n.env.*\n!.env.example\n")
        elif spec.stack == "go":
            path.mkdir()
            run(["go", "mod", "init", f"github.com/{GH_USER}/{spec.name}/{svc}"], cwd=path)
            write(path / "main.go", GO_MAIN_SERVICE)
            write(path / "Dockerfile", GO_DOCKERFILE)
        else:  # py
            run(
                ["uv", "init", "--app", "--no-package", "--no-workspace", "--vcs", "none", svc],
                cwd=services,
            )
            run(["uv", "add", "--dev", "ruff", "pytest"], cwd=path)
            write(path / "main.py", PY_MAIN_SERVICE)
            write(path / "Dockerfile", PY_DOCKERFILE)
            write(path / ".dockerignore", ".venv\n__pycache__\n.env\n.env.*\n!.env.example\n")


# ---------- common files + git ----------


def write_common_files(spec: Spec) -> None:
    root = spec.dir
    gitignore = root / ".gitignore"
    existing = gitignore.read_text() if gitignore.exists() else None
    if existing is None or "!.env.example" not in existing.splitlines():
        # Secrets rules go last so they win over anything create-next-app wrote.
        write(gitignore, (existing if existing is not None else BASE_GITIGNORE) + SECRETS_GITIGNORE)
    current = gitignore.read_text()
    if "*.tsbuildinfo" not in current.splitlines():
        write(gitignore, current.rstrip("\n") + "\n\n# TypeScript build info\n*.tsbuildinfo\n")
    write_if_missing(root / ".env.example", env_example(spec))
    write_if_missing(root / ".editorconfig", EDITORCONFIG)
    text = compose(spec)
    if text:
        write_if_missing(root / "docker-compose.yaml", text)
    write_if_missing(root / "README.md", readme(spec))
    write_if_missing(root / "CLAUDE.md", claude_md(spec))


def init_git(spec: Spec) -> None:
    root = spec.dir
    info("git init + initial commit")
    run(["git", "init", "-q", "-b", "main"], cwd=root)
    run(["git", "add", "-A"], cwd=root)
    run(["git", "commit", "-q", "-m", "chore: initial scaffold"], cwd=root)
    if spec.gh:
        info("gh repo create (private, not pushed)")
        result = run(
            ["gh", "repo", "create", spec.name, "--private", "--source", ".", "--remote", "origin"],
            cwd=root, capture=True, check=False,
        )  # fmt: skip
        if result.returncode == 0:
            print(f"created private repo; push with: git -C '{root}' push -u origin main")
        else:
            print("gh repo create failed (not pushed); run it manually")


def create(spec: Spec) -> Path:
    spec.dir.parent.mkdir(parents=True, exist_ok=True)
    builders = {
        "monolith": scaffold_monolith,
        "monorepo": scaffold_monorepo,
        "microservices": scaffold_microservices,
    }
    builders[spec.arch](spec)
    if not spec.dir.is_dir():
        raise RockyError(f"scaffold failed: {spec.dir} was not created")
    info("common files")
    write_common_files(spec)
    if spec.git:
        init_git(spec)
    return spec.dir
