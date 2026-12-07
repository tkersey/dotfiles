#!/usr/bin/env bash
set -eu

tests=$(cd "$(dirname "$0")" && pwd -P)
consilium_skill_root=$(cd "$tests/.." && pwd -P)
transport="$consilium_skill_root/references/transports.md"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
scratch="$tmp/host"
repo="$tmp/review worktree"
mkdir -p "$scratch/tool bin" "$repo" "$tmp/entry/caller"
for block in 'Host toolchain' 'Native executable' 'Host JSON' 'Host Python' 'Codex CLI'; do
  awk -v heading="$block" -f "$tests/transport-block.awk" "$transport" > "$scratch/$block"
done
launch="$scratch/Codex CLI"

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
real_uv=$(type -P uv)
# Keep an explicit caller-relative encoder anchored at fixture entry.
source "$scratch/Host JSON"
JAQ_BIN=$json_tool
# Two valid host interpreters make the caller's choice observable.
"$real_uv" venv --no-project --quiet --python "$("$real_uv" python find --system)" "$tmp/selected Python"
python_bin="$tmp/selected Python/bin/python"
installed_dirs=("${real_uv%/*}" /usr/bin /bin)
cd "$tmp/entry/caller"
caller=$(pwd -P)
cli=codex
# The same trusted installation is selectable from different host contexts.
(cd "$scratch" && host_dirs=("tool bin" "${installed_dirs[@]}") &&
  source "$scratch/Host toolchain" && source "$scratch/Native executable" &&
  test "$seat_bin" -ef "$scratch/tool bin/codex")
(cli="$scratch/tool bin/codex" && source "$scratch/Native executable" && test "$seat_bin" = "$cli")
(cli="../../host/tool bin/codex" && source "$scratch/Native executable" &&
  test "$seat_bin" -ef "$scratch/tool bin/codex")
host_dirs=("../../host/tool bin" "${installed_dirs[@]}")
PATH=.
source "$scratch/Host toolchain"
source "$scratch/Native executable"
test "$seat_bin" -ef "$scratch/tool bin/codex"
[[ "$seat_bin" == /* ]]

# Record just the host helper invocation, delegating to the installed uv.
export real_uv
cat > "$scratch/tool bin/uv" <<'UV'
#!/bin/sh
pwd -P >> "$scratch/uv-cwd"
exec "$real_uv" "$@"
UV
chmod +x "$scratch/tool bin/uv"
source "$scratch/Host JSON"
source "$scratch/Host Python"
printf '%s\n' 3.250.0 > .python-version
effort=xhigh
launch_review() { source "$launch"; }
set +e
launch_review
status=$?
set -e
test "$status" -eq 1
test "$(cat "$scratch/discovery-cwd")" = "$(cd "$repo" && pwd -P)"
test "$(pwd -P)" = "$caller"
test "$(cat "$scratch/uv-cwd")" = "$caller"
test "$("${host_python[@]}" -c 'import sys; print(sys.prefix)')" -ef "$tmp/selected Python"

# Inspect the generated permissions for a caller-relative reference and peer directory.
awk '/^mcp_json=/ { discovery = 1 }
     /^ro_fs=/ { discovery = 0 }
     /^codex_cfg_args=/ { print "cat <<< \"$ro_fs\""; print ")"; exit }
     !discovery { print }' "$launch" > "$scratch/profile"
(
  repo=/consilium-transport-fixture/repo
  git_dir="$repo/.git"; git_common="$git_dir"
  ln -s /consilium-transport-fixture/reference "frozen reference"
  mkdir "peer state"
  mkdir -p 'temp root/leaf' 'temp root/tmp' tmp
  ln -s 'temp root/leaf' 'temp link'
  export TMPDIR='temp link/../tmp'
  refs=("frozen reference"); peer_state=("peer state")
  source "$scratch/profile" > "$scratch/profile.txt"
  grep -Fq '"/consilium-transport-fixture/reference"="read"' "$scratch/profile.txt"
  for denied in "$caller/peer state" "$caller/temp root/tmp"; do
    key=$("${host_python[@]}" -c \
      'import json, sys; print(json.dumps(sys.argv[1], ensure_ascii=False))' "$denied")
    grep -Fq "$key=\"none\"" "$scratch/profile.txt"
  done
)

# Exercise the published host setup and dispatch in one invocation.
# Supply fixture flags in place of the permission preflight for this recorder.
awk '/^tmp_phys=/ { preflight = 1 }
     /^# Dispatch from the caller directory/ { preflight = 0; dispatch = 1 }
     !preflight { print }
     END { if (!dispatch) exit 1 }' "$launch" > "$scratch/dispatch"
export caller repo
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
