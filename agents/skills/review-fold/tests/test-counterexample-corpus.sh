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

"$ledger_bin" transact \
  --definition "$definition" \
  --operation capture \
  --store-root "$store_root" --store-id "$store_id" \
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
  --input "submission=$valid" --format json >"$tmp/retry.json"
"$jaq_bin" -e '.valid == true and .effects[0].result == "idempotent"' \
  "$tmp/retry.json" >/dev/null

lookup() {
  cat "$1" "$2" | "$jaq_bin" -es -f "$skill_root/scripts/match-witness.jq"
}

# Reorder every object, change presentation and add an independent report of
# the same execution. Both native retry and the lookup must keep one identity.
"$jaq_bin" -S '
  .record.witness_subject.artifact_state_label = "candidate A" |
  .record.source_refs[0].ref = "cas:receipt:review-003#finding-2"
' "$valid" >"$tmp/reordered.json"
"$ledger_bin" transact --definition "$definition" --operation capture \
  --store-root "$store_root" --store-id "$store_id" \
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
  lookup "$tmp/variant.json" "$tmp/mixed.json" |
    "$jaq_bin" -e '.existing_ids == []' >/dev/null
  "$ledger_bin" transact --definition "$definition" --operation capture \
    --store-root "$store_root" --store-id "$store_id" \
    --input "submission=$tmp/variant.json" --format json >"$tmp/variant-result.json"
  "$jaq_bin" -e '.effects[0].result == "appended"' "$tmp/variant-result.json" >/dev/null
done

# Two sessions judge one execution against the same empty basis. One cites an
# exact case and the other a range, so native identity cannot merge them. Run
# the documented locked append on a fresh store. It must admit the first,
# refuse the stale second and admit distinct work judged on the fresh basis.
fresh="$tmp/fresh"
mkdir -p "$fresh/repo"
# Give each suite its own common directory. Only the fixture substitutes
# this dependency. All catalogs and subprocesses in this run share it.
export fixture_gate=$tmp
step_script=$fresh/step.sh
{
  sed -n '/^review_fold_custody() {$/,/^}$/p' \
    "$skill_root/references/counterexample-corpus.md" |
    sed 's|^gate = "/"$|gate = os.environ["fixture_gate"]|'
  echo 'review_fold_custody "$@"'
} >"$step_script"
grep -Fx 'gate = os.environ["fixture_gate"]' "$step_script" >/dev/null
# Run every documented launch through a uv that never provisions. A launch
# that leaves interpreter downloads enabled exits with an unexpected status.
# A fault stands in for a uv that finds no interpreter.
real_uv=$(command -v uv)
step_sh=$(command -v sh)
export real_uv
mkdir "$fresh/launcher" "$fresh/no-uv"
cat >"$fresh/launcher/uv" <<'EOF'
#!/bin/sh
case " $* " in
  *' --no-python-downloads '*) ;;
  *) echo 'fixture uv refuses a launch that may download an interpreter' >&2; exit 97 ;;
esac
case "${uv_fault-} $*" in
  'check '*|'helper '*' -I - '*) echo 'error: No interpreter found' >&2; exit 2 ;;
esac
exec "$real_uv" "$@"
EOF
chmod +x "$fresh/launcher/uv"
step_path=$fresh/launcher:$PATH
git -C "$fresh/repo" init -q
git -C "$fresh/repo" -c user.name=Fixture -c user.email=fixture@example.invalid \
  -c commit.gpgsign=false -c tag.gpgsign=false -c core.hooksPath=/dev/null \
  commit --allow-empty -qm fixture

# Bind the harness selection before uv runs. An ambient override must lose.
step_ledger=$ledger_bin
step_catalog=custody
step() {
  ledger_path=$step_ledger LEDGER_BIN=$fresh/unselected fixture_ledger=$ledger_bin \
    ledger_home=$fresh/$step_catalog workspace=${step_workspace-$fresh/repo} \
    store_root=$fresh_root store_id=$fresh_id \
    counterexample_definition=$definition counterexample_manifest=$manifest \
    settlement=$settlement PATH=$step_path "$step_sh" "$step_script" "$@"
}
fresh_root= fresh_id= settlement=$fresh/context.json
step --ensure-owner
fresh_root=$("$jaq_bin" -r '.store_root' "$fresh/context.json")
fresh_id=$("$jaq_bin" -r '.store_id' "$fresh/context.json")
snapshot() {
  "$ledger_bin" project --definition "$definition" --projection custody-basis \
    --store-root "$fresh_root" --store-id "$fresh_id" --format json >"$1"
}
judge() {
  lookup "$1" "$2" | "$jaq_bin" -e '.existing_ids == []' >/dev/null &&
    cat "$1" "$2" | shasum -a 256 | cut -c 1-64
}
append() {
  settlement=$(mktemp "$fresh/settled.XXXXXX")
  step capture "$@"
}
refused() {
  expected=$1
  shift
  if append "$@" >"$fresh/refused.json" 2>"$fresh/reason"; then status=0; else status=$?; fi
  test "$status" -eq "$expected"
  test ! -s "$fresh/refused.json"
  grep -q '^no capture started[.] ' "$fresh/reason"
}
snapshot "$fresh/empty.json"
"$jaq_bin" '
  .record.witness_subject.input_state_or_trace = "test:transition-property cases 17 through 17"
' "$valid" >"$fresh/alias.json"
first=$(judge "$valid" "$fresh/empty.json")
second=$(judge "$fresh/alias.json" "$fresh/empty.json")

# The other clone can import the alias. Its first read predates attachment,
# its second selects the very root where the first session will append.
git clone -q "$fresh/repo" "$fresh/other"
"$ledger_bin" context --catalog-root "$fresh/control" --workspace "$fresh/other" \
  --initialize >"$fresh/control.json"
"$ledger_bin" transact --definition "$definition" --operation capture --repo "$fresh/other" \
  --input "submission=$fresh/alias.json" --format json >"$fresh/local.json"
for selection in unregistered attached; do
  if [ "$selection" = attached ]; then
    "$ledger_bin" context --catalog-root "$fresh/custody" --workspace "$fresh/other" \
      --store-id "$fresh_id" --attach-workspace >"$fresh/attached.json"
  fi
  if "$ledger_bin" context --catalog-root "$fresh/custody" --workspace "$fresh/other" \
      --read-only --definition "$definition" --owner-manifest "$manifest" \
      >"$fresh/read.json"; then
    exit 1
  else
    test "$?" -eq 3
  fi
  "$jaq_bin" -e '.error_code == "OwnerPreparationRequired"' "$fresh/read.json" >/dev/null
