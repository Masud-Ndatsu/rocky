# rocky

Python 3.14 CLI (uv, src layout, stdlib only). `cli.py` auto-discovers `commands/*.py`
(each defines NAME, HELP, optional ALIASES, add_arguments, run). Scaffolding lives in `spec.py`
(validation) and `scaffold.py` (templates/builders; config generators are pure functions).

## Commands
- Tests: `uv run pytest` (always uses a scratch PROJECTS_ROOT)
- Lint/format: `uv run ruff check . && uv run ruff format .`
- Install: `uv tool install --editable .`

## Gotchas
- pnpm 11 blocks dependency build scripts: generated pnpm-workspace.yaml must list `allowBuilds`.
- TypeScript 7 needs `"types": ["node"]` in generated tsconfig.
- uv 0.12 `uv init --app` makes a src package; use `--no-package` for a plain main.py.
- Next.js builds fetch Google Fonts; they fail on a network that can't reach fonts.gstatic.com.
- Manual scaffold tests: `PROJECTS_ROOT=<scratch> rocky new ... --no-code`.
