#!/bin/sh
set -eu

skill_root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
ledger_bin=$(command -v "${LEDGER_BIN:-ledger}")
case "$ledger_bin" in /*) ;; *) ledger_bin=$PWD/$ledger_bin ;; esac
jaq_bin=${JAQ_BIN:-jaq}
definition="$skill_root/definitions/ledger/counterexample-corpus.json"
manifest="$skill_root/migration.json"
valid="$skill_root/tests/fixtures/counterexample-capture-valid.json"
tmp=$(mktemp -d "${TMPDIR:-/tmp}/review-fold-counterexamples.XXXXXX")
tmp=$(CDPATH='' cd -- "$tmp" && pwd -P)
trap 'rm -rf "$tmp"' EXIT HUP INT TERM
repo="$tmp/repo"
catalog="$tmp/personal-custody"
mkdir -p "$repo"
git -C "$repo" init -q
git -C "$repo" -c user.name=Fixture -c user.email=fixture@example.invalid \
  -c commit.gpgsign=false -c tag.gpgsign=false -c core.hooksPath=/dev/null \
  commit --allow-empty -qm fixture

"$ledger_bin" definition check \
  --definition "$definition" \
  --format json |
  "$jaq_bin" -e '
    .schema == "ledger-definition-check-result/v1" and
    .valid == true and
    .passive == true and
    .authority_granted == false
  ' >/dev/null

set +e
"$ledger_bin" context --catalog-root "$catalog" --workspace "$repo" \
  --read-only --definition "$definition" --owner-manifest "$manifest" \
  >"$tmp/missing-owner.json"
missing_status=$?
set -e
test "$missing_status" -eq 3
"$jaq_bin" -e '
  .error_code == "OwnerPreparationRequired" and .storage_mutated == false
' "$tmp/missing-owner.json" >/dev/null
test ! -e "$catalog"

"$ledger_bin" context --catalog-root "$catalog" --workspace "$repo" \
  --ensure-owner --definition "$definition" --owner-manifest "$manifest" \
  >"$tmp/context.json"
store_root=$("$jaq_bin" -r '.store_root' "$tmp/context.json")
store_id=$("$jaq_bin" -r '.store_id' "$tmp/context.json")
"$jaq_bin" -e '
  .source_coverage == "checked" and .source_coordination_mutated == true and
  .storage_mutated == true and .authority_granted == false
' "$tmp/context.json" >/dev/null
test ! -e "$repo/.ledger/review-fold/counterexamples/events.jsonl"

revision() {
  "$jaq_bin" -er '.effects[0].revision_after' "$1"
}

"$ledger_bin" transact \
  --definition "$definition" \
  --operation capture \
  --store-root "$store_root" --store-id "$store_id" \
  --param "expected_revision=absent" \
  --input "submission=$valid" \
  --format json >"$tmp/capture.json"

"$ledger_bin" context --catalog-root "$catalog" --workspace "$repo" \
  --read-only --definition "$definition" --owner-manifest "$manifest" \
  >"$tmp/read-context.json"
"$jaq_bin" -e --arg id "$store_id" '
  .store_id == $id and .source_coverage == "not_checked" and
  .owner_health.healthy == true and .storage_mutated == false and
  .authority_granted == false
' "$tmp/read-context.json" >/dev/null

"$ledger_bin" project \
  --definition "$definition" \
  --projection basis \
  --store-root "$store_root" --store-id "$store_id" \
  --param repository=example/repository \
  --payload-only \
  --format json >"$tmp/basis.json"

"$jaq_bin" -e '
  length == 1 and
  .[0].repository_id == "example/repository" and
  .[0].goal_digest ==
    "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa" and
  .[0].law_ref == "law.transition-admissibility" and
  (. [0].id | test("^CEX-[a-f0-9]{24}$")) and
  (. [0].fingerprint | test("^[a-f0-9]{64}$"))
' "$tmp/basis.json" >/dev/null

counterexample_id=$(
  "$jaq_bin" -r '.[0].id' "$tmp/basis.json"
)

"$ledger_bin" transact \
  --definition "$definition" --operation capture \
  --store-root "$store_root" --store-id "$store_id" \
  --param "expected_revision=$(revision "$tmp/capture.json")" \
  --input "submission=$valid" --format json >"$tmp/retry.json"
"$jaq_bin" -e '.valid == true and .effects[0].result == "idempotent"' \
  "$tmp/retry.json" >/dev/null

lookup() {
  cat "$1" "$2" "${3:-/dev/null}" | "$jaq_bin" -es -f "$skill_root/scripts/match-witness.jq"
}

# Reorder every object, change presentation and add an independent report of
# the same execution. Both native retry and the lookup must keep one identity.
"$jaq_bin" -S '
  .record.witness_subject.artifact_state_label = "candidate A" |
  .record.source_refs[0].ref = "cas:receipt:review-003#finding-2"
' "$valid" >"$tmp/reordered.json"
"$ledger_bin" transact --definition "$definition" --operation capture \
  --store-root "$store_root" --store-id "$store_id" \
  --param "expected_revision=$(revision "$tmp/capture.json")" \
  --input "submission=$tmp/reordered.json" --format json >"$tmp/reordered-result.json"
"$jaq_bin" -e '.effects[0].result == "idempotent"' "$tmp/reordered-result.json" >/dev/null
"$ledger_bin" project --definition "$definition" --projection custody-basis \
  --store-root "$store_root" --store-id "$store_id" --format json >"$tmp/full.json"
lookup "$tmp/reordered.json" "$tmp/full.json" |
  "$jaq_bin" -e --arg id "$counterexample_id" '.existing_ids == [$id]' >/dev/null
for invalid in '.projection = "basis"' '.data = []' '.exit_code = 1' 'del(.definition)' \
  '.stats.records_scanned += 1' 'del(.data[0].id)'; do
  "$jaq_bin" "$invalid" "$tmp/full.json" >"$tmp/incomplete.json"
  if lookup "$valid" "$tmp/incomplete.json" >/dev/null 2>&1; then
    echo "accepted invalid history $invalid" >&2
    exit 1
  fi
done

next_repo="$tmp/later-worktree"
git -C "$repo" worktree add --detach "$next_repo" >/dev/null
"$ledger_bin" context --catalog-root "$catalog" --workspace "$next_repo" \
  --ensure-owner --definition "$definition" --owner-manifest "$manifest" \
  >"$tmp/next-context.json"
"$jaq_bin" -e --arg id "$store_id" --arg root "$store_root" '
  .store_id == $id and .store_root == $root and
  .source_coverage == "not_checked" and .owner_health.healthy == true and
  .authority_granted == false
' "$tmp/next-context.json" >/dev/null
test ! -e "$next_repo/.ledger"

"$jaq_bin" '
  .record.observed_fact += " A later session witnessed the independent recovery entry point." |
  .record.source_refs[0].ref = "cas:receipt:review-002#finding-1" |
  .record.evidence_refs = ["cas:receipt:review-002", "test:recovery-property:case-3"]
' "$valid" >"$tmp/next-witness.json"
"$ledger_bin" transact \
  --definition "$definition" --operation capture \
  --store-root "$store_root" --store-id "$store_id" \
  --param "expected_revision=$(revision "$tmp/capture.json")" \
  --input "submission=$tmp/next-witness.json" --format json >"$tmp/next-capture.json"
"$jaq_bin" -e '.valid == true and .effects[0].result == "appended"' \
  "$tmp/next-capture.json" >/dev/null
"$ledger_bin" project \
  --definition "$definition" --projection basis \
  --store-root "$store_root" --store-id "$store_id" \
  --param repository=example/repository --payload-only --format json \
  >"$tmp/next-basis.json"
"$jaq_bin" -e --arg id "$counterexample_id" '
  length == 2 and (map(select(.id == $id)) | length == 1)
' "$tmp/next-basis.json" >/dev/null

git -C "$repo" worktree remove "$next_repo"
rm -rf "$repo"
"$ledger_bin" context --catalog-root "$catalog" --store-id "$store_id" \
  --read-only --definition "$definition" --owner-manifest "$manifest" \
  >"$tmp/later-context.json"
"$jaq_bin" -e --arg id "$store_id" '
  .store_id == $id and .workspace_root == null and .storage_mutated == false
' "$tmp/later-context.json" >/dev/null

"$ledger_bin" project \
  --definition "$definition" \
  --projection record \
  --store-root "$store_root" --store-id "$store_id" \
  --param "id=$counterexample_id" \
  --payload-only \
  --format json >"$tmp/record.json"

"$jaq_bin" -e \
  --arg id "$counterexample_id" \
  '(.id == $id) and ((.observed_fact | length) > 0)' \
  "$tmp/record.json" >/dev/null
"$jaq_bin" -S '.[0]' "$tmp/basis.json" >"$tmp/original-record.json"
"$jaq_bin" -S '.' "$tmp/record.json" >"$tmp/later-record.json"
cmp "$tmp/original-record.json" "$tmp/later-record.json"

"$ledger_bin" project \
  --definition "$definition" \
  --projection law-history \
  --store-root "$store_root" --store-id "$store_id" \
  --param repository=example/repository \
  --param law=law.transition-admissibility \
  --payload-only \
  --format json >"$tmp/law-history.json"

"$jaq_bin" -e 'length == 2 and (map(select(.id == $id)) | length == 1)' \
  --arg id "$counterexample_id" \
  "$tmp/law-history.json" >/dev/null

"$jaq_bin" '
  .record.repository_id = "https://github.com/example/repository" |
  .record.observed_fact += " An earlier scope label recorded the same repository."
' "$valid" >"$tmp/alias-witness.json"
"$ledger_bin" transact \
  --definition "$definition" --operation capture \
  --store-root "$store_root" --store-id "$store_id" \
  --param "expected_revision=$(revision "$tmp/next-capture.json")" \
  --input "submission=$tmp/alias-witness.json" --format json >"$tmp/alias-capture.json"
"$jaq_bin" -e '.valid == true and .effects[0].result == "appended"' \
  "$tmp/alias-capture.json" >/dev/null
"$ledger_bin" project \
  --definition "$definition" --projection basis \
  --store-root "$store_root" --store-id "$store_id" \
  --param repository=example/repository --payload-only --format json \
  >"$tmp/scoped-basis.json"
"$jaq_bin" -e 'length == 2' "$tmp/scoped-basis.json" >/dev/null
"$ledger_bin" project \
  --definition "$definition" --projection custody-basis \
  --store-root "$store_root" --store-id "$store_id" --payload-only --format json \
  >"$tmp/custody-basis.json"
"$jaq_bin" -e '
  length == 3 and
  ([.[].repository_id] | unique) ==
    ["example/repository", "https://github.com/example/repository"]
' "$tmp/custody-basis.json" >/dev/null
"$ledger_bin" project \
  --definition "$definition" --projection custody-law-history \
  --store-root "$store_root" --store-id "$store_id" \
  --param law=law.transition-admissibility --payload-only --format json \
  >"$tmp/custody-law-history.json"
"$jaq_bin" -e 'length == 3' "$tmp/custody-law-history.json" >/dev/null

expect_invalid() {
  name=$1
  filter=$2
  candidate="$tmp/$name.json"
  output="$tmp/$name.out.json"
  "$jaq_bin" "$filter" "$valid" >"$candidate"
  set +e
  "$ledger_bin" validate \
    --definition "$definition" \
    --input "submission=$candidate" \
    --format json >"$output"
  status=$?
  set -e
  if [ "$status" -eq 0 ]; then
    echo "expected counterexample corpus rejection: $name" >&2
    exit 1
  fi
  "$jaq_bin" -e '
    .schema == "ledger-validation-result/v1" and
    .valid == false and
    .storage_mutated == false
  ' "$output" >/dev/null
}

expect_invalid missing-authority-basis \
  '.record.authority_basis_refs = []'
expect_invalid missing-source-provenance \
  '.record.source_refs = []'
expect_invalid malformed-goal-digest \
  '.record.goal_digest = "not-a-digest"'
expect_invalid empty-observed-fact \
  '.record.observed_fact = ""'

# Exercise the former writer against the fixture in two original key orders.
# The native event writer reorders the body, so replay cannot recover input order.
"$jaq_bin" '
  del(.parameters.expected_revision, .operations.capture.effects[0].expected_revision_param) |
  .operations.capture.effects[0].event.derive |= (
    .[1].fragments = [
      {literal:"review-fold-counterexample/v1\n"}, {input_text:"/record/repository_id"},
      {literal:"\n"}, {input_text:"/record/goal_digest"},
      {literal:"\n"}, {input_text:"/record/law_ref"},
      {literal:"\n"}, {input_json:"/record/witness_subject"},
      {literal:"\n"}, {input_text:"/record/observed_fact"}
    ] |
    .[2].fragments[1] = {derived:"identity_hash"} |
    [.[0], .[1], (.[1] + {name:"identity_hash",prefix_bytes:24}), .[2]]
  )
' "$definition" >"$tmp/v1.json"
"$jaq_bin" -S . "$valid" >"$tmp/sorted.json"
for source in "$valid" "$tmp/sorted.json"; do
  "$ledger_bin" transact --definition "$tmp/v1.json" --operation capture \
    --store-root "$store_root" --store-id "$store_id" \
    --input "submission=$source" --format json >"$tmp/v1-result.json"
  "$jaq_bin" -e '.effects[0].result == "appended"' "$tmp/v1-result.json" >/dev/null
done
"$ledger_bin" project --definition "$definition" --projection custody-basis \
  --store-root "$store_root" --store-id "$store_id" --format json >"$tmp/mixed.json"
lookup "$tmp/reordered.json" "$tmp/mixed.json" |
  "$jaq_bin" -e --arg id "$counterexample_id" '
    .existing_ids == ([$id,"CEX-8533917137200b38aca03ee4","CEX-0fd9376ea57adf1dc396a1fe"] | sort)
  ' >/dev/null

# Vary each material field alone. Agreement between lookup and the native
# writer must also hold when the observed consequence is unchanged.
for field in repository_id goal_digest law_ref observed_fact witness_subject.repository \
  witness_subject.artifact_state_id witness_subject.schema_or_environment witness_subject.input_state_or_trace; do
  "$jaq_bin" --arg field "$field" '
    .record |= (getpath($field | split(".")) as $old |
      setpath($field | split("."); if $field == "goal_digest" then "sha256:" + ("b"*64)
                                 else $old + "\nsecond" end))
  ' "$valid" >"$tmp/variant.json"
  "$ledger_bin" project --definition "$definition" --projection custody-basis \
    --store-root "$store_root" --store-id "$store_id" --format json >"$tmp/current.json"
  lookup "$tmp/variant.json" "$tmp/current.json" >"$tmp/match.json"
  "$jaq_bin" -e '.existing_ids == []' "$tmp/match.json" >/dev/null
  expected=$("$jaq_bin" -er '.expected_revision' "$tmp/match.json")
  "$ledger_bin" transact --definition "$definition" --operation capture \
    --store-root "$store_root" --store-id "$store_id" \
    --param "expected_revision=$expected" --input "submission=$tmp/variant.json" --format json >"$tmp/variant-result.json"
  "$jaq_bin" -e '.effects[0].result == "appended"' "$tmp/variant-result.json" >/dev/null
done

# Exercise the documented command, using the selection and expectation from
# the original judgment even when someone else changes the same store.
awk '/^### Conditional append$/ { section=1; next }
     section && /^```bash$/ { code=1; next }
     code && /^```$/ { exit }
     code { print }' "$skill_root/references/counterexample-corpus.md" >"$tmp/append.sh"
test -s "$tmp/append.sh"
append() {
  ledger_path=$ledger_bin counterexample_definition=$definition \
    store_root=$store_root store_id=$store_id submission=$1 expected_revision=$2 \
    sh "$tmp/append.sh"
}
stale() {
  if append "$@" >"$tmp/refusal.json"; then exit 1; fi
  "$jaq_bin" -e '.code == "RevisionMismatch"' "$tmp/refusal.json" >/dev/null
}
snapshot() {
  "$ledger_bin" project --definition "$definition" --projection custody-basis \
    --store-root "$store_root" --store-id "$store_id" --format json >"$1"
}
health() {
  "$ledger_bin" doctor --definition "$definition" \
    --store-root "$store_root" --store-id "$store_id" --format json >"$1"
}
owner() {
  "$ledger_bin" context --definition "$definition" --owner-manifest "$manifest" "$@"
}
select_store() {
  store_id=$("$jaq_bin" -er '.store_id' "$1")
  store_root=$("$jaq_bin" -er '.store_root' "$1")
}
"$jaq_bin" '
  .record.witness_subject.input_state_or_trace = "test:transition-property cases 17 through 17"
' "$valid" >"$tmp/range.json"

# Two reports describe the same execution differently. Both decisions saw
# absence. The second must be reconsidered even if the first reply was lost.
mkdir "$tmp/source"
owner --catalog-root "$tmp/catalog" --workspace "$tmp/source" --ensure-owner >"$tmp/owner.json"
select_store "$tmp/owner.json"
snapshot "$tmp/empty.json"
health "$tmp/missing.json"
if lookup "$valid" "$tmp/empty.json" >/dev/null 2>&1; then exit 1; fi
first=$(lookup "$valid" "$tmp/empty.json" "$tmp/missing.json" | "$jaq_bin" -er .expected_revision)
second=$(lookup "$tmp/range.json" "$tmp/empty.json" "$tmp/missing.json" |
  "$jaq_bin" -er .expected_revision)
test "$first" = absent
test "$second" = absent
if "$ledger_bin" transact --definition "$definition" --operation capture \
    --store-root "$store_root" --store-id "$store_id" --input "submission=$valid" \
    --format json >"$tmp/omitted.json"; then exit 1; fi
"$jaq_bin" -e '.code == "MissingOperationParameter"' "$tmp/omitted.json" >/dev/null
if append "$tmp/no-such-input" "$first" >/dev/null 2>&1; then exit 1; fi
snapshot "$tmp/before.json"
"$jaq_bin" -e '.data == []' "$tmp/before.json" >/dev/null
append "$valid" "$first" >/dev/null

# Restore the real journal to the point after preparation and before
# publication. Ledger must recover the first row before testing the second.
uv run --no-project --no-python-downloads python -I - "$store_root" <<'PY'
import json, sys
from pathlib import Path

control = Path(sys.argv[1]) / ".ledger"
[journal] = (control / ".transactions").glob("dtx-*/transaction.json")
committed = journal.read_bytes()
assert b'"state":"committed"' in committed
for write in json.loads(committed)["writes"]:
    (control / write["path"]).rename(journal.parent / write["staged_ref"])