done
"$jaq_bin" -e --arg id "$fresh_id" --arg root "$fresh_root" '
  .store_id == $id and .store_root == $root
' "$fresh/read.json" >/dev/null

# A pending read in another catalog learns the same physical store only
# after its first lookup. Its catalog parent differs from the first.
other_catalog=$tmp/elsewhere/catalog
if "$ledger_bin" context --catalog-root "$other_catalog" --workspace "$fresh/other" \
    --read-only --definition "$definition" --owner-manifest "$manifest" \
    >"$fresh/unresolved.json"; then
  exit 1
else
  test "$?" -eq 3
fi
"$jaq_bin" -e '.error_code == "OwnerPreparationRequired" and .store_root == null' \
  "$fresh/unresolved.json" >/dev/null
"$ledger_bin" context --catalog-root "$other_catalog" --workspace "$fresh/other" \
  --store-id "$fresh_id" --register-root "$fresh_root" >"$fresh/registered.json"
"$jaq_bin" -e --arg root "$fresh_root" '.store_root == $root' "$fresh/registered.json" >/dev/null
export other_catalog

# Interpose after the actual fresh project and before native transact. All
# pending reads must stop before maintenance. The same source must import
# concurrently into a different initialized root.
cat >"$fresh/interleave" <<'EOF'
#!/bin/sh
set -eu
if [ "$1" = transact ]; then
  base=${ledger_home%/custody}
  ledger_path=$fixture_ledger workspace=$base/other settlement=$base/import.json
  for selection in attached unregistered alternate; do
    if [ "$selection" != attached ]; then store_root= store_id=; fi
    if [ "$selection" = alternate ]; then ledger_home=$other_catalog; fi
    if sh "$base/step.sh" --ensure-owner 2>"$base/busy"; then
      exit 1
    else
      test "$?" -eq 75
    fi
    grep -q '^no capture started[.] custody busy at ' "$base/busy"
    test ! -e "$settlement"
  done
  ledger_home=$base/control store_root=$control_root store_id=$control_id
  sh "$base/step.sh" --ensure-owner
fi
exec "$fixture_ledger" "$@"
EOF
chmod +x "$fresh/interleave"
control_root=$("$jaq_bin" -r '.store_root' "$fresh/control.json")
control_id=$("$jaq_bin" -r '.store_id' "$fresh/control.json")
export control_root control_id
step_ledger=$fresh/interleave
append "$valid" "$fresh/empty.json" "$first" >"$fresh/first.json"
step_ledger=$ledger_bin
"$jaq_bin" -e '.effects[0].result == "appended"' "$fresh/first.json" >/dev/null
"$ledger_bin" project --definition "$definition" --projection custody-basis \
  --store-root "$control_root" --store-id "$control_id" --format json >"$fresh/imported.json"
lookup "$fresh/alias.json" "$fresh/imported.json" |
  "$jaq_bin" -e '.existing_ids | length == 1' >/dev/null

# Return that capture to its prepared journal, as if it was interrupted just
# before publication. The stale second must be refused without a second row.
# Settlement under the lock completes the first capture on the judged store.
uv run --no-project python -I - "$fresh_root" <<'PY'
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
refused 75 "$fresh/alias.json" "$fresh/empty.json" "$second"
"$jaq_bin" -e --arg id "$fresh_id" --arg root "$fresh_root" '
  .store_id == $id and .store_root == $root
' "$settlement" >/dev/null
snapshot "$fresh/one.json"
"$jaq_bin" -e '.data | length == 1' "$fresh/one.json" >/dev/null
lookup "$valid" "$fresh/one.json" |
  "$jaq_bin" -e '.existing_ids | length == 1' >/dev/null
# The visible row refuses the same stale decision. A refreshed basis cannot
# stand in for the one that was judged.
refused 75 "$fresh/alias.json" "$fresh/empty.json" "$second"
grep -q 'changed since the judged basis' "$fresh/reason"
refused 75 "$fresh/alias.json" "$fresh/one.json" "$second"
grep -q 'differs from the judged stream' "$fresh/reason"
"$jaq_bin" '
  .record.witness_subject.input_state_or_trace =
    "replay a pending completion after restart without an admission token" |
  .record.observed_fact = "Recovery admitted the completion without the required token." |
  .record.detection_boundary = "test:recovery-property" |
  .record.independence_basis = "Restart and replay enter through the recovery path." |
  .record.source_refs[0].summary = "Recovery property case 3 at the witnessed head."
' "$tmp/next-witness.json" >"$fresh/recovery.json"
third=$(judge "$fresh/recovery.json" "$fresh/one.json")

# A known launch failure differs from a lost reply after maintenance.
(
  fixture_gate=$fresh/missing-directory
  refused 66 "$fresh/recovery.json" "$fresh/one.json" "$third"
  grep -q 'maintenance did not start.*missing-directory' "$fresh/reason"
  test ! -s "$settlement"
)
step_ledger=$fresh/missing-executable
refused 66 "$fresh/recovery.json" "$fresh/one.json" "$third"
grep -q 'maintenance did not start.*missing-executable' "$fresh/reason"
test ! -s "$settlement"

# The launcher can fail before any helper code runs. Only its check proves
# that, whether uv is absent or finds no interpreter. The same bare status
# from the helper launch itself leaves the effect unknown.
for fault in absent check; do
  (
    if [ "$fault" = absent ]; then step_path=$fresh/no-uv; else export uv_fault=$fault; fi
    refused 66 "$fresh/recovery.json" "$fresh/one.json" "$third"
    grep -q 'maintenance did not start.*unavailable' "$fresh/reason"
    test ! -s "$settlement"
  )
done
(
  export uv_fault=helper
  if append "$fresh/recovery.json" "$fresh/one.json" "$third" \
      >"$fresh/refused.json" 2>"$fresh/reason"; then
    exit 1
  else
    test "$?" -eq 2
  fi
  if grep -q 'no capture started' "$fresh/reason"; then exit 1; fi
)

# Losing the executable after projection preserves confirmed maintenance.
step_ledger=$fresh/vanish
cat >"$step_ledger" <<'EOF'
#!/bin/sh
set -eu
if [ "$1" = project ]; then rm "$0"; fi
exec "$fixture_ledger" "$@"
EOF
chmod +x "$step_ledger"
refused 66 "$fresh/recovery.json" "$fresh/one.json" "$third"
grep -q 'maintenance succeeded' "$fresh/reason"
"$jaq_bin" -e --arg id "$fresh_id" '.store_id == $id' "$settlement" >/dev/null

