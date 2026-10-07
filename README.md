# rocky

Personal dev assistant: `rocky <command>`.

| Command | What it does |
|---|---|
| `rocky new` | create a project: monolith, monorepo or microservices (interactive when run with no args) |
| `rocky list [category]` | list projects under `~/projects` with last commit date |
| `rocky open [name]` | open a project in VS Code (`rocky open bliz-api`, or pick with fzf) |
| `rocky doctor` | check the dev toolchain |

Aliases: `np`, `newproject` → `new`; `ls`, `projects` → `list`.

## Install

```bash
./install.sh     # symlinks bin/rocky into ~/.local/bin
```

## Add a command

Drop `commands/<name>.sh` in this repo. Its `# desc: ...` line shows up in `rocky help`.

## Notes

- `PROJECTS_ROOT` overrides `~/projects` (used for scratch tests).
- Generated projects always ignore `.env` and keep `.env.example`.
