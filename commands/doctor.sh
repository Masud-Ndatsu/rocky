# desc: check that your dev toolchain is installed
set -uo pipefail
ok=0; bad=0
chk() { # name cmd...
  local n="$1"; shift
  if v=$("$@" 2>&1 | head -1) && command -v "$1" >/dev/null; then printf "  \033[32m✓\033[0m %-8s %s\n" "$n" "$v"; ok=$((ok+1)); else printf "  \033[31m✗\033[0m %-8s missing\n" "$n"; bad=$((bad+1)); fi
}
chk git git --version; chk node node -v; chk pnpm pnpm -v; chk uv uv --version
chk go go version; chk docker docker --version; chk gh gh --version
chk jq jq --version; chk rg rg --version; chk fd fd --version; chk fzf fzf --version
echo; echo "$ok ok, $bad missing"; [ "$bad" = 0 ]
