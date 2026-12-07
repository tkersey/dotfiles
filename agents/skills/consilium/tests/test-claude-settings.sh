#!/usr/bin/env bash
set -euo pipefail

tests=$(cd "$(dirname "$0")" && pwd -P)
transport="$tests/../references/transports.md"
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
repo="$scratch/project"; git_dir="$repo/.git"; git_common="$git_dir"
settings="$scratch/settings.json"
awk -v heading='Host JSON' -f "$tests/transport-block.awk" "$transport" > "$scratch/select-json"
awk -v heading='Claude Code' -f "$tests/transport-block.awk" "$transport" |
  sed '/^sid=/,$d' > "$scratch/build-settings"

# Bind the invoking harness's encoder before changing directory.
source "$scratch/select-json"
export selected_json=$json_tool fixture_path="$PATH"
mkdir "$repo" "$scratch/bin"
# Preserve the selected encoder's own environment while testing transport lookup.
cat > "$scratch/bin/jaq" <<'ENCODER'
#!/bin/sh
PATH=$fixture_path exec "$selected_json" "$@"
ENCODER
chmod +x "$scratch/bin/jaq"

check_settings() (
  cd "$repo"
  peer_state=()
  source "$scratch/build-settings"
  "$json_tool" -e --arg s "$scratch" --arg r "$repo" --arg gd "$git_dir" --arg gc "$git_common" '
    .sandbox.filesystem | .denyRead == [$s] and .denyWrite == [$r, $gd, $gc, $s]
  ' "$settings" >/dev/null

  peer_state=("$scratch/peer one" "$scratch/peer two")
  source "$scratch/build-settings"
  "$json_tool" -e --arg s "$scratch" --arg r "$repo" --arg gd "$git_dir" --arg gc "$git_common" \
    --arg a "${peer_state[0]}" --arg b "${peer_state[1]}" '
    .sandbox.filesystem | .denyRead == [$s, $a, $b] and .denyWrite == [$r, $gd, $gc, $s, $a, $b]
  ' "$settings" >/dev/null
)
check_settings
(
  PATH="$scratch/bin"
  unset JAQ_BIN
  source "$scratch/select-json"
  [[ $json_tool == "$scratch/bin/jaq" ]]
  check_settings
  cd "$scratch"
  PATH="$repo"
  JAQ_BIN=bin/jaq
  source "$scratch/select-json"
  check_settings
)
echo 'consilium: Claude settings preserve empty and populated peer lists with the selected encoder'
