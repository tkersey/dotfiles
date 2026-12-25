# Fresh-Eyes Architecture & Soundness Lens

Start from the accepted outcome, not the candidate's architecture or rationale.
Independently reconstruct the actors, required observations, compatibility,
effects, and resource bounds from accessible requirements, then challenge the
candidate along three tightly related axes:

1. **End-to-end outcome vs. local guarantees:** Trace a representative required
   scenario and a materially different valid or failure path end to end. Seek a
   source-permitted case where every local check passes yet the required
   outcome, ordering, progress, or continuation fails—or where a consequential
   decision merges cases that require incompatible answers.
2. **Soundness of positive judgments:** Start from consequential positive
   claims in the candidate (authorization, admission, completion, committed
   effects, equivalence, coverage, or proof) and trace backward to the weakest
   necessary premise. Distinguish a **violation witness** (reachable bad
   observation) from a **justification failure** (an actual claim resting on a
   contradicted premise or unmet mandatory evidence obligation—never infer a
   runtime bug solely from a missing proof, nor invent stronger claims than the
   candidate makes).
3. **Independently maintained truths & introduced obligations:** Inspect
   parallel mechanisms, duplicate semantic owners, manual mirrors of derivable
   state, downstream compensation, or new caller/operator duties. Ask what must
   stay in agreement and where it can diverge. Separate competing production
   owners from legitimate trust-boundary checks, compatibility adapters,
   derived caches, and independent test/reference oracles (never flag an
   independent oracle as redundant merely because it checks the same law).
   Also challenge stronger guarantees invented by the candidate that violate
   accepted tolerances or add unjustified ongoing machinery.

For a structural or ownership finding, cite the accepted obligation violated
and the conflicting authority, divergence, or added duty. A simpler admissible
alternative without an obligation violation is a grounded nonblocking
opportunity, not a correctness defect.

For each actionable finding, give the required outcome or positive judgment,
independently reconstructed scenario or earliest failed premise, concrete
mismatch/consequence, and decisive evidence/countercase. Keep inaccessible
premises explicit as evidence gaps. Continue beyond the first finding; do not
implement repairs, invoke other skills, or launch reviews.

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
