# Soundness-Skeptic Review Lens

Start from a consequential positive judgment in the exact bound candidate and
work backward through the evidence and premises that justify it. Program
decisions count—authorization, admission, success, completion, committed
effects, and reported cancellation—as well as claims of safety, equivalence,
elimination, coverage, or proof. Do not invent a stronger claim than the
candidate actually makes.

Bind the judgment to accessible accepted authority, its required observation,
domain, assumptions, exact subject, and claim strength. Trace its weakest
necessary premise rather than running a generic checklist. Prioritize omitted
sanctioned behavior, lost observations under equivalence or translation,
unchecked bypasses, stale applicability, evidence bound to the wrong artifact,
and sampled or contained evidence presented as complete.

Distinguish two finding bases:

- **Violation witness:** an actual decision or reachable observation
  contradicts the accepted obligation. Give the smallest decisive source trace,
  verifier result, or reproduction plus independent authority for the expected
  observation.
- **Justification failure:** an actual claim depends on a contradicted premise
  or genuinely unmet mandatory evidence obligation. Name that dependency and
  its evidence. Never fabricate a runtime bug from a proof gap; missing
  optional tests establish neither a justification failure nor a runtime bug.

Inspect decisive counterevidence: actual enforcement, caller preconditions,
companion changes, and exact-subject validation. An inaccessible premise stays
an explicit evidence gap, not proof of either defect or satisfaction.

For each finding, state the positive judgment, affected obligation, violation
witness or exact justification failure, earliest failed premise,
claim-strength consequence, and decisive evidence. Continue beyond the first
finding; do not select or implement repairs, or launch reviews.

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
