#!/usr/bin/env bash
set -e

transport=$(dirname "$0")/../references/transports.md
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
scratch="$tmp/host"
repo="$tmp/review worktree"
mkdir -p "$scratch/tool bin" "$repo" "$tmp/entry/caller"
awk -v dir="$scratch" '/^## Native executable$/ { file = "bind" }
     /^## Codex CLI / { file = "launch" }
     file && /^```bash$/ { block = 1; next }
     block && /^```$/ { block = 0; file = ""; next }
     block { print > (dir "/" file) }' "$transport"
test -s "$scratch/bind"
test -s "$scratch/launch"

# This host-only recorder supports the discovery failure and final dispatch cases.
cat > "$scratch/tool bin/codex" <<'NATIVE'
#!/bin/sh
set -eu
case "$1 $2" in
  'mcp list') pwd -P > "$scratch/discovery-cwd"; exit 17 ;;
  'exec --cd') test "$3" = "$repo" ;;
  *) exit 2 ;;
esac
test "$(pwd -P)" = "$caller"
while [ "$1" != --output-last-message ]; do shift; done
printf 'fixture report' > "$2"
cat
printf 'fixture diagnostic' >&2
exit 23
NATIVE
chmod +x "$scratch/tool bin/codex"
export scratch UV_OFFLINE=1 UV_PYTHON_DOWNLOADS=never
codex() { return 99; }  # A bare lookup during the test must never contact a live service.
cd "$tmp/entry/caller"
caller=$(pwd -P)
cli=codex
# The same trusted installation is selectable from different host contexts.
(cd "$scratch" && PATH="tool bin:$PATH" && source "$scratch/bind" &&
  test "$seat_bin" -ef "$scratch/tool bin/codex")
(cli="$scratch/tool bin/codex" && source "$scratch/bind" && test "$seat_bin" = "$cli")
export PATH="../../host/tool bin:$PATH"
source "$scratch/bind"
test "$seat_bin" -ef "$scratch/tool bin/codex"
[[ "$seat_bin" == /* ]]

effort=xhigh
launch_review() { source "$scratch/launch"; }
set +e
launch_review
status=$?
set -e
test "$status" -eq 1
test "$(cat "$scratch/discovery-cwd")" = "$(cd "$repo" && pwd -P)"
test "$(pwd -P)" = "$caller"

# Keep the published directory transitions and dispatch in one invocation.
# Supply fixture flags in place of the permission preflight for this recorder.
awk '/^tmp_phys=/ { preflight = 1 }
     /^# Dispatch from the caller directory/ { preflight = 0; dispatch = 1 }
     !preflight { print }
     END { if (!dispatch) exit 1 }' "$scratch/launch" > "$scratch/dispatch"
export caller repo
unset caller_dir
model=gpt-6.2-astra
codex_disable=(--disable plugins)
codex_cfg_args=(-c 'sandbox_mode="read-only"')
attempt='../../host'
prompt="$attempt/input bytes"; report="$attempt/report"
events="$attempt/events"; diagnostics="$attempt/diagnostics"
printf 'input bytes\n\n' > "$prompt"
set +e
source "$scratch/dispatch"
status=$?
set -e
test "$status" -eq 23
cmp "$prompt" "$events"
test "$(cat "$report")" = 'fixture report'
test "$(cat "$diagnostics")" = 'fixture diagnostic'
echo 'consilium: bound Codex preserves project discovery, caller-relative dispatch files and exit status'
