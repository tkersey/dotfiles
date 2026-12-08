# Consilium Review Mode

How a caller invokes Consilium for cross-model review, and how Consilium
delivers and overrides its default review guidance across every voting seat.
Any caller may run standalone review mode. Consilium's only checked-in
caller-governed panel is bound to
[Actuating closeout](../../actuating/review-closeout.md#consilium-review).

Every Consilium voting seat uses Consilium's amalgamated
[review rubric](review-rubric.md) by default—in both standalone runs and
caller-invoked review mode—unless the caller supplies replacement review
guidance at kickoff.

## When to invoke review mode

Use review mode when a caller explicitly selects Consilium to audit one frozen
Git commit (`base_sha..C` or `whole-file`) across distinct model families:

- **Standalone review or convergence (any caller):** Consilium runs its full
  [review-only](../SKILL.md#review-only-run), [`parallel`](../SKILL.md#mode-1-parallel-default),
  or [`serial`](../SKILL.md#mode-2-serial-opt-in) campaign from kickoff to
  stopping status. It uses the default rubric (or a caller override), the
  [frozen common premise](#freezing-the-common-premise), response validation,
  and the [complete-inspection hold](#complete-inspection), and it depends on
  no Actuating proof, admission, or assignment rule. Its result is
  cross-family evidence for the caller; under the
  [credit boundary](../SKILL.md#invocation-and-authority) it discharges no
  other workflow's review obligation.
- **Caller-governed panel (currently Actuating closeout only):** Consilium
  owns cross-family seat resolution, isolated read-only whole-head voting,
  incomplete-inspection recovery, per-finding cross-review ballots, single
  rebuttals, and rotating writer passes (when edit-authorized). Actuating owns
  review-entry proof, Review Fold finding admission, construction assignments,
  Ship publication, and closure. These panel rules are
  [bound to Actuating closeout](#caller-governed-panel-composition); no other
  caller inherits them.

Explicit-only authority still governs: review mode activates only on explicit
caller or user selection of Consilium, edit passes require explicit convergence
or edit authority, and Consilium never pushes or merges.

## Kickoff inputs

Supply and freeze these inputs before Round 1 (see
[Freeze kickoff parameters](../SKILL.md#freeze-kickoff-parameters)):

1. **Subject and scope:** repository, remote, base ref and immutable `base_sha`,
   head branch and initial `head_sha` (with `base_sha` verified as its
   ancestor by `git merge-base --is-ancestor <base_sha> <head_sha>`), review
   scope (`base_sha..C` or `whole-file`), selected file paths, and immutable
   identities of any read-only external inputs.
2. **Premise:** substantive goal, acceptance criteria, allowed file scope, and
   `goal_type` (`preservation`, `policy-change`, or `mixed`), plus any
   caller-owned context digests, required proof and validation evidence, and
   pre-review publication observation (such as a `SHIP-OBSERVATION-v2` record
   and its `publication_observation_ref`, or `null` when absent).
3. **Authority, governance, and roster:** `review-only` vs. `convergence`;
   `standalone` vs. `caller-governed panel` (Actuating closeout only);
   `parallel` *(default)* vs. `serial` *(opt-in)*; required validation
   commands; and any explicit seat, effort, fallback, or edit-round-cap
   overrides (defaulting to Consilium's Fable, Astra, and Carbon roster at
   `xhigh`/`high`).
4. **Review guidance:** default [review-rubric.md](review-rubric.md) (with
   optional appended focus) or a caller-supplied replacement prompt and bound
   output convention.

## Review guidance and overrides

Give every voting seat the exact same substantive instructions on a given head:

- **Default guidance:** inline the exact UTF-8 bytes of Consilium's amalgamated
  [review rubric](review-rubric.md) unchanged into every voting seat's prompt.
  It combines standard defect review, repository rule attribution, and all five
  analytical angles (soundness-skeptic, footgun, invariant, complexity/semantic
  authority, and fresh-eyes blunder avoidance) into one pass that is read-only
  unless its dispatch explicitly grants edit authority (see standalone edit
  passes below). Append any caller-requested focus separately without altering
  the rubric bytes.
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
- **Standalone edit passes:** the rubric keeps a pass read-only unless its
  dispatch explicitly grants in-scope edit authority. Among voting passes,
  only a standalone convergence run gives that grant, and only to a pass
  holding verified write access below the edit cap: a
  [`serial`](../SKILL.md#mode-2-serial-opt-in) seat pass or the
  [`parallel`](../SKILL.md#mode-1-parallel-default) writer pass. (A
  caller-governed panel's writer is not a voting pass and follows its own
  assignment.) State the grant and its allowed file scope in that seat's
  dispatch, outside the frozen common bytes and without altering the rubric
  bytes, so it changes no verdict key. The seat keeps the rubric's defect bar,
  severity rules, and verdict discipline, and edits only for substantive
  blockers. After editing, its `findings[]` and `verdict` report only the
  blockers still unresolved, plus any remaining `NON-BLOCKING` notes. The
  [commit path](../SKILL.md#shared-loop-rules) reads that report to credit or
  withhold the author's approval on `C+1`, and the declined-edit rule counts
  only blockers the seat left unresolved. Every other voting pass carries no
  edit grant and stays strictly read-only: review-only runs, `parallel` review
  rounds, read-only `serial` collection, inspection follow-ups, rebuttals, and
  every caller-governed panel review.

## Freezing the common premise

Before dispatching Round 1—and again for any successor head—freeze the run's
common review input once as exact UTF-8 bytes, in standalone and
caller-governed runs alike. Include:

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
required proof, or observation reference) changes every seat's verdict key and
invalidates every dependent vote. Each seat may review afresh on its new key
and use one rebuttal if its mode permits.

While the frozen common bytes remain unchanged, only a seat substitution changes
a verdict key, and only for the substituted seat. The replacement votes on its own
[reviewer binding](../SKILL.md#freeze-kickoff-parameters) and can use only its
own matching review, recovery evidence, and rebuttal history. Seat
availability changes, retries and fresh sessions of the same assignment, late
results, and eligible rejoins leave both the frozen common bytes and every
seat's verdict key intact, so prior votes, recovery evidence, and the
one-rebuttal limit survive.

## Complete inspection

Never credit a vote whose reviewer did not inspect the complete assigned patch
or file scope: a summary-only or partial read is held, not credited. Under the
default rubric a seat discloses unread scope and evidence limitations in
`overall_explanation` and still returns `APPROVE` when it established no
`BLOCKING` defect, so the orchestrator decides credit from that disclosure and
the session evidence, never from the verdict label alone. This applies to
every mode, not only to caller-governed panels:

- **Standalone runs (review-only, `parallel`, and `serial`):** under the
  [shared loop rules](../SKILL.md#shared-loop-rules), hold either `APPROVE` or
  `REQUEST_CHANGES` when `overall_explanation` or session evidence shows incomplete inspection.
  Preserve its findings. A held vote earns no `approved_on_head` credit and prevents
  `REVIEWED (read-only)` and `CONVERGED`. Complete recovery before finishing review-only,
  tallying approval, or sending a `parallel` rebuttal or crediting its reply. A verified blocker on
  `C` can still advance a run with edit authority to repair for `C+1`.
- **Actuating panel:** apply its
  [panel recovery rule](../SKILL.md#actuating-panel), which holds any vote
  while required inspection evidence is missing.

While `C` remains under review, the same seat covers the omission
through a read-only follow-up on its original verdict key and reassesses its whole verdict.
If required inspection is still incomplete after recovery, stop as `HALTED (blocked)`.
Incomplete inspection alone never removes a seat from quorum.

If a standalone edit pass commits `C+1`, skip the follow-up on superseded `C`.
Review a held author as a normal pending seat on `C+1`, without author-implied approval.

## Caller-governed panel composition

Consilium's checked-in governed-panel rules are bound to one caller: an
explicitly selected
[Actuating closeout with Consilium](../../actuating/review-closeout.md#consilium-review).
[Actuating panel](../SKILL.md#actuating-panel),
[Actuating finding cross-review](../SKILL.md#actuating-finding-cross-review),
and the [credit boundary](../SKILL.md#invocation-and-authority) name
Actuating's review-entry proof, Review Fold admission, construction
assignments, and closeout credit directly. In convergence mode that panel
uses this ownership split:

| Owner | Responsibilities |
| --- | --- |
| **Actuating** | Review-entry proof and applicable re-injection on each head; Review Fold finding admission (consuming panel-supported claims); construction assignments for repair; Ship publication and observation; final closure. |
| **Consilium** | Host toolchain and isolated worktree lifecycle; seat roster, effort, fallback, and cross-family quorum; fresh isolated read-only whole-head voting; incomplete-inspection same-seat recovery; per-finding cross-review ballots; single rebuttals; rotating writer passes and validation-gated local commits; explicit terminal status. |

- **Finding cross-review:** collect every configured seat's independent
  `support`, `reject`, or `insufficient evidence` assessment (and severity for
  support) before passing majority-supported scope to Review Fold for
  admission. Cross-review assessments neither spend a rebuttal nor grant or
  withdraw whole-head approval.
- **Convergence boundary:** Actuating closes its review obligation **only** on
  Consilium's verified `CONVERGED` result for the exact final head, disclosing
  the actual active quorum and any unavailable seat. `REVIEWED (read-only)`,
  `STOPPED`, and `HALTED` leave convergence incomplete; never restart a capped
  campaign or silently switch review policies to clear a stop.

Any other caller that needs a governed panel must first have its own panel,
finding-admission, and credit contract explicitly bound in Consilium. It never
inherits the Actuating-specific rules above. Until then it uses standalone
review mode, whose result discharges no review obligation of that caller.
