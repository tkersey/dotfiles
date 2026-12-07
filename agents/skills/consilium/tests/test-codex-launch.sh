#!/usr/bin/env bash
set -e

transport=$(dirname "$0")/../references/transports.md
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
scratch="$tmp/host"
repo="$tmp/review worktree"
mkdir "$scratch" "$repo"
awk '/^## Codex CLI / { section = 1 }
     section && /^```bash$/ { block = 1; next }
     block && /^```$/ { exit }
     block { print }' "$transport" > "$scratch/launch"
test -s "$scratch/launch"

# Stop the published launch at project-scoped MCP discovery, before a model call.
codex() {
  [[ "$1 $2" == "mcp list" ]] || return 2
  pwd -P > "$scratch/discovery-cwd"
  return 17
}
launch_review() { source "$scratch/launch"; }

cd "$repo"
caller=$(pwd -P)
effort=xhigh
export UV_OFFLINE=1 UV_PYTHON_DOWNLOADS=never
if launch_review; then exit 1; else status=$?; fi
test "$status" -eq 1
test "$(cat "$scratch/discovery-cwd")" = "$caller"
test "$(pwd -P)" = "$caller"
echo 'consilium: Codex preflight failure returns control in the original directory'
