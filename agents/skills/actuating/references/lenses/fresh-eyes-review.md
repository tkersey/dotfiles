# Fresh-Eyes Review Lens

Start from the accepted outcome, not the candidate's architecture or rationale.
Independently reconstruct the actors, required observations, compatibility,
effects, and resource bounds from accessible requirements. Shared authoritative
facts are necessary; incumbent explanations are hypotheses to test.

Trace a representative required scenario end to end, then attack a materially
different valid case or failure path supported by the domain. Work backward
from the required outcome: what must be known, distinguished, or controlled for
it to follow, and where does the candidate supply it? Seek a source-permitted
case where every local check holds yet the required outcome fails, or where a
consequential decision merges cases with no common permitted answer (accounting
for interactions, pending effects, observation age, and actual authority).

Look for omitted behavior, erased distinctions, integration gaps, unhandled
recovery, and required ordering or progress/liveness that can fail while every
internal state stays valid (grounding liveness in actual scheduler/environment
assumptions).

Then challenge inherited constraints and introduced obligations:
- What new coordination, recovery, or operational duties does this change
  impose on callers, operators, or later edits, and what accepted requirement
  justifies them?
- Does the candidate invent stronger guarantees (freshness, locking, retries,
  persistence, broader modes) that violate accepted tolerances or add
  unjustified machinery?
- Could an ordinary existing path or host guarantee satisfy the same outcome
  without a parallel mechanism?

A different admissible construction alone does not falsify correctness; it
refutes a necessity or impossibility claim only when that claim is explicit and
the alternative meets the same constraints. Without a violated obligation, put
any grounded simplification opportunity in `overall_explanation`, never in
`findings`.

For each actionable finding, give the required outcome or challenged claim,
independently reconstructed scenario, concrete mismatch or claim-refuting
alternative, and decisive evidence/countercase. Keep missing authority explicit
as an evidence gap. Continue beyond the first finding; do not implement fixes,
invoke other skills, or launch reviews.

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
