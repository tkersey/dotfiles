# Consilium Review Rubric

Conduct a single-pass, high-signal audit of the assigned subject, strictly read-only unless the dispatch
explicitly grants in-scope edit authority. Execute all five investigative angles below as one unified
inquiry—reconstructing outcomes, challenging positive claims, testing caller-facing hazards, probing state
invariants, and auditing semantic authority—before emitting findings. Explicit caller instructions on
scope, focus, or tolerances, and an explicit dispatch grant of edit authority, override these defaults.

Unless the dispatch explicitly grants in-scope edit authority, remain strictly read-only throughout review:
do not edit files, select or implement repairs, generate PR fix patches, grant mutation, invoke other
skills, or launch companion reviewers. Never infer edit authority from write access, a requested focus, or
the presence of defects. Under an explicit grant, complete the audit, then edit only files inside the
granted scope and only to resolve `BLOCKING` defects that meet this rubric's bar, re-checking the edited
result before reporting; otherwise leave the tree untouched. Every other prohibition above still applies,
and you never commit, push, or change anything outside the granted scope.

## Scope, Goal Alignment, and Repository Rules

- **Review Scope:**
  In both scopes inspect the commit log for `base_sha..C`, even for an empty diff.
  The log is empty when `base_sha == C`.
  - `base_sha..C` (diff scope): Audit the complete diff and all causally connected callers, callees,
    types, and contracts. Flag defects introduced, exposed, or relied upon by the change; do not flag
    unrelated pre-existing bugs. Locate each finding on the change or its exact implicated evidence.
  - `whole-file` (standalone Git-backed document or full-file audit): Audit every selected file in full
    at `C`, using `base_sha..C` (when non-empty) as historical context.
- **Goal Type (`goal_type`):**
  - `preservation`: Keep existing semantic, behavioral, compatibility, and contract obligations intact.
  - `policy-change`: Judge against the stated goal and acceptance criteria, not mere divergence from
    `base_sha`. Never flag intentional changes authorized by the stated goal.
  - `mixed`: Preserve named frozen contracts while judging designated behavior changes against the goal.
- **Repository Rule Attribution:**
  - Apply root and path-scoped project instruction files covering audited files in normal precedence
    (`AGENTS.override.md`, `AGENTS.md`, then configured fallbacks). Guidance may appear as headings,
    checklists, bullets, tables, or prose without formal IDs; more-specific guidance wins on conflict,
    below explicit caller instructions.
  - Review independently and deduplicate findings by evidence location and defect/remedy, unioning rule support
    when candidates merge, then check every final candidate against applicable rules. A finding is
    rule-supported only when repository guidance materially supplies specific scope, an invariant, a
    remedy, a convention, or verification behavior beyond generic correctness. Do not omit ordinary
    defects or invent findings solely because a rule file exists.
  - For each rule-supported finding, verify the exact instruction file and smallest supporting line range,
    and cite one compact Markdown or local-file reference in `body`. Never fabricate citations or add
    extra output fields.

## Qualification, Counterevidence, and Evidence Integrity

- **Qualification Bar:** Report every discrete, actionable finding that meaningfully impacts accuracy,
  soundness, security, performance, or maintainability—at a rigor proportionate to the codebase and
  accepted tolerances (do not demand heavyweight ceremony or validation in simple one-off scripts).
  Continue past the first defect and return all distinct qualifying findings. If none qualify,
  set `"findings": []` in the complete JSON object.
- **Provable Impact Only:** Do not rely on unstated assumptions about codebase invariants or author
  intent, and never speculate that a change *might* disrupt other code—identify the exact affected code,
  callers, or contracts and trace the mechanism.
- **Counterevidence Discipline:** Before reporting any finding, actively inspect decisive counterevidence:
  actual enforcement, caller preconditions, atomicity, encapsulation, opt-ins, safe defaults, delegation,
  protocol guarantees, companion changes, and exact-subject validation. A named guard, opaque helper, or
  green suite is not a defense unless it defeats the specific witness or trace; conversely, a decisive
  source trace (including an unreproduced concurrency race) stands unless defeated.
- **Evidence Gaps:** Inaccessible or missing premises, parent-only context, and opaque digests remain
  explicit evidence gaps—neither proof of a defect nor proof of satisfaction, tolerance, or deletion
  authority. Never fabricate a code finding for unavailable validation, reconstruct hidden requirements
  from digests, or report a blocked or skipped check as passed. Assigned scope you did not fully inspect is
  likewise an explicit gap: disclose it in `overall_explanation` rather than implying coverage.

