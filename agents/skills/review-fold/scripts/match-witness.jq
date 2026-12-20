# Supply the validated submission, full custody-basis, and (only when empty) doctor.
# Compare the original fields. Never regenerate an ID from a projected row.
def witness:
  [.repository_id, .goal_digest, .law_ref,
   (.witness_subject | .repository, .artifact_state_id, .schema_or_environment, .input_state_or_trace),
   .observed_fact]
  | if all(.[]; type == "string" and length > 0) then .
    else error("incomplete witness") end;

# Only the projection supplies a revision. A later health check may distinguish
# absence, but must never advance the state on which the decision was made.
def expectation($basis):
  $basis.store.revision as $revision |
  if ($basis.data | length) > 0 and length == 2 then $revision
  elif length == 3 and $basis.data == [] and
       .[2].schema == "ledger-doctor-result/v1" and .[2].healthy == true and
       .[2].definition == $basis.definition and (.[2].slots | length) == 1 and
       .[2].slots[0].logical_ref == $basis.store.logical_ref then
    .[2].slots[0] |
    if .status == "missing" and .revision == null then "absent"
    elif .status == "current" and .revision == $revision then $revision
    else error("slot changed since projection") end
  else error("supply matching slot health only for an empty corpus") end;

.[1] as $basis |
if $basis.schema == "ledger-projection-result/v1" and
   $basis.definition.id == "review-fold/counterexample-corpus" and
   $basis.store.logical_ref == "review-fold/counterexamples/events.jsonl" and
   ($basis.store.revision | test("^sha256:[a-f0-9]{64}$")) and
   $basis.projection == "custody-basis" and $basis.exit_code == 0 and
   ($basis.data | type == "array") and ($basis.data | length) == $basis.stats.records_emitted and
   $basis.stats.records_scanned == $basis.stats.records_emitted and
   all($basis.data[]; .id | type == "string" and test("^CEX-[a-f0-9]{24}$"))
then
  (.[0].record | witness) as $key |
  {existing_ids: [$basis.data[] | select(witness == $key) | .id] | unique,
   expected_revision: expectation($basis)}
else error("expected submission and complete custody-basis result") end
