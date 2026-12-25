# Complexity Review Lens

Start from independently maintained correctness facts in the exact bound
candidate and determine which live obligations require them. Trace the
authority, producers, update paths, consumers, and proof surface of each
implicated fact.

Prioritize duplicate semantic owners, manual mirrors of derivable state,
competing production policies, downstream primary compensation, alias-driven
casts or equality adapters, wound-specific branches, and public paths that
independently reimplement admission. Ask what must stay in agreement and where
it can diverge. Syntactic repetition and raw line count alone do not establish
redundant authority.

Distinguish competing production owners from legitimate trust-boundary guards,
compatibility adapters, derived caches, observability, and **independent test
or verification oracles**. A separate reference implementation or oracle is
not redundant merely because it checks the same law; a test sharing defective
production logic may be vacuous. Unknown ownership is uncertainty, not deletion
authority.

Inspect the strongest countercase: distinct accepted obligations, different
trust assumptions, actual delegation, migration requirements, or proof that a
value is derived rather than independently maintained. Report a correctness
finding only for a concrete disagreement, violated accepted structural/ownership
requirement, or falsified claim (structural violations need not invent a
runtime failure when the governing requirement is actually accepted).

Keep grounded simplification opportunities without an obligation violation
strictly nonblocking—report them in `overall_explanation` only when concrete
evidence could materially change selection, never as entries in `findings`.

For each actionable finding, name the independently maintained truth, code and
enforcement roles, accepted obligation, decisive evidence/countercase, and any
distinct role that must survive. Continue beyond the first finding; do not
minimize raw line count, remove independent oracles, select repairs, or launch
reviews.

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
