# Closeout review

Bind the review policy before selecting a host executor or running a screen.
Use the recorded policy on resume. An explicit switch starts a new campaign
after outstanding work is drained and its findings folded. Carry forward valid
proof and open findings. Review credit never transfers between policies.

## Consilium review

For `review-closeout with consilium`, invoke
[Consilium's review mode](../consilium/references/review-mode.md) in
convergence mode on the complete base-to-head change (see
[Consilium](../consilium/SKILL.md)). Its panel replaces the standard pre-epoch
screen, changeset and file lens inventory, and five-clean streak described
below. Preserve any additional verification the caller explicitly requires. Use
[Consilium's kickoff rules](../consilium/SKILL.md#freeze-kickoff-parameters)
for the Fable, Astra, and Carbon roster, effort, overrides, and availability.
Use its [Actuating panel rules](../consilium/SKILL.md#actuating-panel) for
voting, scheduling, rebuttal, quorum, and selection of a separate writer.

For whole-head voting passes apply
[Consilium's review guidance and override rules](../consilium/references/review-mode.md#review-guidance-and-overrides).
Use the exact UTF-8 bytes of Consilium's amalgamated
[review rubric](../consilium/references/review-rubric.md) and its native JSON
output schema by default, appending any requested focus without modifying the
rubric bytes. A caller's replacement prompt takes its place when supplied, with
its verdict and finding-classification convention bound before dispatch per
[review mode](../consilium/references/review-mode.md#review-guidance-and-overrides).

Before dispatch, freeze the panel's common premise once as exact UTF-8 bytes
per [Consilium's review mode](../consilium/references/review-mode.md#freezing-the-common-premise).
Include the policy (`consilium`), repository, base and head, complete patch
scope and input identities, Goal and review-contract digests, required proof
and validation evidence, delivered instructions and output convention. For
`adopt-existing`, include the exact [Ship observation](../ship/existing-publication.md#existing-publication-observation)
and its `publication_observation_ref`. Use null for that reference otherwise.
The panel's `review_context_digest` is SHA-256 of those common bytes, excluding
the digest itself. Only whole-head voting passes receive the common bytes.
Ballots and panel writers receive the frozen subject and premise with their
own instructions and response format, excluding voting guidance and schema.
Bind each actual dispatch and original result to that context and the seat's resolved family, model
and effort. A change to the common bytes invalidates every dependent vote.
A seat substitution changes that seat's key. Late results and changes in
availability leave the frozen input intact.

Open each review round only on a locally proved, reviewable head. Require evidence that each
reviewing seat inspected the complete patch and commit log. Before Review Fold admits a finding,
apply the panel's [per-finding majority](../consilium/SKILL.md#actuating-finding-cross-review).
Review Fold owns admission on that head and the [panel decision](../consilium/SKILL.md#actuating-panel)
consumes its open liabilities. Use the [construction decision](construction.md#construction-decision)
to give the writer the [assignment](construction.md#construction-working-set)
for its eligible liabilities. Lead with the required relationship, behavior to
preserve and deciding evidence, including any permitted variation that defeats
the proposed means. Keep edits within the grant. Only the panel's
[supersession rule](../consilium/references/review-mode.md#evidence-for-supersession)
can permit undoing an earlier campaign decision.

The parent owns validation and commits. Check the assembled result against the
whole assignment, including earlier guarantees. Apply full Actuating proof and
applicable defect re-injection before a successor enters review or publication.

Close the review obligation only on Consilium's verified `CONVERGED` result
for the exact final head, with every active seat accounted for, adequate review
evidence, and no unresolved accepted liability. Report any degraded quorum and
its cause. Changed heads, instructions, or required proof invalidate dependent
votes. `REVIEWED (read-only)`, `STOPPED`, and `HALTED` leave closeout
incomplete. Never restart a stopped campaign or switch to standard review to
clear a stop. Actuating's [closure](references/closure.md) and Ship/provider
readback still govern completion.

The remaining sections describe the standard review policy.

## Review-epoch immutability and evidence acquisition

Read [review-contract.md](references/review-contract.md). A review epoch opens on
the first initial-inventory request against an exact locally proved `reviewable`
head; the [pre-epoch screen](#pre-epoch-screen) precedes only a closeout's first
epoch and opens none. While open, freeze that subject and forbid successor mutation.

A material current entailed finding invalidates the candidate and all review
credit immediately. It does not request a patch. Unless
[invalidated-batch supersession](#invalidated-batch-supersession) applies, complete
the initial inventory of six changeset-wide lenses and all six lenses for every
selected file against the frozen head: parallel siblings are non-cancelling;
serial mode continues all remaining initial requests for evidence only. Required
request-local recovery is part of that barrier. Fold the cut before closing.

A material later standard-confirmation finding stops further confirmations.
Fold it and already-live required owner observations; do not launch another
auxiliary wave on the invalidated head. A clean epoch closes after convergence.
Outside an open review epoch, review is not a prerequisite for implementation.

After closing an invalidated epoch, return through the
[construction decision](construction.md#construction-decision) from the full
admitted basis and retained [attempt history](recurrence.md#progress-before-another-iteration).
Count the closed epoch once; its requests and clean confirmations are not separate
repair rounds. Reset review credit without erasing unsuccessful approaches.

## Pre-epoch screen

Before a closeout's first review epoch opens, run one changeset standard review of
the exact reviewable head from the selected executor. The screen tests
whether the candidate should enter the wide initial inventory. For stateful or
concurrent software, the head's reviewable proof already includes the
[simulator](construction.md#simulation-first-correctness) results.

Adjudicate the screen with the
[Review-credit admission](references/review-contract.md#review-credit-admission)
predicate, but record `screen_disposition: pass | hold` with its basis, never
`credit_disposition`; no standard count, obligation, or completion statement reads
it as review credit. A `hold` basis states whether an admitted finding invalidated
the candidate; any other hold is observation-only. The screen must observe the
complete base-to-head patch. A
changeset standard
whose evidence shows only a summary, such as `--stat` output or recent commit
messages, has missed its assigned inquiry; that holds the screen and every epoch
standard alike until the observation is recovered. Recover a missing patch read
under the existing observation recovery; in `claude` mode that is
`$cc`'s same-session follow-up for the unread paths, as the
[binding](references/review-contract.md#binding-and-owner-authority) describes.
Adjudicate the original and supplemental results together.
An observation-only hold requires recovery, not a successor mutation. Findings
already supported by partial inquiry still undergo admission on their own evidence.

Fold screen findings through Review Fold. An admitted current material finding
invalidates the candidate and returns through the
[construction decision](construction.md#construction-decision); with no epoch open, it
triggers no initial evidence barrier. For stateful or concurrent software,
[re-inject](counterexamples.md#re-inject-confirmed-defects) it like any confirmed
defect. The screen binds its exact head: while no epoch has opened and fewer than
five screens have returned, a successor, or any other change, needs a new screen,
and a held screen blocks the epoch until recovered; an unrecoverable observation is
the obstruction the epoch's own changeset standard would face, so report it.

A closeout runs at most five screens; observation recovery belongs to the screen it
recovers. Screening continues until a screen passes or the fifth returns. After the
fifth returns, no sixth screen runs:

- If the fifth screen returned an **admitted current invalidating material finding**,
  the head is not `reviewable`; repair through construction to a `reviewable`
  successor head, which then opens Epoch 1 directly without another screen.
- If the fifth screen passed or ended in an **observation-only hold** (with no
  admitted invalidating finding), Epoch 1 opens on that head without another screen,
  and Review Fold adjudicates any partial or unresolved findings together with the
  epoch's findings rather than letting the hold block the epoch.

Once a closeout has opened a review epoch, it runs no more screens: a successor goes
straight to the next epoch.

Retain screen findings, holds, and their corrections in the existing
[attempt history](recurrence.md#progress-before-another-iteration). Candidate-invalidating
screen returns count toward its construction progress backstop; holds retain their
recovery history and applicable causal triggers. Screens open no epoch and do not
advance the invalidated-epoch count.

The screen awards no review credit and replaces no request. The epoch still runs
its full initial inventory, including its own changeset standard, and requires
five consecutive credited standard cleans; every other rule here is unchanged.

## Invalidated-batch supersession

When an accepted current material entailed finding has invalidated an initial
batch and infrastructure blocks its remaining inquiry, Actuating may supersede
that batch rather than keep repair waiting on the rejected head. Weigh the value
of remaining inquiry against recovery cost; no retry-count threshold is required.
A finding alone, a slow live reviewer, or an inadequate verdict does not qualify.
An explicit user requirement to finish the old inventory still governs.

Only an explicit change to the review obligation by its governing authority
releases work outside this exception, and only to the extent stated. Approval
of an implementation choice, a scheduling change, frustration or a cost estimate
leaves the inventory intact. If intent is unclear, continue required authorized
inquiry. Permission to omit queued reviews does not cancel live work, release
the freeze or reduce successor review.

Once selected, stop new old-head dispatches and recoveries. Keep the subject frozen
until every already-started attempt is observed terminal and all available complete
and partial evidence, including late findings, has been folded. Drain healthy work;
this exception does not authorize cancelling siblings. Any separately authorized
cancellation requires observed termination. A lost handle, sent interrupt, or
observation timeout does not establish that work stopped.

Close as **superseded, not complete**. In the existing Working Set retain the exact
old subject, findings, limitations, and queued or unfinished scope/lens obligations
as incomplete; do not retry them merely to finish the retired batch. Select the
successor from the full retained counterexample basis, not just the first finding.
Transfer no clean credit. Requalify the exact successor, reselect focused files from
the full bound base, and run the full initial inventory and five-clean-standard
gate on that successor. Supersession neither authorizes mutation on a read-only
route nor overrides cancellation or resource limits. It adds no registry, receipt, or parallel
checkout; deferred old-head inquiry can still reveal sibling defects later.

## Self-review while reviewers are running

While required reviews are in flight, use otherwise available time for
read-only self-review of their exact frozen subject. Start from the accepted Goal
and actual code. Challenge consequential assumptions and proof choices made during
implementation; seek concrete counterexamples to required behavior or the
construction's claimed guarantees.

Continue the inquiry across waiting intervals. Prefer unexamined, material
questions over repeating completed checks. Collect review results, perform required
recovery, and dispatch required reviews promptly. Do not prolong the epoch merely
to finish a self-review pass; when no useful falsification target remains, wait.
This supplements required pre-review proof; discovering missing mandatory proof
retains the existing reviewability-invalidation rule.

Route self-discovered candidate findings through Review Fold as they arise,
preserving exact-subject and self-review provenance in the existing handoff.
Adjudicate them under the same [counterexample admission](../review-fold/SKILL.md#counterexample-admission)
as other findings; a suspicion alone is not an admitted violation. An admitted
current material finding entailed by the Goal invalidates the candidate and all
review credit even when the executor returns clean. Apply the phase rules above,
including the same supersession conditions for self-discovered findings. Adjudicate
discovered material evidence before claiming convergence.

Preserve the frozen subject and reviewer inputs. Defer successor changes, including
test edits and mutation experiments, until the epoch closes. Self-review supplies
evidence; it provides no executor receipt, independent confirmation, or clean credit
and adds no required review lane or pass-completion gate. Existing route and
corpus-write authority still govern every handoff.

## Review and closure

The changeset-wide inventory remains standard, soundness-skeptic, footgun-finder,
invariant-ace, complexity-mitigator, and fresh-eyes. The harness selects the default
executor under [binding](references/review-contract.md#binding-and-owner-authority):
in `codex` mode standard is Codex's native review, and in `claude` mode it is Claude
Code's bundled `/review` at the bound level, each with no custom Actuating instruction
file or argument. In `subagents` mode, use the pinned Codex rubric under
[subagent-reviews.md](references/subagent-reviews.md). Auxiliaries retain their
exact checked-in lenses in every mode; none substitutes for standard.

Before dispatch, inspect the diff and select up to three files with significant
changes to non-test code under
[Focused file reviews](references/review-contract.md#focused-file-reviews).
Give each selected file all six lenses as independent reviews in the same initial
wave: up to 24 requests across the changeset and three files. File focus anchors
the inquiry while allowing relevant cross-file evidence. File standard uses
general best judgment with custom focus instructions; subagent and `claude`
file-standards also receive the pinned rubric. Neither earns changeset-standard convergence credit.
Each file auxiliary receives its exact unchanged lens plus
the file scope. Every reviewer continues beyond the first finding; fold the full
initial batch before choosing a successor unless it is lawfully superseded above.
File reviews are initial-only.

Apply [review recovery](references/review-contract.md#review-recovery) to the
original scope/lens obligation before replacement. Keep useful evidence from a
nonconforming attempt without calling its dispatch compliant or using later
success to retroactively authorize it. Supplemental inquiry on a valid but
inadequate result follows the separate observation/reasoning recovery rule;
classify the actual operation, not its directory name or matching thread ID.

Only a completely realized, locally proved candidate is `reviewable`. Require
five consecutive distinct changeset standard cleans from the selected executor
on one unchanged head under one bound review policy,
each admitted by [Review-credit admission](references/review-contract.md#review-credit-admission).
If the initial standard is credited and clean, it counts as one and
the next four run serially. A credited changeset standard with findings,
including the initial one, resets the streak even if every allegation is
refuted. Continue serially from zero until five consecutive cleans. All
five changeset auxiliaries and every selected file/lens pair must be terminal, adjudicated,
and credited for their own requested obligations before later confirmations.
Later confirmations remain changeset-wide. File credit never advances the changeset
standard streak or completes any other scope/lens obligation.
An acknowledged limitation or raw verdict is not that decision.
Use the same dispositions for counts and user/PR completion statements. For an
empty positive verdict with a material unresolved gap, say **No defect established;
assigned inquiry incomplete** and hold the obligation, rather than report clean
completion. Keep findings visible when an incomplete result contains them. Neither
supplemental turns nor nonconforming dispatches become independent confirmations.
A material finding or head change resets all credit. Reviews falsify; they do not
prove soundness by failing to find a bug.

Read [closure.md](references/closure.md). `implement` ends at local completion;
publication and convergence belong to bare Actuating and `review-closeout`.
Closure requires exact Git, verifier, selected-executor, and Ship/provider facts as applicable.
An unresolved accepted liability, unauthorized strengthening, missing required
proof, or unowned residual cannot become unqualified `complete`. Complete the
object-level task before optional learning or memory capture.
