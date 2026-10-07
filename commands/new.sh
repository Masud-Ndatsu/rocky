#!/usr/bin/env bash
# desc: create a project (monolith | monorepo | microservices)
# rocky new — scaffold a project under ~/projects/<category>/<name>
set -euo pipefail

ROOT="${PROJECTS_ROOT:-$HOME/projects}"
CATEGORIES="personal work clients learning experiments"
ARCHS="monolith monorepo microservices"
STACKS="next api py go"
GH_USER="Masud-Ndatsu"

usage() {
  cat <<EOF
Usage: rocky new [name] [options]      (no name = interactive menus)

  -c, --category <c>   $CATEGORIES   (default: personal)
  -a, --arch <a>       $ARCHS   (default: monolith)
  -t, --type <t>       stack: $STACKS   (default: next; microservices: api)
      --pm <pm>        pnpm npm yarn bun (monolith next/api only; default: pnpm)
      --apps <list>    monorepo apps, comma-separated: web,api,worker (default: web,api)
      --services <l>   microservices names, comma-separated (e.g. auth,orders)
      --pg             PostgreSQL via docker compose
      --redis          Redis via docker compose
      --gh             create a private GitHub repo (no push)
      --no-git         skip git init and the initial commit
      --no-code        don't open the project in VS Code when done (opens by default)
  -i, --interactive    pick everything from menus
  -h, --help

Architectures:
  monolith       one app. Stacks: next (Next.js), api (Node+TS), py (uv), go
  monorepo       pnpm workspace + Turborepo: apps/web, apps/api, apps/worker
  microservices  services/<name>/ each standalone (api | go | py) + Dockerfile,
                 all wired in docker-compose.yaml (ports 3001, 3002, ...)

Examples:
  rocky new my-app
  rocky new shop -a monorepo --apps web,api,worker --pg --redis
  rocky new platform -c work -a microservices -t go --services auth,orders,billing --pg --gh
EOF
}

die() { echo "rocky new: $*" >&2; exit 1; }
info() { printf '\033[1;34m==>\033[0m %s\n' "$*"; }

category=personal arch=monolith type=next pm=pnpm apps="web,api" services=""
pg=0 redis=0 gh=0 git=1 open_code=1 name="" interactive=0
category_set=0 arch_set=0 type_set=0 pm_set=0 apps_set=0 services_set=0

while [ $# -gt 0 ]; do
  case "$1" in
    -c|--category) category="${2:-}"; category_set=1; shift 2 ;;
    -a|--arch)     arch="${2:-}"; arch_set=1; shift 2 ;;
    -t|--type)     type="${2:-}"; type_set=1; shift 2 ;;
    --pm)          pm="${2:-}"; pm_set=1; shift 2 ;;
    --apps)        apps="${2:-}"; apps_set=1; shift 2 ;;
    --services)    services="${2:-}"; services_set=1; shift 2 ;;
    --pg)          pg=1; shift ;;
    --redis)       redis=1; shift ;;
    --gh)          gh=1; shift ;;
    --no-git)      git=0; shift ;;
    --code)        open_code=1; shift ;;
    --no-code)     open_code=0; shift ;;
    -i|--interactive) interactive=1; shift ;;
    -h|--help)     usage; exit 0 ;;
    -*)            die "unknown option: $1 (try --help)" ;;
    *)             [ -z "$name" ] || die "only one project name allowed"; name="$1"; shift ;;
  esac
done

# legacy: -t monorepo
if [ "$type" = monorepo ]; then arch=monorepo; arch_set=1; type=next; type_set=0; fi

# ---------- interactive wizard ----------

pick() { # prompt, options... -> chosen line on stdout
  local prompt="$1"; shift
  printf '%s\n' "$@" | fzf --height=~12 --reverse --prompt="$prompt > " --no-multi || true
}

