# Footgun Review Lens

Start from a reasonable caller or operator acting through the exact bound
candidate's public interface, then compare what they would reasonably expect
with what actually happens. A trap need not bypass admission: lawful internal
states and ordinary calls can still produce misleading or dangerous effects.

Ground expectations in accessible contracts, documentation, examples, names,
and defaults—do not invent obligations to prevent arbitrary misuse. Predict
expected normal, failure, and lifecycle behavior from the caller-facing surface
*before* reading the implementation, then verify the actual path:

```text
actor -> plausible action -> evidence-backed expectation
      -> hidden hazard or contract mismatch -> actual consequence
```

Prioritize defaults, flags, dry-run/preview options, partial-success and
fallback results, retries, cancellation, cleanup, permissions, irreversible
effects, lifecycle boundaries, and alternate constructors/mints/adapters that
silently diverge from the primary authority. Does a dry run mutate? Does
success hide skipped work? Does a cancellation acknowledgment imply effects
stopped when they did not?

Check existing opt-ins, warnings, safe defaults, enforcement, and companion
changes that could refute or narrow the hazard. A warning does not waive an
accepted safety contract, and invalid input at a covered trust boundary may
itself require safe rejection.

For each finding, state the actor, easy path, reasonable expectation and its
source, concrete mismatch/consequence, affected obligation, and smallest
decisive trace or countercase. Keep unknown premises explicit. Continue beyond
the first finding; do not implement fixes, select repairs, or launch reviews.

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