(journal.parent / "commit.json").unlink()
journal.write_bytes(committed.replace(b'"state":"committed"', b'"state":"prepared"'))
PY
stale "$tmp/range.json" "$second"
"$jaq_bin" -e '.storage_mutated == true' "$tmp/refusal.json" >/dev/null
snapshot "$tmp/one.json"
lookup "$valid" "$tmp/one.json" >"$tmp/found.json"
"$jaq_bin" -e --arg id "$counterexample_id" '.existing_ids == [$id]' "$tmp/found.json" >/dev/null
health "$tmp/present.json"
if lookup "$valid" "$tmp/empty.json" "$tmp/present.json" >/dev/null 2>&1; then exit 1; fi
stale "$tmp/range.json" "$second"
current=$("$jaq_bin" -er .expected_revision "$tmp/found.json")
append "$tmp/reordered.json" "$current" >"$tmp/reused.json"
"$jaq_bin" -e '.effects[0].result == "idempotent"' "$tmp/reused.json" >/dev/null
append "$tmp/next-witness.json" "$current" >"$tmp/new.json"
stale "$tmp/alias-witness.json" "$current"
snapshot "$tmp/two.json"
"$jaq_bin" -e '.data | length == 2' "$tmp/two.json" >/dev/null
lookup "$tmp/range.json" "$tmp/two.json" | "$jaq_bin" -e '.existing_ids == []' >/dev/null