[ -n "$name" ] || interactive=1
if [ "$interactive" = 1 ]; then
  [ -t 0 ] && [ -t 1 ] || die "interactive mode needs a terminal; pass a name and flags"
  command -v fzf >/dev/null || die "fzf not found (needed for interactive mode)"
  [ -n "$name" ] || read -r -p "Project name (kebab-case): " name

  if [ "$category_set" = 0 ]; then
    category=$(pick "category" personal work clients learning experiments)
    [ -n "$category" ] || die "cancelled"
  fi
  if [ "$arch_set" = 0 ]; then
    arch=$(pick "architecture" \
      "monolith       one app" \
      "monorepo       workspace of apps + shared packages (Turborepo)" \
      "microservices  independent services + docker compose" | awk '{print $1}')
    [ -n "$arch" ] || die "cancelled"
  fi

  case "$arch" in
    monolith)
      if [ "$type_set" = 0 ]; then
        type=$(pick "stack" \
          "next  Next.js (TS, Tailwind, App Router)" \
          "api   Node + TypeScript API" \
          "py    Python with uv" \
          "go    Go module" | awk '{print $1}')
        [ -n "$type" ] || die "cancelled"
      fi
      if [ "$pm_set" = 0 ] && { [ "$type" = next ] || [ "$type" = api ]; }; then
        avail=(pnpm); for t in npm yarn bun; do command -v "$t" >/dev/null && avail+=("$t"); done
        pm=$(pick "package manager" "${avail[@]}")
        [ -n "$pm" ] || die "cancelled"
      fi
      ;;
    monorepo)
      if [ "$apps_set" = 0 ]; then
        sel=$(printf '%s\n' \
            "web     Next.js frontend" \
            "api     Node + TS HTTP API" \
            "worker  Node + TS background worker" \
          | fzf --multi --height=~12 --reverse --prompt="apps (Tab = select, Enter = confirm) > " \
          | awk '{print $1}' || true)
        [ -n "$sel" ] || die "select at least one app"
        apps=$(echo "$sel" | paste -sd, -)
      fi
      ;;
    microservices)
      if [ "$type_set" = 0 ]; then
        type=$(pick "service stack" \
          "api  Node + TypeScript" \
          "go   Go" \
          "py   Python (uv)" | awk '{print $1}')
        [ -n "$type" ] || die "cancelled"
      fi
      if [ "$services_set" = 0 ]; then
        read -r -p "Service names, comma-separated (e.g. auth,orders): " services
      fi
      ;;
  esac

  extras=$(printf '%s\n' \
      "pg      PostgreSQL (docker compose)" \
      "redis   Redis (docker compose)" \
      "gh      Create private GitHub repo" \
      "no-code Do not open in VS Code when done" \
      "no-git  Skip git init" \
    | fzf --multi --height=~12 --reverse --prompt="extras (Tab = select, Enter = confirm) > " \
          --header="none selected = just the basics" | awk '{print $1}' || true)
  for e in $extras; do
    case "$e" in pg) pg=1;; redis) redis=1;; gh) gh=1;; no-code) open_code=0;; no-git) git=0;; esac
  done
fi

# ---------- validation ----------

[ -n "$name" ] || { usage; exit 1; }
[[ "$name" =~ ^[a-z0-9][a-z0-9-]*$ ]] || die "name must be kebab-case (a-z, 0-9, -): '$name'"
[[ " $CATEGORIES " == *" $category "* ]] || die "category must be one of: $CATEGORIES"
[[ " $ARCHS " == *" $arch "* ]] || die "arch must be one of: $ARCHS"
[[ " pnpm npm yarn bun " == *" $pm "* ]] || die "pm must be one of: pnpm npm yarn bun"
[ "$gh" = 0 ] || [ "$git" = 1 ] || die "--gh needs git (drop --no-git)"

case "$arch" in
  monolith)
    [[ " $STACKS " == *" $type "* ]] || die "type must be one of: $STACKS"
    ;;
  monorepo)
    [ "$pm" = pnpm ] || die "monorepo uses pnpm only"
    [ -n "$apps" ] || die "--apps needs at least one of: web,api,worker"
    IFS=, read -ra app_list <<<"$apps"
    for a in "${app_list[@]}"; do
      [[ " web api worker " == *" $a "* ]] || die "unknown app '$a' (web, api, worker)"
    done
    ;;
  microservices)
    [ "$type_set" = 1 ] || type=api
    [[ " api go py " == *" $type "* ]] || die "microservices stack must be one of: api go py"
    [ "$pm" = pnpm ] || die "microservices Node services use pnpm only"
    [ -n "$services" ] || die "--services needs at least one name (e.g. auth,orders)"
    IFS=, read -ra svc_list <<<"$services"
    seen=" "
    for s in "${svc_list[@]}"; do
      [[ "$s" =~ ^[a-z0-9][a-z0-9-]*$ ]] || die "service name must be kebab-case: '$s'"
      [[ "$seen" != *" $s "* ]] || die "duplicate service: $s"
      seen+="$s "
    done
    ;;
