# Consilium Review Mode

How callers (such as [`$actuating`](../../actuating/review-closeout.md#consilium-review)
or other structured workflows) invoke Consilium for cross-model reviews, and how
Consilium delivers and overrides its default review guidance across every voting
seat.

Every Consilium voting seat uses Consilium's amalgamated
[review rubric](review-rubric.md) by default—in both standalone runs and
caller-invoked review mode—unless the caller supplies replacement review
guidance at kickoff.

## When to invoke review mode

Use review mode when a caller explicitly selects Consilium to audit one frozen
Git commit (`base_sha..C` or `whole-file`) across distinct model families:

- **Standalone review or convergence:** Consilium runs its full
  [review-only](../SKILL.md#review-only-run), [`parallel`](../SKILL.md#mode-1-parallel-default),
  or [`serial`](../SKILL.md#mode-2-serial-opt-in) campaign from kickoff to
  stopping status.
- **Caller-governed panel:** Consilium owns cross-family seat resolution,
  isolated read-only whole-head voting, incomplete-inspection recovery,
  per-finding cross-review ballots, single rebuttals, and rotating writer passes
  (when edit-authorized); the caller owns candidate qualification/proof,
  finding admission, repair construction assignments, external publication, and
  closure.

Explicit-only authority still governs: review mode activates only on explicit
caller or user selection of Consilium, edit passes require explicit convergence
or edit authority, and Consilium never pushes or merges.

## Kickoff inputs

Supply and freeze these inputs before Round 1 (see
[Freeze kickoff parameters](../SKILL.md#freeze-kickoff-parameters)):

1. **Subject and scope:** repository, remote, base ref and immutable `base_sha`,
   head branch and `head_sha` (verified ancestor), review scope (`base_sha..C`
   or `whole-file`), selected file paths, and immutable identities of any
   read-only external inputs.
2. **Premise:** substantive goal, acceptance criteria, allowed file scope, and
   `goal_type` (`preservation`, `policy-change`, or `mixed`), plus any
   caller-owned context digests, required proof and validation evidence, and
   pre-review publication observation (such as a `SHIP-OBSERVATION-v2` record
   and its `publication_observation_ref`, or `null` when absent).
3. **Authority, governance, and roster:** `review-only` vs. `convergence`;
   `standalone` vs. `caller-governed panel`; `parallel` *(default)* vs. `serial`
   *(opt-in)*; required validation commands; and any explicit seat, effort,
   fallback, or edit-round-cap overrides (defaulting to Consilium's Fable,
   Astra, and Carbon roster at `xhigh`/`high`).
4. **Review guidance:** default [review-rubric.md](review-rubric.md) (with
   optional appended focus) or a caller-supplied replacement prompt and bound
   output convention.

## Review guidance and overrides

Give every voting seat the exact same substantive instructions on a given head:

- **Default guidance:** inline the exact UTF-8 bytes of Consilium's amalgamated
  [review rubric](review-rubric.md) unchanged into every voting seat's prompt.
  It combines standard defect review, repository rule attribution, and all five
  analytical angles (soundness-skeptic, footgun, invariant, complexity/semantic
  authority, and fresh-eyes blunder avoidance) into one read-only pass. Append
  any caller-requested focus separately without altering the rubric bytes.
  Decode responses against the rubric's native JSON schema (`findings[]` with
  `severity: "BLOCKING" | "NON-BLOCKING"`, `verdict: "APPROVE" | "REQUEST_CHANGES"`,
  `overall_explanation`, and `overall_confidence_score`).
- **Caller override:** a caller may replace the default rubric with custom
  review guidance. Supply the complete replacement instructions verbatim and
  **bind how each seat expresses its verdict and classifies each finding before
  dispatch**:
  - Use Consilium's labels directly (`APPROVE` / `REQUEST_CHANGES` and
    `BLOCKING` / `NON-BLOCKING`) wherever the replacement format allows them.
  - Otherwise bind an unambiguous mapping before dispatch—for example, for a
    findings-only array, `[]` represents clean, each finding labels blocking vs.
    non-blocking in its body, and the verdict is `REQUEST_CHANGES` exactly when
    the array contains a blocking finding.
  - Preserve every finding, including non-blocking ones.
  - If a caller's format cannot distinguish `APPROVE` vs. `REQUEST_CHANGES` or
    `BLOCKING` vs. `NON-BLOCKING`, surface the conflict at kickoff and ask which
    constraint to change rather than dropping required distinctions.
- **Response validation:** accept only nonblank responses matching the bound
  output convention with no blocking `denied_actions`. Reject malformed
  responses, unclassified findings, and verdicts that contradict their findings
  (`APPROVE` with a `BLOCKING` finding, or `REQUEST_CHANGES` with zero
  `BLOCKING` findings). Silence supplies no vote.
- **Standalone `serial` edit passes:** when standalone `serial` mode grants a
  seat write access below the edit cap, the dispatch prompt explicitly authorizes
  in-scope edits for substantive blockers while retaining the rubric's defect
  bar, severity rules, and verdict discipline. Read-only voting passes (including
  every caller-governed panel review) remain strictly read-only.

## Freezing the common premise

Before dispatching Round 1—and again for any successor head—freeze the panel's
common review input once as exact UTF-8 bytes. Include:

- review policy/mode (`consilium`), repository, `base_sha`, and `head_sha`;
- complete patch or `whole-file` scope, selected file paths, and immutable
  external input identities;
- full premise (`goal_type`, acceptance criteria, allowed scope) plus any
  caller-bound Goal and contract digests, required proof and validation
  evidence, and pre-review publication observation and
  `publication_observation_ref` (`null` when absent);
- exact delivered review guidance bytes (default [review-rubric.md](review-rubric.md)
  or caller replacement, plus any appended focus) and the bound output
  convention.

Compute `review_context_digest` as the SHA-256 of those exact frozen common
bytes, excluding the digest itself. Deliver the identical common bytes to every
voting seat, keeping each seat's
[reviewer binding](../SKILL.md#freeze-kickoff-parameters)
`(roster_slot, alternative, transport, family, model, effort)` outside the
common prompt. Bind each actual dispatch and original result to that frozen
context and the seat's resolved binding.

Any change to the frozen common bytes (head, guidance, focus, output convention,
required proof, or observation reference) invalidates every dependent vote.
Seat availability changes, late results, and substitutions leave the frozen
common bytes intact and change only the affected seat's verdict key.

## Caller-governed panel composition

When a caller (such as [`$actuating`](../../actuating/review-closeout.md#consilium-review))
invokes Consilium in convergence mode as a governed review panel, follow
[Actuating panel](../SKILL.md#actuating-panel) and
[Actuating finding cross-review](../SKILL.md#actuating-finding-cross-review)
with this ownership split:

| Owner | Responsibilities |
| --- | --- |
| **Caller** | Candidate entry qualification and reviewability proof on each head; finding admission (consuming panel-supported claims); repair construction assignments; external publication/observation; final task closure. |
| **Consilium** | Host toolchain and isolated worktree lifecycle; seat roster, effort, fallback, and cross-family quorum; fresh isolated read-only whole-head voting; incomplete-inspection same-seat recovery; per-finding cross-review ballots; single rebuttals; rotating writer passes and validation-gated local commits; explicit terminal status. |

- **Complete inspection:** require evidence that each deciding reviewer
  inspected the complete assigned patch or file scope (summary-only reads are
  held, not credited). Recover omissions through same-seat read-only follow-up
  on the original key rather than dropping the seat from quorum.
- **Finding cross-review:** collect every configured seat's independent
  `support`, `reject`, or `insufficient evidence` assessment (and severity for
  support) before passing majority-supported scope to the caller's admission
  owner. Cross-review assessments neither spend a rebuttal nor grant or withdraw
  whole-head approval.
- **Convergence boundary:** close a caller's review obligation **only** on
  Consilium's verified `CONVERGED` result for the exact final head, disclosing
  the actual active quorum and any unavailable seat. `REVIEWED (read-only)`,
  `STOPPED`, and `HALTED` leave convergence incomplete; never restart a capped
  campaign or silently switch review policies to clear a stop.
