# desc: list your projects by category (rocky list [category])
set -euo pipefail
ROOT="${PROJECTS_ROOT:-$HOME/projects}"
cats=("${1:-}"); [ -n "${cats[0]}" ] || cats=(personal work clients learning experiments)
for c in "${cats[@]}"; do
  [ -d "$ROOT/$c" ] || continue
  echo "$c"
  for p in "$ROOT/$c"/*/; do
    [ -d "$p" ] || continue
    n=$(basename "$p"); last="-"
    [ -d "$p/.git" ] && last=$(git -C "$p" log -1 --format=%cs 2>/dev/null || echo "-")
    printf "  %-34s %s\n" "$n" "$last"
  done
done