esac

dir="$ROOT/$category/$name"
[ ! -e "$dir" ] || die "already exists: $dir"

need() { command -v "$1" >/dev/null || die "$1 not found"; }
case "$arch" in
  monolith)
    case "$type" in
      next|api) need "$pm" ;; py) need uv ;; go) need go ;;
    esac ;;
  monorepo) need pnpm ;;
  microservices)
    case "$type" in api) need pnpm ;; py) need uv ;; go) need go ;; esac ;;
esac
need git
mkdir -p "$ROOT/$category"

# ---------- helpers ----------

write_if_missing() { # path  (content on stdin)
  if [ -e "$1" ]; then cat >/dev/null; else cat >"$1"; fi
}
node_major() { node -p 'process.versions.node.split(".")[0]'; }
dlx_cmd() { case "$pm" in pnpm) echo "pnpm dlx";; npm) echo "npx";; yarn) echo "yarn dlx";; bun) echo "bunx";; esac; }
pm_version() { "$pm" --version 2>/dev/null | head -1; }
add_dev() { case "$pm" in npm) npm install -D "$@";; *) "$pm" add -D "$@";; esac; }
run_cmd() { case "$pm" in npm) echo "npm run";; *) echo "$pm";; esac; }
set_pkg_name() { # package.json newname
  local tmp; tmp=$(mktemp); jq --arg n "$2" '.name=$n' "$1" >"$tmp" && mv "$tmp" "$1"
}

# ---------- node app (api | worker) ----------
# node_app <path> <pkgname> <api|worker> <standalone 1|0>
node_app() {
  local path="$1" pkg="$2" kind="$3" standalone="$4"
  mkdir -p "$path/src"
  if [ "$standalone" = 1 ] && [ "$pm" = pnpm ]; then
    # pnpm 11 blocks dependency build scripts unless allowed (tsx -> esbuild)
    printf 'allowBuilds:\n  esbuild: true\n' >"$path/pnpm-workspace.yaml"
  fi
  {
    echo '{'
    echo "  \"name\": \"$pkg\","
    echo '  "version": "0.1.0",'
    echo '  "private": true,'
    echo '  "type": "module",'
    echo '  "scripts": {'
    echo '    "dev": "tsx watch src/index.ts",'
    echo '    "build": "tsc -p tsconfig.json",'
    echo '    "start": "node dist/index.js",'
    echo '    "check-types": "tsc --noEmit"'
    if [ "$standalone" = 1 ]; then
      echo '  },'
      if [ "$pm" != bun ]; then echo "  \"packageManager\": \"$pm@$(pm_version)\","; fi
      echo "  \"engines\": { \"node\": \">=$(node_major)\" }"
    else
      echo '  }'
    fi
    echo '}'
  } >"$path/package.json"
  cat >"$path/tsconfig.json" <<'EOF'
{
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
EOF
  if [ "$kind" = api ]; then
    cat >"$path/src/index.ts" <<'EOF'
import { createServer } from "node:http";

const port = Number(process.env.PORT ?? 3000);

createServer((req, res) => {
  if (req.url === "/health") {
    res.writeHead(200, { "content-type": "application/json" });
    res.end(JSON.stringify({ status: "ok" }));
    return;
  }
  res.writeHead(404).end();
}).listen(port, () => console.log(`listening on :${port}`));
EOF
  else
    cat >"$path/src/index.ts" <<'EOF'
const intervalMs = Number(process.env.WORKER_INTERVAL_MS ?? 5000);

async function tick(): Promise<void> {
  console.log(`[worker] tick ${new Date().toISOString()}`);
}

setInterval(() => void tick().catch(console.error), intervalMs);
console.log("[worker] started");
EOF
  fi
}

node_dockerfile() { # path
  cat >"$1/Dockerfile" <<'EOF'
FROM node:24-alpine
WORKDIR /app
RUN corepack enable
COPY package.json pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile
COPY . .
RUN pnpm build
ENV NODE_ENV=production PORT=3000
EXPOSE 3000
CMD ["node", "dist/index.js"]
EOF
  printf 'node_modules\ndist\n.env\n.env.*\n!.env.example\n' >"$1/.dockerignore"
}

# ---------- architectures ----------

scaffold_monolith() {
  case "$type" in
    next)
      info "create-next-app"
      (cd "$ROOT/$category" && $(dlx_cmd) create-next-app@latest "$name" \
        --ts --tailwind --eslint --app --src-dir --import-alias "@/*" \
        --use-"$pm" --disable-git --yes)
      ;;
    api)
      node_app "$dir" "$name" api 1
      info "$pm: add typescript tsx @types/node"
      (cd "$dir" && add_dev typescript tsx @types/node prettier)
      ;;
    py)
      info "uv init"
      (cd "$ROOT/$category" && uv init --app --no-package --no-workspace --vcs none "$name")
      (cd "$dir" && uv add --dev ruff pytest)
      ;;
    go)
      mkdir -p "$dir"
      (cd "$dir" && go mod init "github.com/$GH_USER/$name")
      printf 'package main\n\nimport "fmt"\n\nfunc main() {\n\tfmt.Println("hello")\n}\n' >"$dir/main.go"
      ;;
  esac
}

