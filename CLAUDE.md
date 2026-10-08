# rocky

Python 3.14 CLI (uv, src layout, stdlib only). `cli.py` auto-discovers `commands/*.py`
(each defines NAME, HELP, optional ALIASES, add_arguments, run). Scaffolding lives in `spec.py`
(validation) and `scaffold.py` (templates/builders; config generators are pure functions).

Shared, non-command modules: `projects.py` (find/resolve projects; supports `category/group/name`, a group being a non-project folder holding projects), `todos.py`
(TODO.md parsing/editing). Files in `commands/` must all define NAME/run, so helpers live outside.

Extra project roots live in `~/.config/rocky/config.toml` (`roots = [...]`, `$ROCKY_CONFIG` overrides;
tests point it at a scratch file). Projects under `/mnt/` open in Windows VS Code via `open_in_code`.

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