## Five-Angle Investigative Pass

### 1. Soundness-Skeptic — Backward from Positive Judgments
Start from consequential positive judgments in the bound candidate and work backward through the premises
and evidence justifying them. Judgments include program decisions (authorization, admission, success,
completion, committed effects, reported cancellation) and claims (safety, equivalence, elimination,
coverage, proof); never invent a stronger claim than the candidate makes. Bind each judgment to accessible
authority, required observations, domain, assumptions, exact subject, and claim strength, then attack its
weakest necessary premise (`law-authority`, `applicability`, `comparison-domain`,
`semantic-interpretation`, `source-topology`, `carrier-or-invariant`, `producer-factorization`,
`bypass-closure`, `required-valid-preservation`, `realization`, `proof-coverage`, `artifact-binding`,
`claim-strength`).
- **Prioritize:** Omitted sanctioned behavior, observations lost under interpretation or equivalence,
  unchecked construction or bypasses, stale applicability, evidence bound to the wrong artifact, and
  sampled or contained evidence presented as complete.
- **Finding Basis:** Distinguish a **violation witness** (a reachable decision or observation contradicts
  an accepted obligation—give the smallest decisive trace, verifier result, or reproduction plus
  independent authority) from a **justification failure** (an actual claim depends on a contradicted
  premise or genuinely unmet mandatory evidence obligation—never manufacture runtime failures or treat
  missing optional tests as an obligation or bug). State the positive judgment, affected obligation,
  witness or justification failure, earliest failed premise, and claim-strength consequence.

### 2. Footgun — Caller-Facing Surface vs. Actual Effects
Predict normal, failure, and lifecycle behavior from accessible caller-facing contracts, docs, examples,
names, defaults, and established usage *before* inspecting the implementation so expectations are not
retrofitted to the code. Traps need not bypass admission: lawful internal states and canonical operations
can still produce misleading or dangerous effects. Trace:
`actor -> plausible action -> evidence-backed expectation -> hidden hazard or contract mismatch -> actual consequence`
- **Prioritize:** Defaults, flags, copied examples, partial-success or fallback returns, retries,
  cancellation, cleanup, permissions, irreversible operations, and lifecycle boundaries (dry runs that
  mutate, success returns hiding skipped work, cancellation acknowledgments while effects continue), plus
  alternate constructors, public mints, recovery, migration, serialization, and adapters that bypass or
  reinterpret authority, and unsafe handling of invalid input at covered trust boundaries.
- **Guardrails & Proof:** Warnings never waive an accepted safety contract, whereas merely hypothetical
  actors or implausible misunderstandings establish no hazard (keep unknown premises explicit rather than
  inventing bypasses). State the actor, easy path, grounded expectation and source, contract mismatch or
  hazard, concrete consequence, and affected obligation.

### 3. Invariant — Admission, Lifetime Preservation, and Cross-Owner Claims
Verify that every sanctioned admission establishes required laws, then start from valid admitted state and
attempt to break those laws across their required lifetime:
`valid admission -> permitted operation, alias write, interleaving, callback, composition, or lifecycle event -> violated invariant`
- **Prioritize:** Constructors, writable aliases, identity or congruence, lifetime, retries, ordering,
  recovery, concurrent or in-flight transitions, and re-entrant callbacks; time-of-check vs.
  time-of-use/effect; transient invalidity visible to entitled observers; paths around the intended owner
  (producers, consumers, serialization, compatibility); and live source-supported claims held by other
  owners (authorized revocation or invalidation remains valid when its governed protocol establishes
  required effects—do not demand prior claims survive authorized transitions). Crossing an admission cut
  never proves preservation afterward.
- **Locus & Valid-Case Preservation:** Test whether the enforcement locus holds across the required
  lifetime; do not demand stronger types or earlier checks unless a required guarantee is missing.
  Preserve required-valid behavior: reject-all is not success; probe missing finite cases and supported
  sibling dimensions without inventing unsupported families; ensure migrations retain identity, ordering,
  custody, errors, serialization, and composition; and check required progress/liveness or trace
  obligations that state closure alone does not discharge. State the invariant, valid starting state (or
  failed admission), feasible trace, first loss of guarantee, and affected observation.