scaffold_monorepo() {
  mkdir -p "$dir/apps" "$dir/packages"
  touch "$dir/packages/.gitkeep"
  cat >"$dir/package.json" <<EOF
{
  "name": "$name",
  "private": true,
  "scripts": {
    "build": "turbo run build",
    "dev": "turbo run dev",
    "lint": "turbo run lint",
    "check-types": "turbo run check-types",
    "test": "turbo run test",
    "format": "prettier --write \"**/*.{ts,tsx,md,json}\""
  },
  "packageManager": "pnpm@$(pnpm --version)",
  "engines": { "node": ">=$(node_major)" }
}
EOF
  cat >"$dir/pnpm-workspace.yaml" <<'EOF'
packages:
  - "apps/*"
  - "packages/*"
allowBuilds:
  esbuild: true
EOF
  if [[ " ${app_list[*]} " == *" web "* ]]; then
    printf '  sharp: true\n  unrs-resolver: true\n' >>"$dir/pnpm-workspace.yaml"
  fi
  cat >"$dir/turbo.json" <<'EOF'
{
  "$schema": "https://turborepo.dev/schema.json",
  "tasks": {
    "build": { "dependsOn": ["^build"], "outputs": ["dist/**", ".next/**", "!.next/cache/**"] },
    "dev": { "cache": false, "persistent": true },
    "lint": { "dependsOn": ["^lint"] },
    "check-types": { "dependsOn": ["^check-types"] },
    "test": { "dependsOn": ["^build"] }
  }
}
EOF
  local a node_pkgs=()
  for a in "${app_list[@]}"; do
    case "$a" in
      web)
        info "apps/web: create-next-app"
        (cd "$dir/apps" && pnpm dlx create-next-app@latest web \
          --ts --tailwind --eslint --app --src-dir --import-alias "@/*" \
          --use-pnpm --skip-install --disable-git --yes)
        set_pkg_name "$dir/apps/web/package.json" "@$name/web"
        rm -f "$dir/apps/web/pnpm-lock.yaml" "$dir/apps/web/pnpm-workspace.yaml"
        ;;
      api|worker)
        info "apps/$a"
        node_app "$dir/apps/$a" "@$name/$a" "$a" 0
        node_pkgs+=("@$name/$a")
        ;;
    esac
  done
  info "pnpm install (workspace)"
  (cd "$dir" && pnpm add -D -w turbo typescript prettier && pnpm install)
  local p
  for p in ${node_pkgs[@]+"${node_pkgs[@]}"}; do
    (cd "$dir" && pnpm --filter "$p" add -D typescript tsx @types/node)
  done
}