# Only a typed context failure gets 69. Even a successful context from the
# other store cannot confirm settlement here. Preserve the exact reply.
cat >"$fresh/blocked" <<'EOF'
#!/bin/sh
if [ "$1" = project ]; then
  test "$#" -eq 11 && test "$2" = --definition && test "$3" = "$counterexample_definition" &&
    test "$4" = --store-root && test "$5" = "$store_root" &&
    test "$6" = --store-id && test "$7" = "$store_id" &&
    test "$8" = --projection && test "$9" = custody-basis &&
    test "${10}" = --format && test "${11}" = json || exit 1
  exec "$fixture_ledger" "$@"
fi
test "$1" = context || exit 1
if [ "$2" = --catalog-root ]; then
  test "$3" = "$ledger_home" || exit 1
  case "$# $4" in
    '5 --workspace') test -n "$workspace" && test "$5" = "$workspace" || exit 1 ;;
    '5 --store-id')
      expected=$store_id
      if [ -z "$expected" ] && [ -n "$workspace" ] && [ "$reply_status" = 3 ]; then
        expected=${supplied_id-$control_id}
      fi
      test -n "$expected" && test "$5" = "$expected" || exit 1 ;;
    '4 --list-stores')
      # Note every attempt. Success lists for direct ensure alone. A refusal
      # lists only after a lookup of this attempt failed and none resolved.
      echo "$4" >>"$settlement.queries"
      if [ "$reply_status" = 0 ]; then
        test -z "$workspace" || exit 1
      else
        grep -q ' [1-9]' "$settlement.queries" &&
          ! grep -q ' 0$' "$settlement.queries" || exit 1
      fi ;;
    *) exit 1 ;;
  esac
  if "$fixture_ledger" "$@"; then status=0; else status=$?; fi
  echo "$4 $status" >>"$settlement.queries"
  exit "$status"
fi
cat "${ledger_home%/*}/reply"
exit "$reply_status"
EOF
chmod +x "$fresh/blocked"
step_ledger=$fresh/blocked
export reply_status=3
echo '{"schema":"ledger-workspace-context-error/v1","status":"blocked","error_code":"TransactionCorrupt"}' >"$fresh/reply"
refused 69 "$fresh/recovery.json" "$fresh/one.json" "$third"
cmp "$fresh/reply" "$settlement"
# An omitted workspace leaves the typed condition intact. A conflicting one
# cannot establish a need for quiescence here.
"$jaq_bin" '.error_code = "PreparationRequiresQuiescence"' "$settlement" >"$fresh/reply"
refused 69 "$fresh/recovery.json" "$fresh/one.json" "$third"
"$jaq_bin" --arg other "$fresh/other" '.workspace_root = $other' "$settlement" >"$fresh/reply"
refused 70 "$fresh/recovery.json" "$fresh/one.json" "$third"
cmp "$fresh/reply" "$settlement"
for reply in untyped missing malformed mismatched; do
  case "$reply" in
    untyped) echo '{"error_code":"TransactionCorrupt"}' >"$fresh/reply" ;;
    missing) : >"$fresh/reply" ;;
    malformed) reply_status=0; echo '{' >"$fresh/reply" ;;
    mismatched) cp "$fresh/import.json" "$fresh/reply" ;;
  esac
  refused 70 "$fresh/recovery.json" "$fresh/one.json" "$third"
  cmp "$fresh/reply" "$settlement"
done

unconfirmed() {
  settlement=$(mktemp "$fresh/settled.XXXXXX")
  if step "$@" 2>"$fresh/reason"; then exit 1; else test "$?" -eq 70; fi
  grep -q '^no capture started[.] resolve unknown maintenance effects' "$fresh/reason"
  cmp "$fresh/reply" "$settlement"
}
replied() {
  expected=$1
  shift
  settlement=$(mktemp "$fresh/settled.XXXXXX")
  if step "$@" 2>"$fresh/reason"; then status=0; else status=$?; fi
  test "$status" -eq "$expected"
  if [ "$expected" = 69 ]; then grep -q '^no capture started[.] Ledger reported ' "$fresh/reason"; fi
  cmp "$fresh/reply" "$settlement"
}
# The wrapper notes each identity query of an attempt beside its settlement.
listed() { grep -q '^--list-stores' "$settlement.queries" 2>/dev/null; }
echo '{"schema":"ledger-workspace-context-error/v1","status":"blocked","error_code":"PreparationRequiresQuiescence"}' >"$fresh/quiescence.json"

# The same checkout selects different stores in the two catalogs. Substitute
# only the maintenance reply and let Ledger resolve the actual association.
(
  fresh_root= fresh_id=
  unconfirmed --ensure-owner
  step_workspace=$fresh/other/.
  unconfirmed --ensure-owner
  step_catalog=control settlement=$fresh/named.json
  step --ensure-owner
  cmp "$fresh/reply" "$settlement"

  # Both checkouts select the same custody store. The reply names repo.
  step_catalog=custody
  cp "$fresh/context.json" "$fresh/reply"
  unconfirmed --ensure-owner
)
# A typed failure can report a selector. The other checkout resolves to the
# custody store here and to the control store in its own catalog. A failure
# naming the control store contradicts the first association. The same reply
# stays actionable where the catalog agrees or holds no association, and so
# does a failure without a selector.
(
  "$ledger_bin" context --catalog-root "$fresh/custody" --workspace "$fresh/other" |
    "$jaq_bin" -e --arg root "$fresh_root" '.store_root == $root' >/dev/null
  fresh_root= fresh_id= step_workspace=$fresh/other reply_status=3
  "$jaq_bin" --arg root "$control_root" --arg id "$control_id" '
    . + {store_root: $root, store_id: $id, native_args: ["--store-root", $root, "--store-id", $id]}
  ' "$fresh/quiescence.json" >"$fresh/reply"
  unconfirmed --ensure-owner
  for step_catalog in control unregistered; do
    replied 69 --ensure-owner
  done
  step_catalog=custody
  cp "$fresh/quiescence.json" "$fresh/reply"
  replied 69 --ensure-owner
  sed 's/^{/{"error_code":"TransactionCorrupt",/' "$fresh/quiescence.json" >"$fresh/reply"
  unconfirmed --ensure-owner
)

