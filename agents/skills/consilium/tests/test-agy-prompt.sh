#!/usr/bin/env bash
set -eu

tests=$(cd "$(dirname "$0")" && pwd -P)
transport="$tests/../references/transports.md"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
scratch="$tmp/artifacts/round one"
repo="$tmp/review worktree"
mkdir -p "$repo" "$scratch/bin" "$tmp/entry/caller"
export scratch repo
for block in 'Host toolchain' 'Native executable' 'Antigravity CLI'; do
  awk -v heading="$block" -f "$tests/transport-block.awk" "$transport" > "$scratch/$block"
done

# Exercise the actual per-attempt settings on ordinary and linked worktrees.
awk -v heading='Antigravity file settings' -f "$tests/transport-block.awk" "$transport" > "$scratch/build-settings"
check_file_settings() (
  mode=$1
  settings="$scratch/role.json"
  source "$scratch/build-settings"
  "$json_tool" -e --arg mode "$mode" --arg repo "$repo" --arg scratch "$scratch" \
    --arg git_dir "$git_dir" --arg git_common "$git_common" --arg ref "${refs[0]-}" --arg peer "${peer_state[0]-}" '
    .agentMode == "" and .enableTerminalSandbox and .allowNonWorkspaceAccess == false and
    .toolPermission == "request-review" and
    (.permissions |
      ([$repo,$git_dir,$git_common,$ref] | map(select(length > 0)) | unique) as $reads |
      ([$scratch,$peer] | map(select(length > 0))) as $private |
      (.allow|sort) == (($reads | map("read_file("+.+")")) +
        (if $mode == "rw" then ["write_file("+$repo+")"] else [] end) | sort) and
      (.deny|sort) == (["command(*)","mcp(*)","read_url(*)","execute_url(*)","download_url(*)"] +
        ($private | map("read_file("+.+")")) +
        (if $mode == "ro" then ["write_file(*)"] else
           ($private + [$git_dir,$git_common,$repo+"/.git",$ref] |
            map(select(length > 0)) | unique | map("write_file("+.+")")) end) | sort))
  ' "$settings" >/dev/null
)
for json_tool in "${JAQ_BIN:-$(type -P jaq || type -P jq)}" "$(type -P jq || true)"; do
  [[ -n "$json_tool" ]] || continue
  git_dir="$repo/.git"; git_common="$git_dir"; refs=(); peer_state=()
  check_file_settings ro
  check_file_settings rw
  git_common="$tmp/owner/.git"; git_dir="$git_common/worktrees/linked"
  refs=("$tmp/frozen inputs"); peer_state=("$tmp/other sessions")
  check_file_settings ro
  check_file_settings rw
  if check_file_settings invalid 2>/dev/null; then echo 'accepted an unknown role' >&2; exit 1; fi
  refs=("relative")
  if check_file_settings ro 2>/dev/null; then echo 'accepted a relative grant' >&2; exit 1; fi
done


# Only cat and the recorder are on the transport's PATH.
ln -s "$(type -P cat)" "$scratch/bin/cat"
cat > "$scratch/bin/agy" <<'NATIVE'
#!/bin/sh
set -eu
: > "$scratch/dispatched"
test "$(pwd -P)" = "$(cd "$repo" && pwd -P)"
test "$PATH" = "$expected_path"
if IFS= read -r line; then exit 1; fi
test "$#" -eq 12
test "$1" = --model && test "$2" = "$model" || exit 1
test "$3" = --effort && test "$4" = "$effort" || exit 1
test "$5" = --sandbox && test "$6" = --disable-slash-commands || exit 1
test "$7" = --settings && test "$(cat "$8")" = 'settings fixture' || exit 1
shift 8
test "$1" = --output-format && test "$2" = json && test "$3" = -p || exit 1
printf '%s' "$4"
printf '%s\n' 'diagnostic fixture' >&2
exit "${fixture_status:-0}"
NATIVE
chmod +x "$scratch/bin/agy"
cli=agy
launch_agy() (
  PATH=.
  source "$scratch/Host toolchain" || exit 1
  source "$scratch/Native executable" || exit 1
  source "$scratch/Antigravity CLI"
)
printf '%s\n' 'settings fixture' > "$scratch/settings"
export model=gemini-4-carbon-high effort=high settings="$scratch/settings"
export prompt="$scratch/prompt bytes" out="$scratch/out" diagnostics="$scratch/err"
host_dirs=("$scratch/bin")
export expected_path="$scratch/bin"
cd "$repo"
for bytes in '' '/Réview "$(echo literal)"' '\n' 'review\n\n' 'review\r\n\n' 'byte\377.'; do
  printf '%b' "$bytes" > "$prompt"
  launch_agy <<< 'parent stdin'
  cmp "$prompt" "$out"
done

# Caller-relative host installation and worktree-relative attempt files.
cd "$tmp/entry/caller"
host_dirs=('../../artifacts/round one/bin')
expected_path="$PWD/${host_dirs[0]}"
attempt='../artifacts/round one'
prompt="$attempt/prompt bytes"; settings="$attempt/settings"
out="$attempt/relative out"; diagnostics="$attempt/relative err"
export fixture_status=23
status=0
launch_agy || status=$?
test "$status" -eq 23
cmp "$scratch/prompt bytes" "$scratch/relative out"
test "$(cat "$scratch/relative err")" = 'diagnostic fixture'
unset fixture_status

expect_no_dispatch() {
  rm -f "$scratch/dispatched"
  if launch_agy; then
    echo "agy accepted $1" >&2
    exit 1
  fi
  test ! -e "$scratch/dispatched"
}
printf 'before\000after' > "$scratch/prompt bytes"
expect_no_dispatch 'a prompt containing NUL'
printf 'after\000' > "$scratch/prompt bytes"
expect_no_dispatch 'a prompt ending in NUL'
printf 'frozen bytes' > "$scratch/prompt bytes"
(
  # A reader can produce all bytes and still fail at EOF.
  cat() { command cat "$@" && return 17; }
  expect_no_dispatch 'a failed read'
)
prompt="$attempt/missing"
expect_no_dispatch 'a missing input'
echo 'consilium: agy preserves prompt bytes, cwd, streams and status with only OS tools'
