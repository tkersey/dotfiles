#!/bin/sh
set -eu

transport=$(dirname "$0")/../references/transports.md
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
scratch="$tmp/orchestrator"
repo="$tmp/review worktree"
mkdir -p "$repo" "$scratch/bin"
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
while [ "$#" -gt 2 ]; do shift; done
test "$1" = -p
printf '%s' "$2"
SH
chmod +x "$scratch/bin/agy"
export PATH="$scratch/bin:$PATH"
export repo model=gemini-4-carbon-high effort=high settings="$scratch/settings"
export prompt="$scratch/prompt bytes" out="$scratch/out" diagnostics="$scratch/err"

# The caller can start inside a checkout with an unavailable interpreter pin.
cd "$repo"
for ending in '' '\n' '\n\n' '\r\n\n'; do
  printf '%s%b' 'Réview "$(echo literal)"' "$ending" > "$prompt"
  sh "$scratch/launch"
  cmp "$prompt" "$out"
done

# An unrepresentable argument must fail before a different prompt reaches agy.
printf 'before\000after' > "$prompt"
if sh "$scratch/launch"; then
  echo 'agy accepted a prompt containing NUL' >&2
  exit 1
fi
test ! -s "$out"
echo 'consilium: agy launch preserves prompt bytes and rejects embedded NUL'
