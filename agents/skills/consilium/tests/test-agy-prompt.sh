#!/bin/sh
set -eu

transport=$(dirname "$0")/../references/transports.md
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
scratch="$tmp/artifacts/round one"
repo="$tmp/review worktree"
mkdir -p "$repo" "$scratch/bin" "$tmp/entry/caller"
export scratch UV_OFFLINE=1 UV_PYTHON_DOWNLOADS=never
printf '%s\n' 3.250.0 > "$repo/.python-version"

# Exercise the published launch command with an argv recorder in place of agy.
awk '/^## Antigravity CLI / { section = 1 }
     section && /^```bash$/ { block = 1; next }
     block && /^```$/ { exit }
     block { print }' "$transport" > "$scratch/launch"
test -s "$scratch/launch"
cat > "$scratch/bin/agy" <<'SH'
#!/bin/sh
set -eu
test "$(pwd -P)" = "$(cd "$repo" && pwd -P)"
while [ "$1" != --settings ]; do shift; done
test "$(cat "$2")" = 'settings fixture'
printf '%s\n' 'diagnostic fixture' >&2
while [ "$#" -gt 2 ]; do shift; done
test "$1" = -p
printf '%s' "$2"
SH
chmod +x "$scratch/bin/agy"
export seat_bin="$scratch/bin/agy" PATH="$scratch/bin:$PATH"
printf '%s\n' 'settings fixture' > "$scratch/settings"
export repo model=gemini-4-carbon-high effort=high settings="$scratch/settings"
export prompt="$scratch/prompt bytes" out="$scratch/out" diagnostics="$scratch/err"

# The caller can start inside a checkout with an unavailable interpreter pin.
cd "$repo"
for ending in '' '\n' '\n\n' '\r\n\n'; do
  printf '%s%b' 'Réview "$(echo literal)"' "$ending" > "$prompt"
  sh "$scratch/launch"
  cmp "$prompt" "$out"
done

# Relative attempt paths are anchored in the worktree, even when invoked elsewhere.
cd "$tmp/entry/caller"
# uv is selected through a caller-relative PATH entry.
mkdir "tool bin"
real_uv=$(command -v uv)
export real_uv
cat > "tool bin/uv" <<'UV'
#!/bin/sh
pwd -P > "$scratch/uv-cwd"
exec "$real_uv" "$@"
UV
chmod +x "tool bin/uv"
export PATH="tool bin:$PATH"
attempt='../artifacts/round one'
prompt="$attempt/prompt bytes"; settings="$attempt/settings"
out="$attempt/relative out"; diagnostics="$attempt/relative err"
sh "$scratch/launch"
test "$(cat "$scratch/uv-cwd")" = "$(pwd -P)"
cmp "$scratch/prompt bytes" "$scratch/relative out"
test "$(cat "$scratch/relative err")" = 'diagnostic fixture'

# An unrepresentable argument must fail before a different prompt reaches agy.
printf 'before\000after' > "$scratch/prompt bytes"
if sh "$scratch/launch"; then
  echo 'agy accepted a prompt containing NUL' >&2
  exit 1
fi
test ! -s "$scratch/relative out"
echo 'consilium: agy launch preserves prompt bytes and rejects embedded NUL'
