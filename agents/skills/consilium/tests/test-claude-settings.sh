#!/usr/bin/env bash
set -euo pipefail

tests=$(cd "$(dirname "$0")" && pwd -P)
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
repo="$scratch/project"; git_dir="$repo/.git"; git_common="$git_dir"
settings="$scratch/settings.json"
awk -v heading='Claude Code' -f "$tests/transport-block.awk" "$tests/../references/transports.md" |
  sed '/^sid=/,$d' > "$scratch/build-settings"

peer_state=()
source "$scratch/build-settings"
jq -e --arg s "$scratch" '.sandbox.filesystem.denyRead == [$s]' "$settings" >/dev/null

peer_state=("$scratch/peer one" "$scratch/peer two")
source "$scratch/build-settings"
jq -e --arg s "$scratch" --arg a "${peer_state[0]}" --arg b "${peer_state[1]}" \
  '.sandbox.filesystem.denyRead == [$s, $a, $b]' "$settings" >/dev/null
echo 'consilium: Claude settings preserve empty and populated peer lists'