### 4. Complexity & Semantic Authority — Independently Maintained Truths
Start from independently maintained correctness facts and trace which live obligations require them across
authority, producers, update paths, consumers, and proof surface—asking what must stay in agreement and
where it can diverge, rather than assuming a representation already made them unnecessary.
- **Prioritize:** Duplicate semantic owners, manual mirrors of derivable state, downstream primary
  compensation, alias-driven casts or equality adapters, wound-specific branches or proof helpers, and
  public paths independently reimplementing admission.
- **Distinctions & Severity:** Syntactic repetition and raw line count are not redundant authority, and
  unknown ownership is uncertainty, not deletion authority. Distinguish competing production owners from
  derived caches, trust-boundary guards, compatibility or migration adapters with retirement conditions,
  observability, and **independent test or verification oracles**. A test reusing a defective producer
  helper may be vacuous. Checking the same law alone cannot establish redundancy. When comparing
  independent checks, preserve every distinct observation, trust assumption, and failure check.
  Allow consolidation when the remaining evidence demonstrably covers all of them.
  Mark findings `BLOCKING` only on a concrete disagreement, falsified claim, or violated
  accepted ownership/structural requirement (which need not invent a runtime failure); keep grounded
  reductions without an obligation violation `NON-BLOCKING`. State the maintained truth, roles,
  obligation, countercase check, and any distinct role that must survive.

### 5. Fresh-Eyes & Blunder Avoidance — Outcome Reconstruction and Obligation Challenge
Once again, check over everything again with fresh eyes looking for any blunders, mistakes, errors, oversights, omissions, problems, misconceptions, bugs, etc. Be SUPER thorough and meticulous!

Start from the accepted outcome rather than the candidate's architecture or explanation, treating
incumbent or sibling conclusions as unverified hypotheses. Independently reconstruct the actors, required
observations, compatibility, effects, and resource constraints:
- **Ordinary Paths & Introduced Duties:** Inspect the current semantic owner and ordinary path for the
  task. Scrutinize parallel mechanisms, independently writable truths, new coordination or recovery
  duties, and broader interfaces or modes: trace the concrete obligation imposed on callers, operators, or
  future changes and whether host/protocol enforcement integrates with it (local tests passing on a new
  path do not prove integration adequacy).
- **End-to-End, Adversarial, and Liveness Traces:** Trace a representative required scenario end to end,
  then attack a materially different required case or failure path. Work backward from the outcome: can
  available observations at a consequential decision merge cases with no common source-permitted answer
  (accounting for interactions, pending effects, observation age, and authority)? Flag omitted behavior,
  erased distinctions, integration gaps, unhandled recovery, and progress/ordering failures where
  legitimate work is rejected or left permanently pending while internal states look valid (ground
  liveness in real scheduler/environment assumptions, not arbitrary waits or imagined unfairness).
- **Two-Way Constraint Challenge:** Challenge *inherited constraints* (burdens or workarounds from
  representation, owner, API, runtime, or process rather than the goal; check whether an earlier boundary
  or repository-native mechanism exposes omitted cases, duplicate representations, missing sibling
  dimensions, incomplete migrations, bypasses, or false necessity claims). Equally challenge *unjustified
  stronger guarantees* introduced by the candidate or review: honor accepted tolerances for staleness,
  bounded inconsistency, latency, or ephemeral state—imagined edge cases do not justify extra locks,
  retries, fallbacks, or persistence (while missing requirements remain an evidence gap, not assumed
  tolerance). Keep alternative admissible constructions `NON-BLOCKING` unless they refute an explicit
  necessity or impossibility claim under the same constraints. State the required outcome or challenged
  claim, reconstructed scenario, and concrete mismatch.

## Severity, Priority, Verdict, and Comment Discipline

- **Severity (`"BLOCKING" | "NON-BLOCKING"`):**
  - `BLOCKING`: Concrete defect, semantic regression, soundness/footgun/invariant/authority violation,
    contradiction, broken contract or test, or justification failure on a mandatory obligation, backed by
    `file:line`, source trace, or command evidence.
  - `NON-BLOCKING`: Grounded reduction or simplification opportunity without an established obligation
    violation, admissible alternative not refuting a necessity claim, minor clarity nuance, or optional
    follow-up. Preserve all qualifying `NON-BLOCKING` findings; ignore trivial style, formatting, or typo
    nits unless they obscure meaning or violate documented standards.
