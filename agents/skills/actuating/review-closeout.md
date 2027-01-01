# Closeout review

Bind the review policy (`standard` or `consilium`) before dispatch and retain
it on resume. A switch cannot waive an outstanding initial inquiry.
Switching policy requires draining outstanding work, folding its
findings, and starting a new campaign; review credit never transfers across
policies or executors.

## Consilium review

For `review-closeout with consilium`, invoke
[Consilium's review mode](../consilium/references/review-mode.md) in
convergence mode on the complete base-to-head change (see
[Consilium](../consilium/SKILL.md)). Its panel replaces the standard Adaptive
Funnel inventory and clean-streak rules below while preserving any explicit
caller verification requirements. Use
[Consilium's kickoff rules](../consilium/SKILL.md#freeze-kickoff-parameters)
for roster, effort, overrides, and availability, and its
[Actuating panel rules](../consilium/SKILL.md#actuating-panel) for voting,
scheduling, rebuttal, quorum, and separate-writer selection.

Apply [Consilium's review guidance and override rules](../consilium/references/review-mode.md#review-guidance-and-overrides)
to whole-head voting passes using the exact UTF-8 bytes of Consilium's
amalgamated [review rubric](../consilium/references/review-rubric.md) and its
native JSON output schema by default (or a caller-supplied replacement prompt
and bound convention).

Before dispatch, freeze the panel's common premise once as exact UTF-8 bytes
per [Consilium's review mode](../consilium/references/review-mode.md#freezing-the-common-premise):
policy (`consilium`), repository, base/head, complete patch scope and input
identities, Goal and review-contract digests, required proof and validation
evidence (including applicable simulation/re-injection proof), delivered
instructions, and output convention. For `adopt-existing`, include the exact
[Ship observation](../ship/existing-publication.md#existing-publication-observation)
and `publication_observation_ref` (null otherwise). `review_context_digest` is
SHA-256 of those common bytes excluding the digest itself. Only whole-head
voting passes receive the common bytes. Ballots and panel writers receive the
frozen subject and premise with their own instructions and response format,
excluding voting guidance and schema. Bind each dispatch and result to that
context and the seat's resolved family, model, and effort. Changing common
bytes invalidates dependent votes. A seat substitution changes that seat's key.
Late results and changes in availability leave the frozen input intact.

Open each round only on a locally proved, `reviewable` head with evidence each
reviewing seat inspected the complete patch and commit log. Apply the panel's
[per-finding majority](../consilium/SKILL.md#actuating-finding-cross-review)
before `$review-fold` admission, then feed open liabilities to the
[panel decision](../consilium/SKILL.md#actuating-panel). Use the
[construction decision](construction.md#construction-decision) to brief the
panel writer; only Consilium's
[supersession rule](../consilium/references/review-mode.md#evidence-for-supersession)
may undo an earlier campaign decision. The parent owns validation, applicable
defect re-injection, and commits.

Close only on Consilium's verified `CONVERGED` result on the exact final head
with active quorum reported, adequate evidence, and no open accepted liability.
`REVIEWED (read-only)`, `STOPPED`, and `HALTED` leave closeout incomplete;
never restart a stopped campaign or switch to standard review to clear a stop.
[Closure](references/closure.md) and Ship readback still govern completion.

---

## Standard review: Adaptive Funnel

Read [review-contract.md](references/review-contract.md) before dispatch.
Open every epoch directly with the [initial review wave](#initial-review-wave)
on an exact `reviewable` head. Require [local proof](construction.md#proof-acceptance),
applicable [simulation](construction.md#simulation-first-correctness) and
[confirmed-defect re-injection](counterexamples.md#re-inject-confirmed-defects)
before dispatch.

### Missing entry proof discovered later

If the record is missing, pause dependent launches and recover the
original evidence. A timely pass preserves work whose premises hold.
Unknown history grants no credit or permission to duplicate work.

If required proof had **not** passed at entry, record the breach and
withdraw reviewability. Stop new launches on that basis, including queued
assignments. Keep the subject frozen, observe live attempts to termination
without cancelling them, fold all evidence and close affected epochs as
invalid. Remove dependent credit. Keep actual attempts, epoch openings,
the outstanding inventory, findings and unresolved questions. This pause
does not release the head for repair. Restore proof on the **same head**
and rebind. Repeat the entire affected initial wave, including all original
assignments. Preserve any rejection. If proof cannot be restored within
authority on that head, report the conflict as blocked. A fresh wave
cannot settle a pending claim by silence.

Never backdate proof. If an independent requirement demanded proof
before an effect already taken, leave that breach blocked for its owner.

## Initial review wave

Freeze the subject and complete inventory before dispatch. All assignments
are eligible together. Run them in parallel by default. `serial-reviews`
runs the same inventory one at a time in any order.

- One **fresh changeset standard** from the selected executor. Its result
  never gates dispatch of its siblings.
- Five changeset auxiliaries (`soundness-skeptic`, `footgun-finder`,
  `invariant-ace`, `complexity-mitigator`, `fresh-eyes`).
- All six lenses independently for each
  [selected file](references/review-contract.md#focused-file-reviews), up
  to three files. Reselect from the full base-to-head diff on each successor.

**Invalidation revokes acceptance immediately. Every initial inquiry
remains due.** Freeze the head from first dispatch. Continue all live
and queued assignments, including after a finding by the standard,
an auxiliary or the owner. Every reviewer continues past the first finding.
A missing observation or undecided claim holds only work that depends on it.
If [entry proof is withdrawn](#missing-entry-proof-discovered-later),
pause dependent launches without dropping their obligations.

### Before repair

Derive what remains by subtracting only [adequately completed inquiries](references/review-contract.md#review-credit-admission)
from the frozen inventory. A thorough review that finds a defect can
finish its inquiry. A partial review that proves the same defect cannot.
Recover each gap on the same head, scope and lens. If any assignment cannot
finish within the available authority and resources, **block repair** and
retain the outstanding work for resumption. Never cancel live siblings
to advance repair.

Choose a repair only after **every initial inquiry is complete**, every
started attempt is observed terminal, all available complete and partial
evidence is folded and all material claims are adjudicated. A timeout,
lost handle or request to interrupt is no evidence of termination.

On rejection, close the epoch without credit. Skip further confirmations.
Apply [construction](construction.md#construction-decision) to the Goal and
the full counterexample basis together. Repair, restore proof and run a
full fresh Adaptive Funnel epoch on the proved successor. On a surviving
head, require the entire wave to earn credit before continuing.

## Convergence confirmations

After the entire initial wave is terminal, adjudicated and credited, run
**four more serial independent changeset standard reviews** on the unchanged
head by default (`required_consecutive_clean_attempts: 5`). The wave's own
clean standard supplies #1. Dispatch each fresh confirmation only after
adjudicating and crediting its predecessor. Honor any explicit higher target.

- **Clean criterion:** Count an [eligible changeset standard](references/review-contract.md#review-credit-admission)
  once when the inquiry is complete, every finding (including supplements)
  is resolved, and no current binding violation remains. A fully refuted
  report counts. Keep those decisions in `$review-fold`. An unresolved
  finding or material evidence gap holds the count and pauses further confirmations.
- **Invalidation:** Any admitted current entailed material finding stops
  further confirmations, invalidates the candidate and all credit, folds live
  owner evidence, and returns to construction (counting the closed epoch once
  in attempt history).
- **Honest incomplete reporting:** For an empty verdict with a material
  unresolved gap, report **No defect established; assigned inquiry incomplete**
  and hold the obligation, rather than report clean completion. Never credit
  file standards, self-review, supplemental turns, or nonconforming dispatches
  as changeset standard confirmations, and never use later success to
  retroactively authorize a nonconforming dispatch.

## Self-review while reviewers are running

Use idle wait time during an open epoch for read-only self-review of the exact
frozen subject—challenging implementation assumptions and seeking concrete
counterexamples—without delaying dispatch, recovery, or result collection or
prolonging the epoch. Route self-discovered findings through `$review-fold`
with self-review provenance; an admitted current entailed material finding
invalidates the candidate and all credit even if executors return clean. Defer
all edits until the epoch closes; self-review earns no executor credit.

## Continuity and closure

On resume derive what remains from the [Working Set](construction.md#construction-working-set).
Keep the original contract and evidence for work already dispatched.
Recover the epoch history, frozen inputs, target, live attempts, request bindings,
observations, folds, dispositions and prerequisites at dispatch. Reconstruct
unfinished inquiries even when the head has no credit left. If a summary
conflicts or evidence is missing, reconcile with the owners before new
dependent dispatch. Preserve justified work. Resume from the last supported
point, draining uncertain live work before replacement. A count cannot
establish identity or order. A scratch checkpoint outside the repository is
optional. Read
[closure.md](references/closure.md) for the terminal decision; complete
object-level work before optional learning capture.
