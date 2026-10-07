# desc: open a project in VS Code (rocky open <name>, or no name to pick with fzf)
set -euo pipefail
ROOT="${PROJECTS_ROOT:-$HOME/projects}"
q="${1:-}"
[ "$q" != "-h" ] && [ "$q" != "--help" ] || { echo "Usage: rocky open [name|category/name]"; exit 0; }

mapfile -t all < <(find "$ROOT" -mindepth 2 -maxdepth 2 -type d ! -name '.*' | sed "s#^$ROOT/##" | sort)
[ "${#all[@]}" -gt 0 ] || { echo "rocky: no projects under $ROOT" >&2; exit 1; }

launch() { echo "opening ${1}"; code "$ROOT/$1"; }

if [ -n "$q" ]; then
  # 1) exact: category/name or bare name
  exact=(); for p in "${all[@]}"; do [ "$p" = "$q" ] || [ "${p#*/}" = "$q" ] && exact+=("$p"); done
  if [ "${#exact[@]}" -eq 1 ]; then launch "${exact[0]}"; exit 0; fi
  # 2) one partial match (case-insensitive)
  part=(); for p in "${all[@]}"; do [[ "${p,,}" == *"${q,,}"* ]] && part+=("$p"); done
  if [ "${#part[@]}" -eq 1 ]; then launch "${part[0]}"; exit 0; fi
  if [ "${#part[@]}" -eq 0 ] && [ "${#exact[@]}" -eq 0 ]; then
    echo "rocky: no project matching '$q'" >&2
    echo "Try: rocky list" >&2; exit 1
  fi
  # several matches -> let fzf choose among them
  cand=("${exact[@]+"${exact[@]}"}"); [ "${#cand[@]}" -gt 1 ] || cand=("${part[@]}")
else
  cand=("${all[@]}")
fi

command -v fzf >/dev/null || { echo "rocky: several matches and fzf is missing:" >&2; printf '  %s\n' "${cand[@]}" >&2; exit 1; }
[ -t 0 ] && [ -t 1 ] || { echo "rocky: several matches; pass category/name:" >&2; printf '  %s\n' "${cand[@]}" >&2; exit 1; }
sel=$(printf '%s\n' "${cand[@]}" | fzf --height=~15 --reverse --prompt="open > ") || exit 0
[ -n "$sel" ] && launch "$sel"
