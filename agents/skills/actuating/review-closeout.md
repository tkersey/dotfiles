# Closeout review

Bind the review policy (`standard` or `consilium`) before dispatch and retain
it on resume. Switching policy requires draining outstanding work, folding its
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
Both screening and review require an exact `reviewable` head with
[local proof](construction.md#proof-acceptance), applicable
[simulation](construction.md#simulation-first-correctness) and
[confirmed-defect re-injection](counterexamples.md#re-inject-confirmed-defects).

## Pre-epoch screen

Screen **only before the first review epoch**, at most **two attempts per
closeout**. Run one changeset standard on the proved head using the selected
executor. Inspect the complete base-to-head patch and apply the same
[inquiry and finding rules](references/review-contract.md#review-credit-admission).
Record `screen_disposition: pass | hold` and its basis separately. A pass
requires an adequate inquiry, every finding resolved and no current
binding violation. Otherwise hold. A screen opens no epoch and earns
**zero review credit**. It never replaces an assignment or advances the
clean streak.

Apply `$review-fold` first. An admitted current violation invalidates even
with an observation gap. Otherwise an undecided material claim holds
**either** attempt for adjudication, authorizing neither repair on that
basis nor advancement. After refutation decide from the remaining evidence.
Only a gap without such a claim is an observation-only hold.

| Screen outcome | First attempt | Second attempt |
|---|---|---|
| Pass | Open Epoch 1 on this head | Open Epoch 1 on this head |
| Observation-only hold | Recover the same inquiry before advancing. Report a blocker if recovery is impossible. | Open Epoch 1 on this head, carrying the gap and any partial findings into review. |
| Admitted current binding violation | Repair through [construction](construction.md#construction-decision), restore proof and screen the successor | Repair and restore proof, then open Epoch 1 directly on the successor |

Count a returned screen once. [Observation recovery](references/review-contract.md#review-recovery)
belongs to that attempt. A timeout or lost handle cannot authorize a duplicate.
Keep the subject fixed while a screen is live. Fold supported findings through
`$review-fold` even on a hold. Reassess remaining gaps alongside epoch
evidence. Require the epoch's own complete inquiry and resolve findings before
convergence. The cap waives no proof or review obligation.

If the screened subject changes before Epoch 1, use the remaining attempt
if available. Never run a third screen. Once any epoch has opened, **every
proved successor enters its next epoch directly**, even after supersession,
resumption or a reset of review credit.

### Missing entry proof discovered later

If the record is missing, pause dependent launches and recover the
original evidence. A timely pass preserves work whose premises hold.
Unknown history grants neither credit nor another attempt.

If required proof had **not** passed at entry, record the breach and
withdraw reviewability. Stop new launches on that basis, including queued
assignments. Keep the subject frozen, observe live attempts to termination
without cancelling them, fold all evidence and close affected epochs as
invalid. Remove dependent credit. Keep actual attempts, epoch openings,
findings and unresolved questions. Repair admitted violations as usual.
Restore proof on the exact candidate and rebind. A fresh wave cannot
settle a pending claim by silence. Resolve it before confirmations.

Keep a valid earlier screen if only later review lacked proof. For an
actual screen whose **only** conduct defect was missing entry proof,
apply the following recovery once its claims are adjudicated. Before
any epoch, use a remaining screen if available. With the cap spent or
any epoch opened, start a fresh full epoch directly, even on unchanged
code. Never backdate a pass, excuse an omitted screen or another screening
violation, or waive an independent requirement that proof precede an effect
already taken. Leave any such unmet obligation blocked for its owner.

## Initial review wave

Freeze the subject and inventory before dispatch in each epoch. Each
epoch opens with one batch, in parallel by default (`serial-reviews` runs
the same inventory one at a time). All assignments are eligible together.

- One **fresh changeset standard** from the selected executor. Its result
  never gates dispatch of its siblings.
- Five changeset auxiliaries (`soundness-skeptic`, `footgun-finder`,
  `invariant-ace`, `complexity-mitigator`, `fresh-eyes`).
- All six lenses independently for each
  [selected file](references/review-contract.md#focused-file-reviews), up
  to three files. Reselect from the full base-to-head diff on each successor.

The epoch stays frozen from first dispatch, including before any result,
until all live work is terminal, evidence is folded and the epoch closes.
Every reviewer continues past the first finding. A current binding violation
invalidates the candidate and all credit immediately. Finish in-flight and
queued initial reviews, including when the standard found the defect, unless
[lawfully superseded](#invalidated-batch-supersession). Never launch queued
work after [entry proof is withdrawn](#missing-entry-proof-discovered-later).
Fold all evidence, close the epoch and return through construction before
reviewing a successor.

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

## Invalidated-batch supersession

When an accepted current material entailed finding has invalidated an initial
wave and infrastructure blocks remaining inquiry, Actuating may supersede
that batch rather than stall repair on the rejected head. Weigh remaining
inquiry value against recovery cost; a finding alone, a slow healthy reviewer,
or an inadequate verdict does not qualify. An explicit user requirement to
finish the old inventory still governs.

Once selected, stop new old-head dispatches and recoveries. Keep the subject
frozen until every already-started attempt is observed terminal (never cancel
live siblings without separate authorization; a lost handle, interrupt, or
timeout is not termination) and all available complete and partial evidence has
been folded. Close as **superseded, not complete**, retain unfinished
obligations in the Working Set, transfer no credit, and run a full fresh
Adaptive Funnel epoch on the proved successor.

## Self-review while reviewers are running

Use idle wait time during an open epoch for read-only self-review of the exact
frozen subject—challenging implementation assumptions and seeking concrete
counterexamples—without delaying dispatch, recovery, or result collection or
prolonging the epoch. Route self-discovered findings through `$review-fold`
with self-review provenance; an admitted current entailed material finding
invalidates the candidate and all credit even if executors return clean. Defer
all edits until the epoch closes; self-review earns no executor credit.

## Continuity and closure

On resume recover the number, subjects and outcomes of prior screens and
whether any epoch has opened. Unknown history never grants another attempt.
Derive what remains from the [Working Set](construction.md#construction-working-set).
Recover the frozen inputs, target, live attempts, distinct request bindings,
observations, folds, dispositions and prerequisites at dispatch. If a summary
conflicts or evidence is missing, reconcile with the owners before new
dependent dispatch. Preserve justified work. Resume from the last supported
point, draining uncertain live work before replacement. A count cannot
establish identity or order. A scratch checkpoint outside the repository is
optional. Read
[closure.md](references/closure.md) for the terminal decision; complete
object-level work before optional learning capture.
