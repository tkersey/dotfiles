#!/bin/sh
set -eu

transport=$(dirname "$0")/../references/transports.md
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
repo="$scratch/review worktree"
mkdir "$repo" "$scratch/bin"

# Exercise the published launch command with an argv recorder in place of agy.
awk '/^## Antigravity CLI / { section = 1 }
     section && /^```bash$/ { block = 1; next }
     block && /^```$/ { exit }
     block { print }' "$transport" > "$scratch/launch"
test -s "$scratch/launch"
cat > "$scratch/bin/agy" <<'SH'
#!/bin/sh
set -eu
while [ "$#" -gt 2 ]; do shift; done
test "$1" = -p
printf '%s' "$2"
SH
chmod +x "$scratch/bin/agy"
export PATH="$scratch/bin:$PATH"
export repo model=gemini-4-carbon-high effort=high settings="$scratch/settings"
export prompt="$scratch/prompt bytes" out="$scratch/out" diagnostics="$scratch/err"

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