# The workspace is unregistered, but its proposed ID has a binding. Compare
# the root independently of which source supplies the ID. A scope alone
# supplies it too. Direct lookup carries no Git provenance for this workspace.
(
  apart=$fresh_root
  step_catalog=control step_workspace=$fresh/unbound fresh_root= reply_status=3
  git init -q "$step_workspace"
  if "$ledger_bin" context --catalog-root "$fresh/control" --workspace "$step_workspace" \
      >"$fresh/unbound.json" 2>&1; then exit 1; fi
  grep -q UnregisteredContext "$fresh/unbound.json"
  for source in top preparation arguments scope request; do
    fresh_id=
    case "$source" in
      top) fields='{store_id: $id, store_root: $root}' ;;
      preparation) fields='{preparation: {store_id: $id}, store_root: $root}' ;;
      arguments) fields='{native_args: ["--store-root", $root, "--store-id", $id]}' ;;
      scope) fields='{repository_id: ("ledger-repository:" + $id), store_root: $root}' ;;
      request) fresh_id=$control_id fields='{store_root: $root}' ;;
    esac
    for root in "$control_root" "$apart"; do
      "$jaq_bin" --arg root "$root" --arg id "$control_id" --arg git "$step_workspace/.git" \
        ".git_common_dir = \$git | . + $fields" "$fresh/quiescence.json" >"$fresh/reply"
      if [ "$root" = "$control_root" ]; then
        replied 69 --ensure-owner
      else
        unconfirmed --ensure-owner
      fi
      # The ID lookup resolved this refusal, so the listing stays unread.
      if listed; then exit 1; fi
    done
  done

  # The ID resolves independently of this unregistered linked checkout.
  # Only the checkout establishes which common directory agrees.
  fresh_id= step_workspace=$fresh/linked
  git -C "$fresh/repo" worktree add -q --detach "$step_workspace"
  export GIT_DIR=$fresh/other/.git GIT_WORK_TREE=$fresh/other GIT_COMMON_DIR=$fresh/other/.git
  "$jaq_bin" --arg root "$control_root" --arg id "$control_id" --arg dir "$step_workspace" \
    --arg git "$fresh/repo/.git" '. + {store_root: $root, store_id: $id,
      workspace_root: $dir, git_common_dir: $git}' "$fresh/quiescence.json" >"$fresh/reply"
  replied 69 --ensure-owner
  grep -qx -- '--store-id 0' "$settlement.queries"
  "$jaq_bin" 'del(.git_common_dir)' "$settlement" >"$fresh/reply"
  replied 69 --ensure-owner
  "$jaq_bin" --arg git "$fresh/other/.git" '.git_common_dir = $git' "$settlement" >"$fresh/reply"
  unconfirmed --ensure-owner
)
(
  step_catalog=control fresh_root=$control_root fresh_id=$control_id
  step_ledger=$ledger_bin step_workspace=$fresh/other
  settlement=$fresh/healthy.json
  step --ensure-owner
  "$jaq_bin" -e '.source_coverage == "not_checked"' "$settlement" >/dev/null
  settlement=$fresh/checked.json
  step --reconcile-owner
  "$jaq_bin" -e '.source_coverage == "checked"' "$settlement" >/dev/null
  settlement=$fresh/archive.json
  step --repair-archive
  "$jaq_bin" -e '.workspace_root == null and .git_common_dir == null and
    .source_coverage == "not_checked"' "$settlement" >/dev/null

  # The same healthy reply confirms ensure but leaves reconciliation open.
  cp "$fresh/healthy.json" "$fresh/reply"
  step_ledger=$fresh/blocked settlement=$fresh/known.json
  step --ensure-owner
  cmp "$fresh/reply" "$settlement"
  unconfirmed --reconcile-owner
  "$jaq_bin" 'del(.source_coverage)' "$fresh/checked.json" >"$fresh/reply"
  unconfirmed --reconcile-owner

  # The path and store can survive a change of Git family. A scope from
  # another store also conflicts even if the native selector still matches.
  scope=$("$jaq_bin" -r '.repository_id' "$fresh/context.json")
  for change in '.git_common_dir = $git' '.repository_id = $scope'; do
    "$jaq_bin" --arg git "$fresh/repo/.git" --arg scope "$scope" \
      "$change" "$fresh/checked.json" >"$fresh/reply"
    unconfirmed --reconcile-owner
    "$jaq_bin" --arg git "$fresh/repo/.git" --arg scope "$scope" \
      "$change" "$fresh/quiescence.json" >"$fresh/reply"
    (reply_status=3; unconfirmed --ensure-owner)
  done

  # Checked coverage describes the selected family. This checkout belongs
  # to a Git family, so a reply without that identity or without the
  # workspace describes something else. A healthy unchecked ensure can
  # leave its provenance out.
  for change in '.git_common_dir = null' '.workspace_root = null'; do
    "$jaq_bin" "$change" "$fresh/checked.json" >"$fresh/reply"
    unconfirmed --reconcile-owner
    unconfirmed --ensure-owner
  done
  "$jaq_bin" '.workspace_root = null | .git_common_dir = null' \
    "$fresh/healthy.json" >"$fresh/reply"
  replied 0 --ensure-owner

  # A reply can name its owner in three places. Another owner cannot confirm
  # this reconciliation or type its failure. The selected definition can,
  # and so can a reply that names no owner.
  own=$("$jaq_bin" -r '.id' "$definition")
  for named in '.preparation += {owner: $name}' '.owner_health += {definition_id: $name}' \
    '.source_failure += {owner: $name}'; do
    "$jaq_bin" --arg name learnings/protocol "$named" "$fresh/checked.json" >"$fresh/reply"
    unconfirmed --reconcile-owner
    "$jaq_bin" --arg name "$own" "$named" "$fresh/checked.json" >"$fresh/reply"
    replied 0 --reconcile-owner
    reply_status=3
    "$jaq_bin" --arg name learnings/protocol "$named" "$fresh/quiescence.json" >"$fresh/reply"
    unconfirmed --reconcile-owner
    "$jaq_bin" --arg name "$own" "$named" "$fresh/quiescence.json" >"$fresh/reply"
    replied 69 --reconcile-owner
    reply_status=0
  done
  "$jaq_bin" 'del(.preparation) | del(.owner_health) | del(.source_failure)' \
    "$fresh/checked.json" >"$fresh/reply"
  replied 0 --reconcile-owner

  # Null reports are optional. Arrays cannot hide facts on either route.
  "$jaq_bin" -c '. + {preparation:null, owner_health:null, source_failure:null}' \
    "$fresh/checked.json" >"$fresh/reply"
  replied 0 --reconcile-owner
  nulls=$settlement
  for change in '.source_failure = [{error_code:"StoreSlotWithoutBinding"}]' \
    '.owner_health = [{healthy:false}]' '.preparation = []'; do
    "$jaq_bin" "$change" "$nulls" >"$fresh/reply"
    unconfirmed --reconcile-owner
    "$jaq_bin" "$change" "$fresh/quiescence.json" >"$fresh/reply"
    (reply_status=3; unconfirmed --ensure-owner)
  done
  # Invalid JSON constants also fail inside an otherwise valid object.
  for value in NaN '{"detail":NaN}' '{"detail":Infinity}' '{"detail":-Infinity}'; do
    sed "s/\"source_failure\":null/\"source_failure\":$value/" "$nulls" >"$fresh/reply"
    unconfirmed --reconcile-owner
  done

  # A matching owner cannot clear a source error on either workspace path.
  source_error='.source_failure = {owner: $name, error_code: "StoreSlotWithoutBinding"}'
  "$jaq_bin" --arg name "$own" "$source_error" "$fresh/checked.json" >"$fresh/reply"
  unconfirmed --reconcile-owner
  "$jaq_bin" --arg name "$own" "$source_error" "$fresh/healthy.json" >"$fresh/reply"
  unconfirmed --ensure-owner
  # The same final value cannot erase an earlier error in the original bytes.
  "$jaq_bin" -c '.source_failure = {error_code: null}' "$fresh/checked.json" >"$fresh/reply"
  replied 0 --reconcile-owner
  sed 's/"source_failure":{/&"error_code":"StoreSlotWithoutBinding",/' \
    "$settlement" >"$fresh/reply"
  unconfirmed --reconcile-owner
  "$jaq_bin" '.source_failure = {error_code: .error_code}' "$fresh/quiescence.json" >"$fresh/reply"
  (reply_status=3; replied 69 --reconcile-owner)

  # A reported preparation confirms only an outcome that Ledger accepts on
  # success, for this store and without an error of its own. A typed refusal
  # that reports a failed preparation stays typed.
  elsewhere=$("$jaq_bin" -r '.store_id' "$fresh/context.json")
  apart=$("$jaq_bin" -r '.store_root' "$fresh/context.json")
  for outcome in covered prepared empty; do
    "$jaq_bin" --arg outcome "$outcome" '.preparation += {outcome: $outcome}' \
      "$fresh/checked.json" >"$fresh/reply"
    replied 0 --reconcile-owner
  done
  for report in '{outcome: "reconciliation-required"}' \
    '{outcome: "committed-with-later-failure"}' \
    '{error_code: "PreparationBindingConflict"}' '{store_id: $id}' '{store_root: $root}'; do
    "$jaq_bin" --arg id "$elsewhere" --arg root "$apart" ".preparation += $report" \
      "$fresh/checked.json" >"$fresh/reply"
    unconfirmed --reconcile-owner
  done
  "$jaq_bin" '.error_code = "PreparationRequiresAttention" |
    .preparation = {outcome: "reconciliation-required"}' \
    "$fresh/quiescence.json" >"$fresh/reply"
  (reply_status=3; replied 69 --reconcile-owner)

  # A preparation can locate its store as well. Each root or ID that it
  # supplies must agree with the request, the reply and the catalog on either
  # outcome. Let each of those hold the only other binding in turn, then the
  # catalog with half a top-level pair, and vary one nested fact alone. A
  # typed refusal that reports a partial effect stays typed when the supplied
  # facts agree, whichever of them it leaves out.
  "$jaq_bin" '.error_code = "PreparationRequiresAttention" |
    .preparation = {outcome: "committed-with-later-failure"}' \
    "$fresh/quiescence.json" >"$fresh/attention.json"
  # Complete native arguments can supply either missing field on refusal.
  # Success still requires the full top-level selector.
  "$jaq_bin" --arg root "$control_root" --arg id "$control_id" '
    .preparation += {store_root: $root, store_id: $id} |
    . + {store_root: $root, store_id: $id, native_args: ["--store-root", $root, "--store-id", $id]}
  ' "$fresh/attention.json" >"$fresh/located.json"
  for omit in 'del(.store_id)' 'del(.store_root)'; do
    "$jaq_bin" "$omit" "$fresh/located.json" >"$fresh/reply"
    (reply_status=3; replied 69 --ensure-owner)
    "$jaq_bin" "$omit" "$fresh/healthy.json" >"$fresh/reply"
    unconfirmed --ensure-owner
  done
  for change in '.[1] = $apart' '.[3] = $elsewhere' '.[1] = null' '.[0] = "--repo"' '.[0:2]'; do
    "$jaq_bin" --arg apart "$apart" --arg elsewhere "$elsewhere" \
      ".native_args |= ($change)" "$fresh/located.json" >"$fresh/reply"
    (reply_status=3; unconfirmed --ensure-owner)
  done

  for binding in request reply lookup partial; do
    (
      reply_status=3 step_catalog=unregistered top='{}'
      case "$binding" in
        request) ;;
        reply) fresh_root= fresh_id= top='{store_root: $root, store_id: $id}' ;;
        lookup) fresh_root= fresh_id= step_catalog=control ;;
        partial) fresh_root= fresh_id= step_catalog=control top='{store_id: $id}' ;;
      esac
      for nested in '{store_root: $root, store_id: $id}' '{store_root: $root}' '{store_id: $id}' \
        '{store_root: $apart}' '{store_id: $elsewhere}'; do
        "$jaq_bin" --arg root "$control_root" --arg id "$control_id" \
          --arg apart "$apart" --arg elsewhere "$elsewhere" \
          ". + $top | .preparation += $nested" "$fresh/attention.json" >"$fresh/reply"
        case "$nested" in
          *apart*|*elsewhere*) unconfirmed --ensure-owner ;;
          *) replied 69 --ensure-owner ;;
        esac
      done
    )
  done

  # Direct selection admits neither workspace provenance nor source coverage.
  # Archive repair selects by ID even with a workspace in the environment.
  cp "$fresh/checked.json" "$fresh/reply"
  unconfirmed --repair-archive
  (step_workspace=; unconfirmed --ensure-owner)

  # Vary one fact at a time on an otherwise usable capture selector.
  step_ledger=$ledger_bin step_workspace= settlement=$fresh/direct.json
  step --ensure-owner
  "$jaq_bin" -e '.workspace_root == null' "$settlement" >/dev/null
  review=$(judge "$fresh/recovery.json" "$fresh/imported.json")
  step_ledger=$fresh/blocked
  for change in '.workspace_root = $dir' '.git_common_dir = ($dir + "/.git")' \
    '.source_coverage = "checked"' '.cataloged = false' '.status = "blocked"' \
    '.owner_health.healthy = false' '.source_failure = {error_code: "StoreSlotWithoutBinding"}'; do
    "$jaq_bin" --arg dir "$fresh/other" "$change" "$fresh/direct.json" >"$fresh/reply"
    unconfirmed capture "$fresh/recovery.json" "$fresh/imported.json" "$review"
  done

  # Identity cannot show that workspace preparation ran. Direct access needs
  # no health report. For a workspace the same unchecked reply confirms
  # only a healthy owner.
  "$jaq_bin" 'del(.owner_health)' "$fresh/direct.json" >"$fresh/reply"
  replied 0 --ensure-owner
  replied 0 --repair-archive
  (
    step_workspace=$fresh/other
    unconfirmed --ensure-owner
    unconfirmed capture "$fresh/recovery.json" "$fresh/imported.json" "$review"
  )

  # Each fact that the step reads is optional and has one type. Omitted,
  # null or supplied with that type, it leaves a genuine reconciliation
  # confirmed and a refusal for an unregistered checkout typed. A value of
  # another type is no evidence, whether it tests false or true. Vary one
  # fact alone on both replies. Each then stops before any catalog read.
  untyped() { unconfirmed "$@"; test ! -e "$settlement.queries"; }
  vary() {
    for base in checked quiescence; do
      "$jaq_bin" --arg own "$own" --arg root "$control_root" --arg id "$control_id" \
        --arg dir "$fresh/unbound" "$1" "$fresh/$base.json" >"$fresh/reply"
      case "$base" in
        checked) (step_workspace=$fresh/other; $2 --reconcile-owner) ;;
        *) (reply_status=3 fresh_root= fresh_id= step_workspace=$fresh/unbound; $3 --ensure-owner) ;;
      esac
    done
  }
  absent='{preparation: {owner: null, error_code: null, outcome: null, store_root: null,
    store_id: null}, owner_health: {definition_id: null, definition_digest: null,
    healthy: null, slots: null}, source_failure: {owner: null, error_code: null}}'
  agreed='{store_root: $root, store_id: $id, native_args: ["--store-root", $root, "--store-id", $id],
    repository_id: ("ledger-repository:" + $id), workspace_root: (.workspace_root // $dir),
    git_common_dir: (.git_common_dir // ($dir + "/.git")),
    source_coverage: (.source_coverage // "not_checked"), cataloged: (.cataloged // false),
    authority_granted: false,
    preparation: {owner: $own, outcome: "covered", store_root: $root, store_id: $id},
    owner_health: {definition_id: $own, healthy: true, slots: [{name: "events"}]},
    source_failure: {owner: $own}}'
  for change in . ". + $absent" ". + $agreed"; do vary "$change" 'replied 0' 'replied 69'; done
  for change in '. + {schema: w}' '. + {status: w}' '. + {error_code: w}' \
    '. + {source_coverage: w}' '. + {cataloged: w}' '. + {authority_granted: w}' \
    '. + {workspace_root: w}' '. + {git_common_dir: w}' '. + {store_root: w}' \
    '. + {store_id: w}' '. + {native_args: w}' '. + {repository_id: w}' \
    '.preparation += {owner: w}' '.preparation += {error_code: w}' \
    '.preparation += {outcome: w}' '.preparation += {store_root: w}' \
    '.preparation += {store_id: w}' '.owner_health += {definition_id: w}' \
    '.owner_health += {definition_digest: w}' '.owner_health += {healthy: w}' \
    '.owner_health += {slots: w}' '.owner_health += {slots: [{name: w}]}' \
    '.owner_health += {slots: [{logical_ref: w}]}' '.owner_health += {slots: [{revision: w}]}' \
    '.source_failure += {owner: w}' '.source_failure += {error_code: w}'; do
    for wrong in 0 '[false]'; do vary "def w: $wrong; $change" untyped untyped; done
  done
  # An absolute root needs no ID on refusal. An array is no ID, empty or not.
  vary '. + {store_root: $root, store_id: null}' unconfirmed 'replied 69'
  for wrong in '[]' '["x"]'; do
    vary ". + {store_root: \$root, store_id: $wrong}" untyped untyped
  done
  # A direct capture reads the same facts. A populated store and a current
  # judgment cannot stand in for a typed health, status or error.
  for change in '.owner_health += {healthy: [false]}' '.owner_health += {healthy: 0}' \
    '. + {status: ["blocked"]}' '. + {error_code: 0}'; do
    "$jaq_bin" "$change" "$fresh/direct.json" >"$fresh/reply"
    untyped capture "$fresh/recovery.json" "$fresh/imported.json" "$review"
  done

  # With nullable provenance the catalog still distinguishes the two targets.
  cp "$fresh/direct.json" "$fresh/reply"
  replied 0 --ensure-owner
  fresh_root= fresh_id= step_workspace=$fresh/other
  step_catalog=custody
  unconfirmed --ensure-owner
  step_catalog=control settlement=$fresh/nullable.json
  step --ensure-owner
  cmp "$fresh/reply" "$settlement"
)
step_ledger=$ledger_bin
settlement=$fresh/resolved.json
step --ensure-owner
snapshot "$fresh/resolved-basis.json"
third=$(judge "$fresh/recovery.json" "$fresh/resolved-basis.json")
append "$fresh/recovery.json" "$fresh/resolved-basis.json" "$third" >"$fresh/distinct.json"
"$jaq_bin" -e '.effects[0].result == "appended"' "$fresh/distinct.json" >/dev/null
snapshot "$fresh/two.json"
"$jaq_bin" -e '.data | length == 2' "$fresh/two.json" >/dev/null

# The genuine one-row receipt conflicts with the live two-row projection.
# Use a third input judged on that projection so staleness cannot explain 70.
(
  settlement=$fresh/current.json
  step --ensure-owner
  cat "$fresh/resolved.json" "$settlement" "$fresh/two.json" | "$jaq_bin" -es '
    .[1].owner_health as $now | .[2] as $basis |
    $now.definition_digest == $basis.definition.digest and
    $now.slots[0].name == "events" and $now.slots[0].logical_ref == $basis.store.logical_ref and
    $now.slots[0].revision == $basis.store.revision and
    .[0].owner_health.slots[0].revision != $basis.store.revision' >/dev/null
  "$jaq_bin" '.record.witness_subject.input_state_or_trace =
    "transition from paused to completed without the required admission token"' \
    "$valid" >"$fresh/paused.json"
  review=$(judge "$fresh/paused.json" "$fresh/two.json")
  step_ledger=$fresh/blocked
  cp "$fresh/resolved.json" "$fresh/reply"
  replied 0 --ensure-owner
  unconfirmed capture "$fresh/paused.json" "$fresh/two.json" "$review"
  for change in '.owner_health.definition_digest = "other"' '.owner_health.slots[0].name = "other"' \
    '.owner_health.slots[0].logical_ref = "other"' '.owner_health.slots = [false]'; do
    "$jaq_bin" "$change" "$fresh/current.json" >"$fresh/reply"
    unconfirmed capture "$fresh/paused.json" "$fresh/two.json" "$review"
  done
  # Current or omitted revision evidence leaves the older judgment stale.
  for change in '.' 'del(.owner_health.slots[0].revision)' '.owner_health = {healthy:true}'; do
    "$jaq_bin" "$change" "$fresh/current.json" >"$fresh/reply"
    replied 75 capture "$fresh/recovery.json" "$fresh/resolved-basis.json" "$third"
    grep -q '^no capture started[.] custody or definition changed since the judged basis' "$fresh/reason"
  done
)

# The only writer in this isolated workspace exits before we model legacy
# history without advisory files. No other writer can start during import.
fresh=$tmp/legacy
mkdir -p "$fresh/repo"
"$ledger_bin" context --catalog-root "$fresh/custody" --workspace "$fresh/repo" \
  --initialize >"$fresh/context.json"
fresh_root=$("$jaq_bin" -r '.store_root' "$fresh/context.json")
fresh_id=$("$jaq_bin" -r '.store_id' "$fresh/context.json")
"$ledger_bin" transact --definition "$definition" --operation capture --repo "$fresh/repo" \
  --input "submission=$valid" --format json >"$fresh/local.json"
find "$fresh/repo/.ledger" -type f -name '*.cas.lock.advisory' -delete
settlement=$fresh/blocked.json
if step --ensure-owner 2>"$fresh/reason"; then
  exit 1
else
  test "$?" -eq 69
fi
grep -q '"PreparationRequiresQuiescence"' "$settlement"
test ! -e "$fresh_root/.ledger/review-fold/counterexamples/events.jsonl"
settlement=$fresh/confirmed.json
step --ensure-owner --confirm-no-legacy-writers
snapshot "$fresh/imported.json"
"$jaq_bin" -e --arg id "$counterexample_id" '.data | map(.id) == [$id]' "$fresh/imported.json" >/dev/null

# A second directory holds the same legacy history and no registration. Its
# first preparation reports a pending selector that the catalog cannot
# resolve yet. That refusal stays typed. The confirmed import then publishes
# a store that the catalog selects and that keeps the original ID.
mkdir "$fresh/pending"
"$ledger_bin" transact --definition "$definition" --operation capture --repo "$fresh/pending" \
  --input "submission=$valid" --format json >"$fresh/pending.json"
find "$fresh/pending/.ledger" -type f -name '*.cas.lock.advisory' -delete
fresh_root= fresh_id= step_workspace=$fresh/pending settlement=$fresh/unpublished.json
if step --ensure-owner 2>"$fresh/reason"; then
  exit 1
else
  test "$?" -eq 69
fi
"$jaq_bin" -e '
  .error_code == "PreparationRequiresQuiescence" and (.store_root | type) == "string"
' "$settlement" >/dev/null
if "$ledger_bin" context --catalog-root "$fresh/custody" --workspace "$fresh/pending" \
    >"$fresh/lookup" 2>&1; then
  exit 1
fi
grep -q UnregisteredContext "$fresh/lookup"

# The catalog retains that registration and resolves neither the workspace
# nor the ID. Only its listing can compare a refused root, and the scope
# names the pending ID. Substitute the maintenance reply alone. The catalog
# and its listing stay real.
"$ledger_bin" context --catalog-root "$fresh/custody" --list-stores >"$fresh/listing.json"
pending_root=$("$jaq_bin" -r '.store_root' "$fresh/unpublished.json")
pending_id=$("$jaq_bin" -r --arg root "$pending_root" '
  .pending[].registration | select(.store_root == $root) | .store_id
' "$fresh/listing.json")
test -n "$pending_id"
"$jaq_bin" -e --arg scope "ledger-repository:$pending_id" '.repository_id == $scope' \
  "$fresh/unpublished.json" >/dev/null
if "$ledger_bin" context --catalog-root "$fresh/custody" --store-id "$pending_id" \
    >"$fresh/lookup" 2>&1; then
  exit 1
fi
grep -q SelectedStoreNotCataloged "$fresh/lookup"
# The cataloged store of this catalog supplies another root, ID and scope.
apart=$("$jaq_bin" -r '.store_root' "$fresh/context.json")
elsewhere=$("$jaq_bin" -r '.store_id' "$fresh/context.json")
(
  step_ledger=$tmp/fresh/blocked reply_status=3 supplied_id=$pending_id
  export supplied_id

  # The genuine refusal stays attributed. Its scope names its own store, so
  # the scope of another store contradicts it and an absent scope does not.
  cp "$fresh/unpublished.json" "$fresh/reply"
  replied 69 --ensure-owner
  listed
  "$jaq_bin" --arg id "$elsewhere" '.repository_id = ("ledger-repository:" + $id)' \
    "$fresh/unpublished.json" >"$fresh/reply"
  unconfirmed --ensure-owner
  "$jaq_bin" 'del(.repository_id)' "$fresh/unpublished.json" >"$fresh/reply"
  replied 69 --ensure-owner

  # Let each source supply the pending ID in turn, a scope alone included,
  # for a workspace and for direct access. The retained root keeps the typed
  # refusal and any other root contradicts the registration. Then add a
  # scope to each other source. Only the scope of the same ID agrees.
  for source in top preparation arguments scope request direct; do
    (
      case "$source" in
        top) fields='{store_id: $id, store_root: $root}' ;;
        preparation) fields='{preparation: {store_id: $id, store_root: $root}}' ;;
        arguments) fields='{native_args: ["--store-root", $root, "--store-id", $id]}' ;;
        scope) fields='{repository_id: ("ledger-repository:" + $id), store_root: $root}' ;;
        request) fresh_id=$pending_id fields='{store_root: $root}' ;;
        direct) fresh_id=$pending_id step_workspace= fields='{store_root: $root}' ;;
      esac
      for root in "$pending_root" "$apart"; do
        "$jaq_bin" --arg root "$root" --arg id "$pending_id" ". + $fields" \
          "$tmp/fresh/quiescence.json" >"$fresh/reply"
        if [ "$root" = "$pending_root" ]; then
          replied 69 --ensure-owner
        else
          unconfirmed --ensure-owner
        fi
        listed
      done
      if [ "$source" != scope ]; then
        for scope in "$pending_id" "$elsewhere"; do
          "$jaq_bin" --arg root "$pending_root" --arg id "$pending_id" --arg scope "$scope" \
            ". + $fields | .repository_id = (\"ledger-repository:\" + \$scope)" \
            "$tmp/fresh/quiescence.json" >"$fresh/reply"
          if [ "$scope" = "$pending_id" ]; then
            replied 69 --ensure-owner
          else
            unconfirmed --ensure-owner
          fi
        done
      fi
    )
  done

  # Missing evidence decides nothing. Without both an ID and a root there
  # is no comparison and no listing, even when the root belongs to another
  # entry. A refusal before any selection reads nothing at all.
  for fields in '{store_id: $id}' '{repository_id: ("ledger-repository:" + $id)}' \
    '{store_root: $root}' '{}'; do
    "$jaq_bin" --arg root "$apart" --arg id "$pending_id" ". + $fields" \
      "$tmp/fresh/quiescence.json" >"$fresh/reply"
    replied 69 --ensure-owner
    if listed; then exit 1; fi
  done
  # An ID that this catalog never held and an absent catalog are compared
  # and stay as reported. The other entry's root proves no association.
  "$jaq_bin" --arg root "$apart" --arg id "$control_id" '. + {store_id: $id, store_root: $root}' \
    "$tmp/fresh/quiescence.json" >"$fresh/reply"
  (supplied_id=$control_id; replied 69 --ensure-owner; listed)
  "$jaq_bin" --arg root "$apart" --arg id "$pending_id" '. + {store_id: $id, store_root: $root}' \
    "$tmp/fresh/quiescence.json" >"$fresh/reply"
  (step_catalog=unregistered; replied 69 --ensure-owner; listed)
)
settlement=$fresh/published.json
step --ensure-owner --confirm-no-legacy-writers
fresh_root=$("$jaq_bin" -r '.store_root' "$settlement")
fresh_id=$("$jaq_bin" -r '.store_id' "$settlement")
snapshot "$fresh/published-basis.json"
"$jaq_bin" -e --arg id "$counterexample_id" '.data | map(.id) == [$id]' \
  "$fresh/published-basis.json" >/dev/null

