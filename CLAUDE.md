# rocky

Bash dev assistant. `bin/rocky` is a dispatcher; each command is `commands/<name>.sh` (first lines: `# desc: ...`).
Test scaffolding with `PROJECTS_ROOT=<scratch dir> rocky new ... --no-code` — never against the real ~/projects.
pnpm 11 blocks dependency build scripts: generated pnpm-workspace.yaml must list `allowBuilds`.