scaffold_microservices() {
  mkdir -p "$dir/services"
  local svc path
  for svc in "${svc_list[@]}"; do
    path="$dir/services/$svc"
    info "services/$svc ($type)"
    case "$type" in
      api)
        node_app "$path" "$svc" api 1
        (cd "$path" && add_dev typescript tsx @types/node)
        node_dockerfile "$path"
        ;;
      go)
        mkdir -p "$path"
        (cd "$path" && go mod init "github.com/$GH_USER/$name/$svc")
        cat >"$path/main.go" <<'EOF'
package main

import (
	"fmt"
	"log"
	"net/http"
	"os"
)

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "3000"
	}
	http.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		fmt.Fprint(w, `{"status":"ok"}`)
	})
	log.Fatal(http.ListenAndServe(":"+port, nil))
}
EOF
        cat >"$path/Dockerfile" <<'EOF'
FROM golang:1.27-alpine AS build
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
EOF
        ;;
      py)
        (cd "$dir/services" && uv init --app --no-package --no-workspace --vcs none "$svc")
        (cd "$path" && uv add --dev ruff pytest)
        cat >"$path/main.py" <<'EOF'
import json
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
EOF
        cat >"$path/Dockerfile" <<'EOF'
FROM python:3.14-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY . .
ENV PORT=3000
EXPOSE 3000
CMD ["uv", "run", "--no-dev", "main.py"]
EOF
        printf '.venv\n__pycache__\n.env\n.env.*\n!.env.example\n' >"$path/.dockerignore"
        ;;
    esac
  done
}

case "$arch" in
  monolith) scaffold_monolith ;;
  monorepo) scaffold_monorepo ;;
  microservices) scaffold_microservices ;;
esac
[ -d "$dir" ] || die "scaffold failed: $dir was not created"

# ---------- common files (never overwrite) ----------

info "common files"

# Secrets: ignore every .env except .env.example. Appended last so it wins.
if [ -f "$dir/.gitignore" ] && grep -qxF '!.env.example' "$dir/.gitignore"; then :; else
  if [ ! -f "$dir/.gitignore" ]; then
    cat >"$dir/.gitignore" <<'EOF'
node_modules/
dist/
build/
coverage/
.turbo/
.next/
.venv/
__pycache__/
*.log
.DS_Store
EOF
  fi
  cat >>"$dir/.gitignore" <<'EOF'

# secrets — never commit
.env
.env.*
!.env.example
*.pem
*.key
EOF
fi

dbname="${name//-/_}"
{
  echo "# Copy to .env and fill in. Placeholders only — never real secrets."
  if [ "$pg" = 1 ]; then
    echo "POSTGRES_USER=postgres"
    echo "POSTGRES_PASSWORD=change-me"
    echo "POSTGRES_DB=$dbname"
    echo "POSTGRES_PORT=5432"
    echo "DATABASE_URL=postgresql://postgres:change-me@localhost:5432/$dbname"
  fi
  if [ "$redis" = 1 ]; then
    echo "REDIS_PORT=6379"
    echo "REDIS_URL=redis://localhost:6379"
  fi
  if [ "$arch" = monolith ] && [ "$type" = api ]; then echo "PORT=3000"; fi
  true
} | write_if_missing "$dir/.env.example"

write_if_missing "$dir/.editorconfig" <<'EOF'
root = true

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
EOF