# A second catalog can attach a workspace to an isolated store after the
# first decision. Direct access cannot skip the workspace's required import.
"$ledger_bin" context --catalog-root "$tmp/isolated" --initialize >"$tmp/isolated.json"
select_store "$tmp/isolated.json"
owner --catalog-root "$tmp/isolated" --store-id "$store_id" --ensure-owner >"$tmp/direct.json"
"$jaq_bin" -e '.source_coverage == "not_checked" and .workspace_root == null' \
  "$tmp/direct.json" >/dev/null
snapshot "$tmp/isolated-empty.json"
health "$tmp/isolated-health.json"
judged=$(lookup "$tmp/range.json" "$tmp/isolated-empty.json" "$tmp/isolated-health.json" |
  "$jaq_bin" -er .expected_revision)
mkdir "$tmp/other"
"$ledger_bin" transact --definition "$definition" --operation capture --repo "$tmp/other" \
  --param expected_revision=absent --input "submission=$valid" --format json >"$tmp/local.json"
other_catalog=$tmp/elsewhere/catalog
if owner --catalog-root "$other_catalog" --workspace "$tmp/other" --read-only \
    >"$tmp/unresolved.json"; then exit 1; else test "$?" -eq 3; fi
"$jaq_bin" -e '.error_code == "OwnerPreparationRequired" and .store_root == null' \
  "$tmp/unresolved.json" >/dev/null
