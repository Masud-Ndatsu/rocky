# rocky

Personal dev assistant: `rocky <command>`. Python 3.14, stdlib only (uses `fzf` for menus).

| Command | What it does |
|---|---|
| `rocky new` | create a project: monolith, monorepo or microservices (menus when run with no args) |
| `rocky list [category]` | list projects under `~/projects` with last commit date |
| `rocky open [name]` | open a project in VS Code (`rocky open bliz-api`, or pick with fzf) |
| `rocky doctor` | check the dev toolchain |
| `rocky root [add\|rm <path>]` | extra folders scanned for projects (e.g. `/mnt/c/Users/HP/Projects`); stored in `~/.config/rocky/config.toml` |
| `rocky status [project]` | git + todo state of every project (`-d` = only ones needing attention) |
| `rocky todo [add\|done\|rm ...]` | per-project checklist in `TODO.md` (`-p` to pick a project) |
| `rocky audit [project]` | find committed secrets (incl. history), missing `.gitignore` rules, missing lockfiles; exit 1 on serious findings |
| `rocky help [command]` | help |

Aliases: `np`, `newproject`, `newproj` → `new`; `ls`, `projects` → `list`.

## Install

```bash
uv tool install --editable .     # puts `rocky` in ~/.local/bin; edits apply immediately
```

## Develop

```bash
uv run pytest            # tests (scratch dirs only; never touches ~/projects)
uv run ruff check . && uv run ruff format .
```

## Add a command

Create `src/rocky/commands/<name>.py` defining `NAME`, `HELP`, optional `ALIASES`,
`add_arguments(parser)` and `run(args) -> int`. It is discovered automatically.

## Layout

- `cli.py` dispatcher · `util.py` helpers (fzf, subprocess, paths)
- `spec.py` what to build + validation · `scaffold.py` templates and builders
- `commands/` one module per command

`PROJECTS_ROOT` overrides `~/projects`. Generated projects always ignore `.env` and keep `.env.example`.

## License

MIT, see [LICENSE](LICENSE).
