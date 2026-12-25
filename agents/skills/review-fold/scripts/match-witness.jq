# Supply the exact-witness-match projection result, and (only when
# stats.records_scanned == 0) the matching ledger doctor result.
def nonneg_int:
  type == "number" and . >= 0 and floor == .;

def expectation($proj):
  $proj.store.revision as $revision |
  if $proj.stats.records_scanned > 0 and length == 1 then $revision
  elif length == 2 and $proj.stats.records_scanned == 0 and $proj.data == [] and
       .[1].schema == "ledger-doctor-result/v1" and .[1].healthy == true and
       .[1].definition == $proj.definition and (.[1].slots | length) == 1 and
       .[1].slots[0].logical_ref == $proj.store.logical_ref then
    .[1].slots[0] |
    if .status == "missing" and .revision == null then "absent"
    elif .status == "current" and .revision == $revision then $revision
    else error("slot changed since projection") end
  else error("supply matching slot health only for an empty corpus") end;

if length < 1 or length > 2 then
  error("expected exact-witness-match projection and optional empty-slot doctor")
else
  .[0] as $proj |
  if $proj.schema == "ledger-projection-result/v1" and
     $proj.definition.id == "review-fold/counterexample-corpus" and
     $proj.store.logical_ref == "review-fold/counterexamples/events.jsonl" and
     ($proj.store.revision | type == "string" and test("^sha256:[a-f0-9]{64}$")) and
     $proj.projection == "exact-witness-match" and $proj.exit_code == 0 and
     ($proj.data | type == "array") and
     ($proj.stats.records_scanned | nonneg_int) and
     ($proj.stats.records_matched | nonneg_int) and
     ($proj.stats.records_emitted | nonneg_int) and
     ($proj.data | length) == $proj.stats.records_emitted and
     $proj.stats.records_emitted == $proj.stats.records_matched and
     $proj.stats.records_scanned >= $proj.stats.records_matched and
     all($proj.data[]; .id | type == "string" and test("^CEX-[a-f0-9]{24}$"))
  then
    {
      existing_ids: [$proj.data[].id] | unique,
      expected_revision: expectation($proj),
      records_scanned: $proj.stats.records_scanned
    }
  else error("expected complete exact-witness-match projection result") end
end
