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
Only a completely realized, locally proved candidate (including applicable
[simulation-first proof](construction.md#simulation-first-correctness) and
[confirmed-defect re-injection](counterexamples.md#re-inject-confirmed-defects))
is `reviewable`. A review epoch opens on Stage 1 against an exact `reviewable`
head. Freeze it from the **first dispatch**, including the interval before
any result arrives, until all live work is terminal, evidence is folded and
the epoch closes. No successor mutation while open. Use
[review-credit admission](references/review-contract.md#review-credit-admission)
to derive what may start next. Preserve parallelism within the wide wave.

### Stage 1 — Fast Gate (Standard #1, every reviewable head)

Dispatch **one changeset standard review** from the selected executor (`codex`
native default, `claude` bundled `/review <standard_level>`, or `subagents`
pinned rubric with Actuating precedence). Adjudicate its full output under
[Review-credit admission](references/review-contract.md#review-credit-admission)
and fold findings through `$review-fold`:

- **Invalidating defect:** An admitted current entailed material finding
  invalidates the candidate and all credit immediately. Launch no wide
  reviews. Drain and fold outstanding work, close the epoch and return through the
  [construction decision](construction.md#construction-decision) (re-injecting
  runtime defects as required).
- **Observation-only hold:** A missing patch read (e.g., diffstat/log-only) or
  incomplete inquiry holds credit and requires observation recovery before
  advancing; partial supported findings still enter `$review-fold`.
- **Credited clean pass:** A credited gate with zero admitted current entailed
  findings and zero unresolved holds counts once toward the bound target
  and unlocks Stage 2.

### Stage 2 — Targeted Wide Wave (only after Stage 1 passes)

Dispatch all **five orthogonal changeset auxiliaries** (`soundness-skeptic`,
`footgun-finder`, `invariant-ace`, `complexity-mitigator`, `fresh-eyes`) plus
eligible non-test focused files under
[Focused file reviews](references/review-contract.md#focused-file-reviews)
(up to 3 ranked files when the changeset touches >1 logical file; each selected
file receives the **three file-local lenses** `standard`, `footgun-finder`, and
`invariant-ace`, since soundness, complexity, and fresh-eyes are primarily
changeset-wide — max **5 + 9 = 14** wide-wave requests). Default scheduling is
parallel (`serial-reviews` runs one at a time).

- **Epoch 1 (first head reaching Stage 2):** Run all 5 changeset auxiliaries
  plus every ranked eligible focused file (up to 3 files × 3 file-local lenses).
- **Epoch 2+ (successor heads reaching Stage 2):** Always run the 5 changeset
  auxiliaries. For each ranked focused file, omit it **only** when pre-dispatch
  evidence establishes all four stability conditions since its last adequate
  review: `prior_adequate && behavior_stable && dependencies_stable && material_risk === false`
  (any unknown, changed callee/caller/contract, or material risk keeps the file).
- **Non-cancelling barrier on Stage 2:** Every reviewer continues past the
  first finding. If a Stage 2 review yields an admitted current entailed
  material finding, the candidate and all review credit invalidate immediately;
  finish remaining in-flight and queued Stage 2 requests for cumulative
  evidence (unless lawfully superseded below), fold everything through
  `$review-fold`, close the epoch, and return through construction.

### Stage 3 — Convergence Confirmations (default 3 consecutive clean standards)

After Stage 1 and every required Stage 2 review are terminal, adjudicated, and
credited with no admitted current entailed finding, run **two more serial
independent changeset standard reviews** on the unchanged head by default
(`required_consecutive_clean_attempts: 3`, including Stage 1). For an explicit
higher count, continue one fresh confirmation at a time to that target.

- **Clean criterion:** Each [eligible](references/review-contract.md#review-credit-admission)
  standard with zero admitted current entailed findings and zero unresolved
  holds advances the streak once. Refuted, preference, out-of-scope or
  already-adjudicated non-entailed reports remain in `$review-fold` without
  resetting the streak.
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

When an accepted current material entailed finding has invalidated a Stage 2
wide wave and infrastructure blocks remaining inquiry, Actuating may supersede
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

On resume derive what remains from the [Working Set](construction.md#construction-working-set).
Recover the frozen inputs, target, live attempts, distinct request bindings,
observations, folds, dispositions and prerequisites at dispatch. If a summary
conflicts or evidence is missing, reconcile with the owners before new
dependent dispatch. Preserve justified work. Resume from the last supported
point, draining uncertain live work before replacement. A count cannot
establish identity or order. A scratch checkpoint outside the repository is
optional. Read
[closure.md](references/closure.md) for the terminal decision; complete
object-level work before optional learning capture.
