#!/usr/bin/env bash
set -eu

tests=$(cd "$(dirname "$0")" && pwd -P)
transport="$tests/../references/transports.md"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
scratch="$tmp/artifacts/round one"
repo="$tmp/review worktree"
mkdir -p "$repo" "$scratch/bin" "$tmp/entry/caller"
export scratch UV_OFFLINE=1 UV_PYTHON_DOWNLOADS=never
printf '%s\n' 3.250.0 > "$repo/.python-version"

# Exercise the published launch command with an argv recorder in place of agy.
for block in 'Host toolchain' 'Native executable' 'Host Python' 'Antigravity CLI'; do
  awk -v heading="$block" -f "$tests/transport-block.awk" "$transport" > "$scratch/$block"
done
cat > "$scratch/bin/agy" <<'SH'
#!/bin/sh
set -eu
test "$(pwd -P)" = "$(cd "$repo" && pwd -P)"
test "$PATH" = "$expected_path"
while [ "$1" != --settings ]; do shift; done
test "$(cat "$2")" = 'settings fixture'
printf '%s\n' 'diagnostic fixture' >&2
while [ "$#" -gt 2 ]; do shift; done
test "$1" = -p
printf '%s' "$2"
SH
chmod +x "$scratch/bin/agy"
real_uv=$(type -P uv)
python_bin=$("$real_uv" python find --system)
installed_dirs=("${real_uv%/*}" /usr/bin /bin)
installed_path="${real_uv%/*}:/usr/bin:/bin"
export expected_path="$installed_path"
cli="$scratch/bin/agy"
launch_agy() (
  # No tool is available from the ambient entry. Only host_dirs supplies the tools.
  PATH=.
  source "$scratch/Host toolchain" || exit 1
  source "$scratch/Native executable" || exit 1
  source "$scratch/Host Python" || exit 1
  source "$scratch/Antigravity CLI"
)
printf '%s\n' 'settings fixture' > "$scratch/settings"
export repo model=gemini-4-carbon-high effort=high settings="$scratch/settings"
export prompt="$scratch/prompt bytes" out="$scratch/out" diagnostics="$scratch/err"

# The caller can start inside a checkout with an unavailable interpreter pin.
cd "$repo"
host_dirs=("${installed_dirs[@]}")
for ending in '' '\n' '\n\n' '\r\n\n'; do
  printf '%s%b' 'Réview "$(echo literal)"' "$ending" > "$prompt"
  launch_agy
  cmp "$prompt" "$out"
done

# Relative attempt paths are anchored in the worktree, even when invoked elsewhere.
cd "$tmp/entry/caller"
# The authorized uv installation has a caller-relative directory.
mkdir "tool bin"
export real_uv
cat > "tool bin/uv" <<'UV'
#!/bin/sh
pwd -P > "$scratch/uv-cwd"
exec "$real_uv" "$@"
UV
chmod +x "tool bin/uv"
host_dirs=("tool bin" "${installed_dirs[@]}")
expected_path="$PWD/tool bin:$installed_path"
attempt='../artifacts/round one'
prompt="$attempt/prompt bytes"; settings="$attempt/settings"
out="$attempt/relative out"; diagnostics="$attempt/relative err"
launch_agy
test "$(cat "$scratch/uv-cwd")" = "$(pwd -P)"
cmp "$scratch/prompt bytes" "$scratch/relative out"
test "$(cat "$scratch/relative err")" = 'diagnostic fixture'

# An unrepresentable argument must fail before a different prompt reaches agy.
printf 'before\000after' > "$scratch/prompt bytes"
if launch_agy; then
  echo 'agy accepted a prompt containing NUL' >&2
  exit 1
fi
test ! -s "$scratch/relative out"
echo 'consilium: agy launch preserves prompt bytes and rejects embedded NUL'