# docker-compose: infra, plus one service per microservice
if [ "$pg" = 1 ] || [ "$redis" = 1 ] || [ "$arch" = microservices ]; then
  {
    echo "name: $name"
    echo "services:"
    if [ "$arch" = microservices ]; then
      port=3001
      for svc in "${svc_list[@]}"; do
        echo "  $svc:"
        echo "    build: ./services/$svc"
        echo "    restart: unless-stopped"
        echo "    environment:"
        echo "      PORT: \"3000\""
        if [ "$pg" = 1 ]; then
          echo "      DATABASE_URL: postgresql://\${POSTGRES_USER:-postgres}:\${POSTGRES_PASSWORD:?set POSTGRES_PASSWORD in .env}@postgres:5432/\${POSTGRES_DB:-app}"
        fi
        if [ "$redis" = 1 ]; then echo "      REDIS_URL: redis://redis:6379"; fi
        echo "    ports:"
        echo "      - \"$port:3000\""
        if [ "$pg" = 1 ] || [ "$redis" = 1 ]; then
          echo "    depends_on:"
          if [ "$pg" = 1 ]; then echo "      postgres: { condition: service_healthy }"; fi
          if [ "$redis" = 1 ]; then echo "      redis: { condition: service_healthy }"; fi
        fi
        port=$((port + 1))
      done
    fi
    if [ "$pg" = 1 ]; then
      cat <<'EOF'
  postgres:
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
EOF
    fi
    if [ "$redis" = 1 ]; then
      cat <<'EOF'
  redis:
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
EOF
    fi
    if [ "$pg" = 1 ] || [ "$redis" = 1 ]; then
      echo "volumes:"
      if [ "$pg" = 1 ]; then echo "  postgres_data:"; fi
      if [ "$redis" = 1 ]; then echo "  redis_data:"; fi
    fi
    true
  } | write_if_missing "$dir/docker-compose.yaml"
fi

# README + CLAUDE.md
infra_up=""
if [ "$pg" = 1 ] || [ "$redis" = 1 ]; then infra_up="docker compose up -d"; fi
case "$arch" in
  monolith)
    case "$type" in
      next|api) r=$(run_cmd); run_dev="$r dev"; checks="$r check-types"
                [ "$type" = next ] && checks="$r lint && $r build" ;;
      py)       run_dev="uv run main.py"; checks="uv run ruff check . && uv run pytest" ;;
      go)       run_dev="go run ."; checks="go vet ./... && go test ./..." ;;
    esac
    layout="single app"; pm_label=$( case "$type" in py) echo uv;; go) echo "go modules";; *) echo "$pm";; esac )
    ;;
  monorepo)
    run_dev="pnpm dev"; checks="pnpm lint && pnpm check-types && pnpm test"
    layout="pnpm workspace + Turborepo; apps: $apps (apps/*), shared code in packages/*"; pm_label=pnpm
    ;;
  microservices)
    run_dev="docker compose up --build"
    case "$type" in
      api) checks="(cd services/<svc> && pnpm check-types)";;
      go)  checks="(cd services/<svc> && go vet ./... && go test ./...)";;
      py)  checks="(cd services/<svc> && uv run ruff check . && uv run pytest)";;
    esac
    layout="independent services in services/: $services ($type); each has its own Dockerfile; ports 3001+ map to :3000"
    pm_label=$( case "$type" in py) echo uv;; go) echo "go modules";; *) echo pnpm;; esac )
    ;;
esac

write_if_missing "$dir/README.md" <<EOF
# $name

Architecture: **$arch** — $layout

## Getting started

\`\`\`bash
cp .env.example .env
$infra_up
$run_dev
\`\`\`

## Checks

\`\`\`bash
$checks
\`\`\`
EOF

write_if_missing "$dir/CLAUDE.md" <<EOF
# $name

Architecture: $arch · Category: $category
Layout: $layout

## Commands
- Dev: \`$run_dev\`
- Checks: \`$checks\`

## Conventions
- Never commit \`.env\`; keep \`.env.example\` up to date with placeholders.
- Package manager: $pm_label.
EOF

# ---------- git ----------

if [ "$git" = 1 ]; then
  info "git init + initial commit"
  (cd "$dir" && git init -q -b main && git add -A && git commit -q -m "chore: initial scaffold")
  if [ "$gh" = 1 ]; then
    info "gh repo create (private, not pushed)"
    if (cd "$dir" && gh repo create "$name" --private --source . --remote origin >/dev/null); then
      echo "created private repo; push with: git -C '$dir' push -u origin main"
    else
      echo "gh repo create failed (not pushed); run it manually"
    fi
  fi
fi

echo
info "created $dir"
if [ "$open_code" = 1 ]; then command -v code >/dev/null && code "$dir" || echo "(VS Code 'code' command not found; skipping open)"; fi
echo "  cd ${dir/#$HOME/\~}"