# Publication keeps the pending identity. The workspace lookup now resolves
# the same refusals, so either outcome leaves the listing unread.
test "$fresh_root" = "$pending_root"
test "$fresh_id" = "$pending_id"
(
  step_ledger=$tmp/fresh/blocked reply_status=3 fresh_root= fresh_id=
  for root in "$pending_root" "$apart"; do
    "$jaq_bin" --arg root "$root" --arg id "$pending_id" '. + {store_id: $id, store_root: $root}' \
      "$tmp/fresh/quiescence.json" >"$fresh/reply"
    if [ "$root" = "$pending_root" ]; then
      replied 69 --ensure-owner
    else
      unconfirmed --ensure-owner
    fi
    if listed; then exit 1; fi
  done
)

# Checked coverage describes one source family. A plain directory has no Git
# identity and its reconciliation says so. Once the directory joins a Git
# family attached to the same store, that reply describes another family.
# Only a reconciliation of the new family confirms.
settlement=$fresh/plain.json
step --reconcile-owner --confirm-no-legacy-writers
"$jaq_bin" -e '.source_coverage == "checked" and .git_common_dir == null' \
  "$settlement" >/dev/null
git -C "$fresh/pending" init -q
git -C "$fresh/pending" -c user.name=Fixture -c user.email=fixture@example.invalid \
  -c commit.gpgsign=false -c tag.gpgsign=false -c core.hooksPath=/dev/null \
  commit --allow-empty -qm fixture
