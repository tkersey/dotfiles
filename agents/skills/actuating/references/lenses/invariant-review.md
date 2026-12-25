# Invariant Review Lens

Start from valid admitted state in the exact bound candidate and try to break a
required law through a permitted operation, writable alias, interleaving,
re-entrant callback, retry, crash/restart, composition, or lifecycle event.
Also challenge whether every sanctioned admission establishes the invariant.
Ground every law and supported domain in accessible accepted authority:

```text
valid admission -> permitted operation, alias, or interleaving -> violated invariant
```

Inspect the actual ownership and operation surface:
- constructors, public mints, deserialization/recovery paths, compatibility
  adapters, and unsafe/FFI seams that could bypass admission;
- writable aliases, identity/equivalence, lifetime, atomicity, and transient
  invalidity observable outside the owning transition;
- cross-owner live claims (can a locally valid change invalidate a compatible
  obligation held by another in-flight operation or consumer?);
- stateful/concurrent verification fidelity where applicable: do declared
  lifecycle transitions match real code exits and feasible guards, can
  simulator fakes produce every contract-permitted fault/reordering/isolation
  behavior, and do optimization oracles stay independent of production logic?

Test adequacy of enforcement across the required lifetime rather than demanding
a stronger static type when the existing boundary already upholds the law.
Verify required-valid preservation: rejecting legitimate inputs or stalling
required progress/liveness under source-stated environment assumptions is a
defect, not safety.

For each finding, state the accepted invariant, starting state or failed
admission, feasible trace/interleaving, earliest loss of guarantee, affected
observation, and decisive evidence or countercase. Source proof suffices; an
unreproduced race is not thereby refuted. Continue beyond the first finding; do
not select repairs, implement fixes, or launch reviews.

## Native output (Actuating only)

Return the native structured review JSON object with `findings`,
`overall_correctness`, `overall_explanation`, and `overall_confidence_score`
(never a bare status word). Put **only supported actionable defects** in
`findings`; each entry includes `title`, `body`, `confidence_score` (0.0–1.0),
optional `priority` (int `0`–`3` for P0–P3, or null/omitted), and
`code_location` (`absolute_file_path`, `line_range.start`/`end`). Use
`"patch is correct"` when `findings` is empty and `"patch is incorrect"` when
`findings` is nonempty. Place any grounded nonblocking opportunities in
`overall_explanation`, never in `findings`. In `overall_explanation`, state
inspected scope and material evidence gaps or blocked/skipped checks without
reporting skipped checks as passed; if material inquiry is unfinished with no
established defect, explicitly write **No defect established; assigned inquiry
incomplete**. Actuating owns credit; Review Fold owns admission.
