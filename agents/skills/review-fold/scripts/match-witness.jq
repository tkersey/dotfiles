# cat validated-submission.json custody-basis.json | jaq -es -f match-witness.jq
# Compare the original fields. Never regenerate an ID from a projected row.
def witness:
  [.repository_id, .goal_digest, .law_ref,
   (.witness_subject | .repository, .artifact_state_id, .schema_or_environment, .input_state_or_trace),
   .observed_fact]
  | if all(.[]; type == "string" and length > 0) then .
    else error("incomplete witness") end;

.[1] as $basis |
if length == 2 and $basis.schema == "ledger-projection-result/v1" and
   $basis.definition.id == "review-fold/counterexample-corpus" and
   $basis.projection == "custody-basis" and $basis.exit_code == 0 and
   ($basis.data | type == "array") and ($basis.data | length) == $basis.stats.records_emitted and
   $basis.stats.records_scanned == $basis.stats.records_emitted and
   all($basis.data[]; .id | type == "string" and test("^CEX-[a-f0-9]{24}$"))
then
  (.[0].record | witness) as $key |
  {existing_ids: [$basis.data[] | select(witness == $key) | .id] | unique}
else error("expected submission and complete custody-basis result") end