"$ledger_bin" context --catalog-root "$fresh/custody" --workspace "$fresh/pending" \
  --store-id "$fresh_id" --attach-workspace >"$fresh/attached.json"
cp "$fresh/plain.json" "$fresh/reply"
step_ledger=$tmp/fresh/blocked
unconfirmed --reconcile-owner --confirm-no-legacy-writers
step_ledger=$ledger_bin settlement=$fresh/family.json
step --reconcile-owner --confirm-no-legacy-writers
"$jaq_bin" -e '.source_coverage == "checked" and (.git_common_dir | type) == "string"' \
  "$settlement" >/dev/null

# An isolated store answers direct preparation without a health report or
# coverage. A second catalog associates a directory holding earlier history
# with that store. The direct reply cannot stand in for the workspace
# preparation, which alone imports the row.
fresh=$tmp/shared
mkdir -p "$fresh/repo"
"$ledger_bin" context --catalog-root "$fresh/isolated" --initialize >"$fresh/context.json"
fresh_root=$("$jaq_bin" -r '.store_root' "$fresh/context.json")
fresh_id=$("$jaq_bin" -r '.store_id' "$fresh/context.json")
step_catalog=isolated step_workspace= settlement=$fresh/reply
step --ensure-owner
"$jaq_bin" -e '.source_coverage == "not_checked" and .workspace_root == null and
  .owner_health.healthy != true' "$fresh/reply" >/dev/null
