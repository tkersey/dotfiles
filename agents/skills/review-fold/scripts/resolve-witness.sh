#!/bin/sh
set -eu

usage() {
  echo "usage: resolve-witness.sh --ledger PATH --definition PATH --store-root PATH --store-id ID --submission PATH [--jaq BIN]" >&2
  exit 2
}

ledger_bin=""
definition=""
store_root=""
store_id=""
submission=""
jaq_bin="${JAQ_BIN:-jaq}"

while [ "$#" -gt 0 ]; do
  case "$1" in
    --ledger) [ "$#" -ge 2 ] || usage; ledger_bin=$2; shift 2 ;;
    --definition) [ "$#" -ge 2 ] || usage; definition=$2; shift 2 ;;
    --store-root) [ "$#" -ge 2 ] || usage; store_root=$2; shift 2 ;;
    --store-id) [ "$#" -ge 2 ] || usage; store_id=$2; shift 2 ;;
    --submission) [ "$#" -ge 2 ] || usage; submission=$2; shift 2 ;;
    --jaq) [ "$#" -ge 2 ] || usage; jaq_bin=$2; shift 2 ;;
    *) usage ;;
  esac
done

[ -n "$ledger_bin" ] && [ -n "$definition" ] && [ -n "$store_root" ] &&
  [ -n "$store_id" ] && [ -n "$submission" ] || usage

script_dir=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
tmp=$(mktemp -d "${TMPDIR:-/tmp}/review-fold-resolve.XXXXXX")
trap 'rm -rf "$tmp"' EXIT HUP INT TERM

"$ledger_bin" validate \
  --definition "$definition" \
  --input "submission=$submission" \
  --format json >"$tmp/validate.json"
"$jaq_bin" -e '.schema == "ledger-validation-result/v1" and .valid == true' \
  "$tmp/validate.json" >/dev/null

# Reject NUL bytes in identity fields before passing them as argv parameters.
"$jaq_bin" -e '
  .record | [
    .repository_id,
    .goal_digest,
    .law_ref,
    .witness_subject.repository,
    .witness_subject.artifact_state_id,
    .witness_subject.schema_or_environment,
    .witness_subject.input_state_or_trace,
    .observed_fact
  ] | all(.[]; type == "string" and length > 0 and (contains("\u0000") | not))
' "$submission" >/dev/null

repository=$("$jaq_bin" -r '.record.repository_id + "x"' "$submission"); repository=${repository%x}
goal_digest=$("$jaq_bin" -r '.record.goal_digest + "x"' "$submission"); goal_digest=${goal_digest%x}
law=$("$jaq_bin" -r '.record.law_ref + "x"' "$submission"); law=${law%x}
subject_repository=$("$jaq_bin" -r '.record.witness_subject.repository + "x"' "$submission"); subject_repository=${subject_repository%x}
artifact_state_id=$("$jaq_bin" -r '.record.witness_subject.artifact_state_id + "x"' "$submission"); artifact_state_id=${artifact_state_id%x}
schema_or_environment=$("$jaq_bin" -r '.record.witness_subject.schema_or_environment + "x"' "$submission"); schema_or_environment=${schema_or_environment%x}
input_state_or_trace=$("$jaq_bin" -r '.record.witness_subject.input_state_or_trace + "x"' "$submission"); input_state_or_trace=${input_state_or_trace%x}
observed_fact=$("$jaq_bin" -r '.record.observed_fact + "x"' "$submission"); observed_fact=${observed_fact%x}

"$ledger_bin" project \
  --definition "$definition" \
  --projection exact-witness-match \
  --store-root "$store_root" --store-id "$store_id" \
  --param "repository=$repository" \
  --param "goal_digest=$goal_digest" \
  --param "law=$law" \
  --param "subject_repository=$subject_repository" \
  --param "artifact_state_id=$artifact_state_id" \
  --param "schema_or_environment=$schema_or_environment" \
  --param "input_state_or_trace=$input_state_or_trace" \
  --param "observed_fact=$observed_fact" \
  --format json >"$tmp/match.json"

cat "$tmp/validate.json" "$tmp/match.json" |
  "$jaq_bin" -es '.[0].definition == .[1].definition' >/dev/null

records_scanned=$("$jaq_bin" -er '.stats.records_scanned' "$tmp/match.json")
if [ "$records_scanned" -eq 0 ]; then
  "$ledger_bin" doctor \
    --definition "$definition" \
    --store-root "$store_root" --store-id "$store_id" \
    --format json >"$tmp/doctor.json"
  cat "$tmp/match.json" "$tmp/doctor.json" |
    "$jaq_bin" -es -f "$script_dir/match-witness.jq"
else
  "$jaq_bin" -es -f "$script_dir/match-witness.jq" "$tmp/match.json"
fi
