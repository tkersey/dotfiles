# Consilium Review Mode

How a caller invokes Consilium for cross-model review, and how Consilium
delivers and overrides its default review guidance on whole-head voting passes.
Any caller may run standalone review mode when the user explicitly selects
Consilium (never as an implicit default hard-wired by another workflow or
skill). Consilium's only checked-in caller-governed panel is bound to
[Actuating closeout](../../actuating/review-closeout.md#consilium-review).

A **whole-head voting pass** is an initial review, inspection follow-up,
rebuttal, or standalone edit-capable voting pass. Every whole-head voting pass
uses Consilium's amalgamated [review rubric](review-rubric.md) by default—in
both standalone runs and caller-invoked review mode—unless the caller supplies
replacement review guidance at kickoff. **Non-verdict assignments** sent to
voting seats—[finding cross-review](../SKILL.md#actuating-finding-cross-review)
ballots and [Actuating panel](../SKILL.md#actuating-panel) writer passes—still
receive the frozen subject and premise (`base_sha`, `C`, `goal_type`,
acceptance criteria, frozen contracts under `mixed`, and allowed file scope), so
a fresh isolated cross-reviewer can judge Goal-entailed blocking severity and
tell a `policy-change` from a `preservation` or `mixed` regression, but use
their own assignment-specific instructions and response formats instead of the
whole-head rubric and output convention. The sections below rely on both terms
as defined here.

## When to invoke review mode

Use review mode only when the user explicitly selects Consilium—directly or via
an explicitly user-selected caller option (such as Actuating's
`with consilium`)—to audit one frozen Git commit (`base_sha..C` or `whole-file`)
across distinct model families:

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
  rebuttals, and rotating writer passes (when edit-authorized). Actuating drives
  closeout coordination—owning review-entry proof, construction assignments, and
  closure while obtaining [Review Fold](../../review-fold/SKILL.md) finding
  admission and [Ship](../../ship/SKILL.md) publication/observation so Review
  Fold's admission authority and Ship's publication/observation authority remain
  intact. These panel rules are
  [bound to Actuating closeout](#caller-governed-panel-composition); no other
  caller inherits them.

Explicit-only authority still governs: review mode activates only on explicit
user selection of Consilium (directly or through an explicitly user-selected
caller option, never an implicit default hard-wired by another workflow or
skill), edit passes require explicit convergence or edit authority, and
Consilium never pushes or merges.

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
   commands; and any explicit seat, effort, or fallback overrides (defaulting to
   Consilium's Fable, Astra, and Carbon roster at `xhigh`/`high`). Convergence
   has no fixed edit-round cap; it runs until every active seat approves the
   same validated head with no open blocking findings (`CONVERGED`), the seats
   reach no agreement on findings (`STOPPED (oscillation / policy-split)`), or
   a concrete blocker stops the run (`HALTED`).
4. **Review guidance:** default [review-rubric.md](review-rubric.md) (with
   optional appended focus) or a caller-supplied replacement prompt and bound
   whole-head output convention for whole-head voting passes.

## Review guidance and overrides

On [whole-head voting passes](#consilium-review-mode), give every voting seat
the exact same substantive review instructions on a given head; non-verdict
assignments keep their own:

- **Default guidance:** inline the exact UTF-8 bytes of Consilium's amalgamated
  [review rubric](review-rubric.md) unchanged into every whole-head voting pass
  prompt. It combines standard defect review, repository rule attribution, and
  all five analytical angles (soundness-skeptic, footgun, invariant,
  complexity/semantic authority, and fresh-eyes blunder avoidance) into one pass
  that is read-only unless its dispatch explicitly grants edit authority (see
  standalone edit passes below). Append any caller-requested focus separately
  without altering the rubric bytes. Decode whole-head voting responses against
  the rubric's native JSON schema (`findings[]` with
  `severity: "BLOCKING" | "NON-BLOCKING"`, `verdict: "APPROVE" | "REQUEST_CHANGES"`,
  `overall_explanation`, and `overall_confidence_score`).
- **Caller override:** a caller may replace the default rubric with custom
  review guidance. Supply the complete replacement instructions verbatim for
  whole-head voting passes and **bind how each seat expresses its verdict and
  classifies each finding before dispatch**:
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
- **Response validation:** on whole-head voting passes, accept only nonblank
  responses matching the bound whole-head output convention with no blocking
  `denied_actions`. Reject malformed responses, unclassified findings, and
  verdicts that contradict their findings (`APPROVE` with a `BLOCKING` finding,
  or `REQUEST_CHANGES` with zero `BLOCKING` findings). Silence supplies no vote.
  Non-verdict assignments validate against their own bound assignment formats.
- **Standalone edit passes:** the rubric keeps a pass read-only unless its
  dispatch explicitly grants in-scope edit authority. Among voting passes,
  only a standalone convergence run gives that grant, and only to a pass
  holding verified write access: a
  [`serial`](../SKILL.md#mode-2-serial-opt-in) seat pass or the
  [`parallel`](../SKILL.md#mode-1-parallel-default) writer pass. (A
  caller-governed panel's writer is not a voting pass and follows its own
  assignment.) State the grant and its allowed file scope in that seat's
  dispatch, outside the frozen common bytes and without altering the rubric
  bytes, so it changes no verdict key; when a caller override replaces the
  default rubric, include post-edit reporting in the replacement or the
  edit-grant addendum as well. The seat keeps the rubric's defect bar,
  severity rules, and verdict discipline, and edits only for substantive
  blockers. After editing, its `findings[]` and `verdict` report only the
  blockers still unresolved, plus any remaining `NON-BLOCKING` notes. The
  [commit path](../SKILL.md#shared-loop-rules) binds the report to the exact
  tree at return, before scope cleanup, validation, or repair. If validation
  or a repair modifies files, including generated artifacts, reapply step 1's
  scope, clean-tree, and oscillation checks before step 3. On `C+1`, credit
  author-implied approval only if the author reports zero remaining blockers,
  no inspection hold applies, and the committed tree matches the tree covered
  by the author's report. Otherwise start with no approvals and keep the author
  pending for review on `C+1`.
  Record `REQUEST_CHANGES` on `C+1` for open blockers only if the report is
  unheld and covers the committed tree. If cleanup or validation changes the
  reported tree and the remaining in-scope diff passes the commit checks,
  commit `C+1` with the author pending. If step 1 discarded every edit, no
  in-scope diff remains: the commit path commits nothing, and the pass is a
  no-change return on clean `C`, never a `C+1`. That
  return credits no approval. Drop findings confined to discarded edits and
  retain only findings that apply to clean `C`. For blockers still open there,
  the declined-edit rule and [writer assignments](../SKILL.md#writer-assignments)
  select the next repair or stop. In `serial`, for `APPROVE` or for
  `REQUEST_CHANGES` whose only blockers were discarded, the seat lacks a verdict
  on clean `C` and stays pending for a read-only re-review of `C`. Every other
  voting pass carries no edit grant and stays strictly read-only: review-only
  runs, `parallel` review rounds, read-only `serial` collection, inspection
  follow-ups, rebuttals, and every caller-governed panel review.

## Freezing the common premise

Before dispatching Round 1—and again for any successor head—freeze the run's
common whole-head review input once as exact UTF-8 bytes, in standalone and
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
bytes, excluding the digest itself. Deliver the identical common bytes on every
[whole-head voting pass](#consilium-review-mode), keeping each seat's
[reviewer binding](../SKILL.md#freeze-kickoff-parameters)
`(roster_slot, alternative, transport, family, model, effort)` and any
pass-specific addendum (inspection omission, rebuttal query, or standalone edit
grant) outside the common prompt. Bind each whole-head voting dispatch and
original result to that frozen context and the seat's resolved binding.
[Non-verdict assignments](#consilium-review-mode) still receive the frozen
subject and premise, but neither the review guidance bytes nor the whole-head
output convention; bind them to their own assignment and response format.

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

- **Standalone runs (review-only, `parallel`, and `serial`):** apply the
  normative [complete-inspection rule](../SKILL.md#shared-loop-rules):
  - Hold either `APPROVE` or `REQUEST_CHANGES` on incomplete inspection without
    `approved_on_head` credit (preserving findings), and block
    `REVIEWED (read-only)` and `CONVERGED` while any seat in `active_seats` is
    held.
  - Recover active seats via caller-neutral same-key read-only follow-up (no
    Actuating `review-credit-admission` dependency): deliver the frozen premise
    unchanged and name the omission separately. Resume the seat's isolated
    session only when its read-only context and prior observations survive.
    Otherwise give a fresh isolated session its own prior result separately
    and have it reread the relevant frozen source, or supply those bytes
    inline, within the original read boundary. A prior result alone—`[]` under
    a findings-only override, or a summary without raw code facts—never shows
    what the seat inspected.
  - Credit the reassessed whole-head verdict only on evidence that the deciding
    session inspected the omitted change together with the earlier evidence it
    affects, so separate partial reads are never pooled into one vote.
  - If a held seat becomes `unavailable` or is substituted via
    [availability rules](../SKILL.md#availability-and-degraded-quorum), keep its
    findings and hold on its original reviewer key for rejoin and evaluate
    completion/convergence against `active_seats`—**subject to the
    unavailable-objector rule**. In a convergence run where no verified blocker
    sends `C` to repair, an objector left `unavailable` after fallback
    resolution before an explicit, unheld `APPROVE` withdraws its
    `REQUEST_CHANGES`—during pre-rebuttal inspection recovery, rebuttal, or
    rebuttal inspection recovery—still stops as
    `STOPPED (oscillation / policy-split)`, overriding degraded-quorum
    `CONVERGED` and `HALTED (insufficient quorum)`. Review-only runs never
    converge or rebut and never report `STOPPED (oscillation / policy-split)`.
    They require at least two active seats across at least two distinct active
    model families. Without that quorum, report `HALTED (insufficient quorum)`.
    With it, report `REVIEWED (read-only)` once all active inspections are
    unheld. In either outcome, disclose retained verdicts, findings, and
    unavailable seats.
- **Actuating panel:** apply its
  [panel recovery rule](../SKILL.md#actuating-panel), which holds any vote
  while required inspection evidence is missing and layers Actuating's
  observation recovery on top of same-key reassessment.

In both, an active seat whose required inspection remains incomplete after
recovery stops as `HALTED (blocked)` (incomplete inspection alone never removes
a seat from quorum). If a standalone edit pass commits `C+1`, skip the
follow-up on superseded `C` and review a held author as a normal pending seat
on `C+1` without author-implied approval.

## Caller-governed panel composition

Consilium's checked-in governed-panel rules are bound to one caller: an
explicitly user-selected
[Actuating closeout with Consilium](../../actuating/review-closeout.md#consilium-review).
[Actuating panel](../SKILL.md#actuating-panel),
[Actuating finding cross-review](../SKILL.md#actuating-finding-cross-review),
and the [credit boundary](../SKILL.md#invocation-and-authority) bind
Actuating's review-entry proof, construction assignments, and closeout credit
alongside [Review Fold](../../review-fold/SKILL.md) admission and
[Ship](../../ship/SKILL.md) publication/observation. In convergence mode that
panel uses this ownership split:

| Owner | Responsibilities |
| --- | --- |
| **Actuating** | Closeout coordination: owns review-entry proof and applicable re-injection on each head, construction assignments for repair, and final closure, while obtaining Review Fold finding admission (consuming panel-supported claims under Review Fold's admission authority) and Ship publication/observation (under Ship's publication and observation authority). |
| **Consilium** | Host toolchain and isolated worktree lifecycle; seat roster, effort, fallback, and cross-family quorum; fresh isolated read-only whole-head voting; incomplete-inspection same-seat recovery; per-finding cross-review ballots; single rebuttals; rotating writer passes and validation-gated local commits; explicit terminal status. |

- **Finding cross-review:** collect every configured seat's independent
  `support`, `reject`, or `insufficient evidence` assessment (and severity for
  support) before passing majority-supported scope to Review Fold for
  admission. Cross-review assessments neither spend a rebuttal nor grant or
  withdraw whole-head approval.
- **Convergence boundary:** Actuating closes its review obligation **only** on
  Consilium's verified `CONVERGED` result for the exact final head, disclosing
  the actual active quorum and any unavailable seat. `REVIEWED (read-only)`,
  `STOPPED`, and `HALTED` leave convergence incomplete; never restart a stopped
  campaign or silently switch review policies to clear a stop.

Any other caller that needs a governed panel must first have its own panel,
finding-admission, and credit contract explicitly bound in Consilium. It never
inherits the Actuating-specific rules above. Until then it uses standalone
review mode, whose result discharges no review obligation of that caller.