"$ledger_bin" transact --definition "$definition" --operation capture --repo "$fresh/repo" \
  --input "submission=$valid" --format json >"$fresh/local.json"
"$ledger_bin" context --catalog-root "$fresh/custody" --workspace "$fresh/repo" \
  --store-id "$fresh_id" --register-root "$fresh_root" >"$fresh/registered.json"
step_catalog=custody step_workspace=$fresh/repo step_ledger=$tmp/fresh/blocked
unconfirmed --ensure-owner
snapshot "$fresh/unprepared.json"
"$jaq_bin" -e '.data == []' "$fresh/unprepared.json" >/dev/null
# The same ID and physical root now have a workspace in this catalog.
# Direct ensure cannot skip its import, even inside capture.
step_workspace=
review=$(judge "$valid" "$fresh/unprepared.json")
unconfirmed --ensure-owner
unconfirmed capture "$valid" "$fresh/unprepared.json" "$review"
step_ledger=$ledger_bin settlement=$fresh/required.json
if step --ensure-owner 2>"$fresh/reason"; then exit 1; else test "$?" -eq 69; fi
"$jaq_bin" -e '.error_code == "OwnerPreparationRequiresWorkspace"' "$settlement" >/dev/null
step_workspace=$fresh/repo settlement=$fresh/imported.json
step --ensure-owner
snapshot "$fresh/basis.json"
"$jaq_bin" -e --arg id "$counterexample_id" '.data | map(.id) == [$id]' \
  "$fresh/basis.json" >/dev/null

# A row now establishes presence for the very same unchecked reply. Capture
# confirms maintenance too, then rejects the stale empty basis.
step_workspace= settlement=$fresh/healthy.json
step --ensure-owner
cat "$fresh/reply" "$settlement" | "$jaq_bin" -es '.[1].owner_health.healthy == true and
  (.[0] | del(.owner_health)) == (.[1] | del(.owner_health))' >/dev/null
step_ledger=$tmp/fresh/blocked
replied 0 --ensure-owner
replied 75 capture "$valid" "$fresh/unprepared.json" "$review"
grep -q 'changed since the judged basis' "$fresh/reason"

echo "review-fold counterexample corpus: pass"