"$ledger_bin" context --catalog-root "$other_catalog" --workspace "$tmp/other" \
  --store-id "$store_id" --register-root "$store_root" >"$tmp/registered.json"
if owner --catalog-root "$other_catalog" --store-id "$store_id" --ensure-owner \
    >"$tmp/required.json"; then exit 1; fi
"$jaq_bin" -e '.error_code == "OwnerPreparationRequiresWorkspace"' "$tmp/required.json" >/dev/null
owner --catalog-root "$other_catalog" --workspace "$tmp/other" --ensure-owner >"$tmp/import.json"
"$jaq_bin" -e --arg id "$store_id" --arg root "$store_root" \
  '.store_id == $id and .store_root == $root' "$tmp/import.json" >/dev/null
stale "$tmp/range.json" "$judged"
snapshot "$tmp/after-import.json"
"$jaq_bin" -e --arg id "$counterexample_id" '.data | map(.id) == [$id]' \
  "$tmp/after-import.json" >/dev/null

# A legacy writer has stopped before we remove its coordination files in
# this isolated fixture. Both known and pending owners require confirmation.
for selection in known pending; do
  workspace=$tmp/$selection
  mkdir "$workspace"
  if [ "$selection" = known ]; then
    "$ledger_bin" context --catalog-root "$tmp/legacy" --workspace "$workspace" \
      --initialize >"$tmp/known.json"
  fi
  "$ledger_bin" transact --definition "$definition" --operation capture --repo "$workspace" \
    --param expected_revision=absent --input "submission=$valid" --format json >"$tmp/legacy.json"
  find "$workspace/.ledger" -type f -name '*.cas.lock.advisory' -delete
  if owner --catalog-root "$tmp/legacy" --workspace "$workspace" --ensure-owner \
      >"$tmp/blocked.json"; then exit 1; fi
  "$jaq_bin" -e '.error_code == "PreparationRequiresQuiescence"' "$tmp/blocked.json" >/dev/null
  select_store "$tmp/blocked.json"
  test ! -e "$store_root/.ledger/review-fold/counterexamples/events.jsonl"
  if [ "$selection" = pending ]; then
    if "$ledger_bin" context --catalog-root "$tmp/legacy" --workspace "$workspace" \
        >"$tmp/lookup" 2>&1; then exit 1; fi
    grep -q UnregisteredContext "$tmp/lookup"
  fi
  owner --catalog-root "$tmp/legacy" --workspace "$workspace" --ensure-owner \
    --confirm-no-legacy-writers >"$tmp/confirmed.json"
  "$jaq_bin" -e --arg id "$store_id" --arg root "$store_root" \
    '.store_id == $id and .store_root == $root' "$tmp/confirmed.json" >/dev/null
  snapshot "$tmp/imported.json"
  "$jaq_bin" -e --arg id "$counterexample_id" '.data | map(.id) == [$id]' \
    "$tmp/imported.json" >/dev/null
done

# Reconcile the actual observed family when moving from a plain directory
# to a Git workspace attached to the same store.
owner --catalog-root "$tmp/legacy" --workspace "$workspace" --reconcile-owner \
  --confirm-no-legacy-writers >"$tmp/plain.json"
"$jaq_bin" -e '.source_coverage == "checked" and .git_common_dir == null' "$tmp/plain.json" >/dev/null
git -C "$workspace" init -q
git -C "$workspace" -c user.name=Fixture -c user.email=fixture@example.invalid \
  -c commit.gpgsign=false -c tag.gpgsign=false -c core.hooksPath=/dev/null \
  commit --allow-empty -qm fixture
"$ledger_bin" context --catalog-root "$tmp/legacy" --workspace "$workspace" \
  --store-id "$store_id" --attach-workspace >"$tmp/attached.json"
owner --catalog-root "$tmp/legacy" --workspace "$workspace" --reconcile-owner \
  --confirm-no-legacy-writers >"$tmp/family.json"
"$jaq_bin" -e '.source_coverage == "checked" and (.git_common_dir | type) == "string"' \
  "$tmp/family.json" >/dev/null

echo "review-fold counterexample corpus: pass"