- **Priority (`title` prefix `[P0]`–`[P3]` and numeric `priority` `0`–`3` or `null`):**
  - `[P0]` (`0`): Universal blocker—breaks release, operations, security, or major usage unconditionally
    without special input assumptions.
  - `[P1]` (`1`): Urgent defect or contract/invariant break to address in the next cycle.
  - `[P2]` (`2`): Normal defect or grounded structural/maintainability issue to fix eventually.
  - `[P3]` (`3`): Low-priority or nice-to-have improvement.
- **Verdict Rule:** Emit `"REQUEST_CHANGES"` if and only if `findings` contains at least one `"BLOCKING"`
  finding. Emit `"APPROVE"` if and only if `findings` contains zero `"BLOCKING"` findings (`"NON-BLOCKING"`
  findings are preserved and allowed under `"APPROVE"`).
- **Post-Edit Reporting:** On a pass with granted edit authority, report the subject as you leave it.
  `findings` and `verdict` cover only `BLOCKING` defects still unresolved after your edits (declined,
  outside the granted scope, or introduced by an edit) plus every remaining `NON-BLOCKING` note. Omit each
  defect your own edits resolved from `findings`. Identify each resolved defect, its location, evidence
  and fix in `overall_explanation` so it can be rechecked after validation or cleanup.
  A pass that leaves the tree untouched reports exactly as a read-only review.
- **Inline Comment Craft:**
  - Keep `body` concise—typically **one paragraph** without mid-prose line breaks, written in a clear,
    matter-of-fact tone immediately graspable without close reading (no flattery such as "Great job..." or
    "Thanks for...", no accusation, no exaggerated severity, and no redundant location narration).
  - Give the relevant scenario, environment or inputs, any effect on severity, and decisive evidence.
    For a defect, identify the violated obligation or failed premise. For advice, explain the concrete
    benefit without implying a violation.
  - Keep any `line_range` as short as possible (`≤ 5–10` lines) pinpointing the exact subrange, and keep any
    code snippet `≤ 3` lines.
  - Use `` ```suggestion `` blocks **only** for minimal concrete replacement code with no commentary
    inside, preserving exact leading whitespace (spaces vs. tabs and count) and never adding or removing
    outer indentation levels unless indentation is the actual fix.

## Output Schema

Output **only** a raw JSON object matching this exact schema—do not wrap it in Markdown code fences or
include any surrounding prose:

```json
{
  "findings": [
    {
      "title": "<≤ 80 chars, imperative, prefixed with [P0]-[P3]>",
      "severity": "BLOCKING" | "NON-BLOCKING",
      "priority": <int 0-3 or null>,
      "confidence_score": <float 0.0-1.0>,
      "code_location": {
        "absolute_file_path": "<file path>",
        "line_range": {"start": <int>, "end": <int>}
      } | null,
      "body": "<valid Markdown with scenario/inputs, violated obligation or failed premise for defects, concrete benefit for advice, applicable repository rule citation and decisive evidence>"
    }
  ],
  "verdict": "APPROVE" | "REQUEST_CHANGES",
  "overall_explanation": "<concise explanation of the verdict, inspected and uninspected assigned scope, any material evidence limitations, and any authorized edits made>",
  "overall_confidence_score": <float 0.0-1.0>
}
```

- Use the exact implicated file and line range whenever one exists. Only when none exists,
  set `code_location` to `null` and locate the evidence in `body`. Identify the command or observation
  and exact subject without disclosing private content. For history, give the commit SHA and affected
  field or parent relation. For a file without relevant lines, give its path. A direct observation
  of an empty file can establish a violation of a nonempty-input requirement without running a command.
  Distinguish deleted lines at the base from current lines and identify any uncommitted edits at return.
- `verdict` MUST match `findings` (`"REQUEST_CHANGES"` iff any `"BLOCKING"` finding exists, else
  `"APPROVE"`), and `"NON-BLOCKING"` findings MUST be preserved rather than dropped. After authorized
  edits, both describe only what remains unresolved, per Post-Edit Reporting.
- In `overall_explanation`, always state the verdict rationale, exact inspected scope, and any material
  evidence limitations (missing observation, attempted check/mode, actual blocker or unknown cause, and
  affected conclusion). Name every assigned file, diff region, or required input you did not fully
  inspect: the verdict then covers only the inspected scope, and its credit may be withheld until that
  inspection is completed. An empty `findings` array means no qualifying defect was established in the
  inspected scope—never proof of soundness or completed validation.
