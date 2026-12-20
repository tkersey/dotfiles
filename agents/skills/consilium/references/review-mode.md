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
3. **Authority, governance, and roster:** Standalone review-only runs one parallel round.
   Only convergence offers `parallel` (default) or `serial` (opt-in). Resolve incompatible
   requests before dispatch. Convergence has no fixed edit-round cap. Use the selected
   [standalone decision](../SKILL.md#standalone-convergence) or
   [Actuating panel](../SKILL.md#actuating-panel) to determine the
   [stopping status](../SKILL.md#stopping-conditions). Only the Actuating panel binds
   [evidence for supersession](#evidence-for-supersession) at kickoff. Bind required validation commands
   and any seat, effort or fallback overrides under the
   [kickoff rules](../SKILL.md#freeze-kickoff-parameters).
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
  - Preserve every finding, including non-blocking ones. Bind a truthful evidence
    location for findings without a source line, including commit-only defects.
    Resolve incompatible constraints with the caller before dispatch.
  - At kickoff for standalone convergence, bind where the writer reports resolved defects
    as well as how it votes. A findings-only array alone cannot carry this evidence.
    Keep the requested verdict format if an authorized companion report can carry the
    edit evidence in the same return. If no authorized format can carry both, resolve
    the conflict before dispatch with the caller. Read-only votes, including panel votes,
    need no edit report.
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
  edit-grant addendum as well. The same frozen acceptance criteria and verdict
  rule apply with or without a grant. Edit only for substantive blockers. After
  editing, `findings[]` and `verdict` report only the
  blockers still unresolved, plus any remaining `NON-BLOCKING` notes, bound to
  the exact tree at return before scope cleanup, validation, or repair.
  On every edit return, including validation repairs, identify each resolved defect,
  its location, evidence and fix separately from remaining findings. Use
  `overall_explanation` by default or the bound equivalent under an override.
  Check this account against each returned tree before accepting the result.
  Missing required evidence makes the [assignment result unusable](transports.md#failure-classification).
  Both schedules use the [commit path](../SKILL.md#edits-and-commits) for scope
  cleanup, validation and author review on `C+1`. Apply [assignment evidence](../SKILL.md#assignment-evidence)
  and [writer assignments](../SKILL.md#writer-assignments) to every return, including
  discarded-edit returns on clean `C`. Every other voting pass carries no edit
  grant and stays strictly read-only: review-only runs, `parallel` review
  rounds, read-only `serial` collection, inspection follow-ups, rebuttals, and
  every caller-governed panel review.

## Freezing the common premise

Before dispatching Round 1—and again for any successor head—freeze the run's
common whole-head review input once as exact UTF-8 bytes, in standalone and
caller-governed runs alike. Include:

- review policy/mode (`consilium`), repository, `base_sha`, and current `head_sha = C`.
  Keep the [kickoff](#kickoff-inputs) value `kickoff.head_sha` fixed across successors.
- complete patch or `whole-file` scope, selected file paths, and immutable
  external input identities. Explicitly require commit-log inspection in both
  scopes, including under overrides, from `base_sha` (exclusive) through `C`;
- full premise (`goal_type`, acceptance criteria, allowed scope) plus any
  caller-bound Goal and contract digests, required proof and validation
  evidence, and pre-review publication observation and
  `publication_observation_ref` (`null` when absent). Include the substantive goal
  and any frozen contracts under `mixed`.
- exact delivered review guidance bytes (default [review-rubric.md](review-rubric.md)
  or caller replacement, plus any appended focus) and the bound output
  convention.

Compute `review_context_digest` as the SHA-256 of those exact frozen common
bytes, excluding the digest itself. Deliver the identical common bytes on every
[whole-head voting pass](#consilium-review-mode), keeping each seat's
[reviewer binding](../SKILL.md#freeze-kickoff-parameters)
`(roster_slot, alternative, transport, family, model, effort)` and any
pass-specific addendum (e.g., inspection omission, rebuttal query, standalone
edit grant, parallel writer's assigned blockers and contested labels, or serial
prior-round summaries, open blockers, and flagged tradeoffs) outside the common
prompt. Bind each whole-head voting dispatch and
original result to that frozen context and the seat's resolved binding.
[Non-verdict assignments](#consilium-review-mode) still receive the frozen
subject and premise, but neither the review guidance bytes nor the whole-head
output convention; bind them to their own assignment and response format.

Build every assignment from one premise. The tuples specify which inputs
to deliver. The host chooses the encoding once and preserves the frozen bytes.
`subject` and `requirements` include all the subject, scope and premise
fields above. `guidance` includes any focus. Each role adds only its own
instructions and response convention. Use a lossless UTF-8 encoding (`encode`)
that preserves the required prompt bytes verbatim. Freeze `common` once per
input and use the original bytes on resume.

```python
standard = default_severity if replacement_severity is None else replacement_severity
premise = (subject, requirements, standard, caller_terms)
whole_head = (premise, guidance, verdict_format)
ballot = (premise, claim_and_evidence, ballot_format)
panel_writer = (premise, construction_assignment, report_format)
common = encode(whole_head)

def admission(checks):
    observations = set(checks)
    if any((head is not None and head != C) or status for head, status in observations):
        return False
    return True if observations == {(C, "")} else None

def standings(bindings, active_seats):
    records, rounds = [], {}
    starts, since = {}, 0
    for i, (frozen, work, review, batch) in enumerate(bindings):
        origin = starts.setdefault(work, i)
        if frozen != common:
            records.clear()
            rounds.clear()
            since = i + 1
            continue
        if origin < since:
            continue
        attempt, ok = None, True
        if review is not None:
            attempt, checks = review
            ok = admission(checks)
            rounds.setdefault(attempt, set()).add(ok)
        records.append((attempt, ok, [e for e in batch if e.key[0] == common]))

    failures = {r: states for r, states in rounds.items() if states != {True}}
    if any(False not in states for states in failures.values()):
        return None

    history, checked, pending = {}, [], []
    votes, slots = {}, {}
    spent, due = set(), set()
    for attempt, ok, events in records:
        for e in events:
            if attempt is not None and e.kind in ("vote", "ballot"):
                if ok is None:
                    pending.append(e)
                elif ok:
                    checked.append(e)
            r = e.key[1]
            history.setdefault(r, []).append(e)
            if e.kind == "dispatch" and e.assignment == "rebuttal":
                spent.add(r)
            if e.kind == "vote" and attempt not in failures:
                approved = e.verdict == "APPROVE" and not e.held
                prior = r in votes and votes[r][1]
                objecting = not approved and (prior or e.verdict == "REQUEST_CHANGES")
                votes[r] = approved, objecting, e.held
                if not e.held:
                    due.discard(r)
                elif e.assignment == "rebuttal":
                    due.add(r)
            elif e.kind not in ("select", "loss") or r not in votes:
                continue
            slot = r[0]
            _, objecting, held = votes[r]
            if e.kind != "loss" and not held:
                slots[slot] = {}
            if objecting:
                losses = slots.setdefault(slot, {}).setdefault(r, [])
                if e.kind == "loss":
                    losses.append((e, r in due))
    active = {r: votes.get(r) for r in active_seats}
    occupied = {r[0] for r in active}
    lost = {r: losses for slot in slots if slot not in occupied
            for r, losses in slots[slot].items()}
    return dict(active=active, lost=lost, history=history, spent=spent,
                discarded=list(failures), checked=checked, pending=pending)

def contested(view, panel, quorum):
    for r, losses in view["lost"].items():
        spent = r in view["spent"]
        if quorum and (not panel or spent):
            return True
        for loss, due in losses:
            if loss.assignment == "rebuttal":
                return True
            if loss.assignment == "inspection" and (due or (not panel and not spent)):
                return True
    return False
```

For each settled decision take one `view = standings(bindings, active_seats)`
from the original records, including on resume. Read `bindings` in campaign
order. The view covers work begun under the uninterrupted current input.
Settle failures and breaches on the original work even when its credit expires.

- `frozen` gives the common bytes then in force. Include every adopted
  change even without work (empty batch). A to B and back to A requires
  fresh reviews. Drafts, unchanged resumes and late results never change
  the input.
- `work` identifies the start. Include that row and use its original
  reference throughout, even across input changes. A reply, failure or
  associated loss belongs to its dispatch, including for ballots and edits.
  Use the start of a preflight without dispatch, or the observation itself
  for a selection, seed or input change. Distinguish occurrences even for
  identical content. Recover missing links before relying on them.
- `batch` groups only consecutive events with the same origin and covering
  [post-work checks](../SKILL.md#shared-loop-rules). Keep event order.

For read-only work `review` pairs the original round attempt with those
checks. Keep its identity across batches, serial seats, interruptions and
resumes. A rerun is a distinct attempt on the same verdict keys for unchanged
bindings. Otherwise use `review = None`, including for seeds, authorized
edits and preflights without dispatch. Edit checks still apply.

Include every required `(HEAD, status --porcelain)` observation from each pass
even on failure, using `None` for missing values. Use `C` from the frozen subject.
An empty check list on an actual pass means unknown. Read a shared check once
and include its value in every batch it covers.

Recover an undecided round (`None` instead of a view) before deciding. Apply
[breach recovery](../SKILL.md#shared-loop-rules) to `view["discarded"]` before
ordinary scheduling or tally. One breach voids all verdicts and holds of that
attempt. Each independent assessment depends on its own checks.

In history order, `view["checked"]` contains read-only replies
whose checks passed, even across a later breach confined to another pass.
`view["pending"]` identifies replies with unknown checks in an already discarded
round. Recover the original checks before any dependent assessment decision or
retry. A known failed check excludes every reply it covers from both lists.

Use this same view for every reviewer in the decision, including inactive ones.
Use `view["history"].get(r, [])` for that reviewer's attempts and recovery limits
and `r in view["spent"]` for whether its rebuttal has been sent.
A follow-up never renews its own allowance. Keep campaign history, findings and
applicable declines across changes. Never renew an initial author seed.

Each event keeps its original `(common, reviewer)` key and roster slot
`reviewer[0]` even on late delivery.

- `select` when a reviewer takes the slot, including a substitution or eligible
  rejoin. Exclude rejected alternatives and unchanged occupancy.
- Keep every attempt with its outcome. Use `dispatch` only for an actual
  assignment. A failed preflight stays in the history without spending a query.
- Use the original usable [report](../SKILL.md#assignment-evidence), including
  findings, for a `ballot` or `vote`. Failed transport and unusable replies
  supply evidence only. An inspection hold alone leaves the report usable.
- `vote` for a [clean vote or hold](../SKILL.md#assignment-evidence), including the
  initial seed or a surviving objection held after cleanup. Use the decoded
  verdict and inspection evidence. An unheld vote requires joint reassessment of
  all outstanding omissions. A held writer reply cannot finish a held rebuttal.
- `loss` when a selected binding becomes unavailable, including during preflight.
  Use the actual `assignment` on dispatch, vote and loss. Use `rebuttal` for the
  query itself, `inspection` for whole-head inspection recovery and `None` between
  assignments. Keep other roles distinct.

The keys of `view["active"]` give the roster for quorum. Each value is
`(approved, objecting, held)` or `None` for a missing review.
For vacant slots `view["lost"]` gives each outstanding
objector's unreplaced losses with any rebuttal inspection then due. Displacement
needs no failure. Only putting a completed review of either verdict in the slot,
by return or restoration, replaces prior slot evidence. Each binding keeps its
own review, holds and limits for rejoin.

In [convergence](../SKILL.md#availability-and-degraded-quorum), use
`contested(view, panel, quorum)` with `panel` true only for Actuating and current
cross-family `quorum`. Recover missing evidence before relying on it. If a decision still
depends on unknown history, report `HALTED (blocked)`.
Recheck findings independently of this lookup.

Use the following **default severity** as `default_severity` in the acceptance criteria.

- `BLOCKING` applies to a concrete defect, semantic regression, soundness,
  footgun, invariant or authority violation, contradiction, broken contract or test,
  or justification failure on a mandatory obligation. This includes falsified claims
  and breaches of explicit structural requirements without runtime failure.
  Require `file:line`, source trace, or command evidence. A proved breach can be low priority.
- `NON-BLOCKING` covers a grounded simplification without an established violation,
  an admissible alternative that refutes no necessity or impossibility claim,
  minor clarity nuance, or optional follow-up.

Set `replacement_severity` only for an explicit replacement standard. A format change alone
leaves the standard intact. Freeze every caller-defined goal-level severity criterion
or tolerance in the acceptance criteria before any assignment. Include in
`caller_terms` all such terms from the goal, replacement and focus. Explicit caller
terms govern the cases they cover.
Resolve incompatible requirements before dispatch. Independent findings can count
as assessments before any ballot. For example, a 5% tolerance must reach both
reviewers even when one receives only the ballot. A changed threshold invalidates
dependent assessments as well as votes. Count only assessments made with the
same effective criteria and evidence.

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
or file scope, including the commit log. Hold summary-only and partial reads. Under the
default rubric a seat discloses unread scope and evidence limitations in
`overall_explanation` and still returns `APPROVE` when it established no
`BLOCKING` defect (and a prior result alone—`[]` under a findings-only
override, or a summary without raw code facts—never shows what the seat
inspected), so the orchestrator decides credit from that disclosure and the
session evidence, never from the verdict label alone. This applies to every
mode, not only to caller-governed panels:

- **Standalone runs (review-only, `parallel`, and `serial`):** follow the
  normative rules in [Shared loop rules](../SKILL.md#shared-loop-rules),
  [Review-only run](../SKILL.md#review-only-run),
  [Standalone convergence](../SKILL.md#standalone-convergence), and
  [Availability and degraded quorum](../SKILL.md#availability-and-degraded-quorum)
  for holding incomplete `APPROVE` or `REQUEST_CHANGES` votes, running
  caller-neutral same-key read-only follow-ups without pooling partial reads
  (skipping follow-ups on a superseded head once `C+1` commits), and applying
  surviving cross-family quorum or unavailable-objector stops.
- **Actuating panel:** follow the
  [panel recovery rule](../SKILL.md#actuating-panel), which holds any vote
  while required inspection evidence is missing and layers Actuating's
  observation recovery on top of same-key reassessment.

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

### Evidence for supersession

Derive `kickoff.actuating_supersession` from frozen governance. It is true
only for an Actuating panel bound to this rule at kickoff. Standalone runs
and earlier campaigns retain the original stop on every reversal.
For each [net undo](../SKILL.md#edits-and-commits), derive `(b, old, C, new, first)`
from the existing evidence only when all of the following hold.

- The earlier commit `b` chose a discretionary means `old`. Identify the premise
  it needed and the fact that falsifies it. That fact must support a current
  assigned liability through finding cross-review and Review Fold admission.
- `first` is the campaign head when that fact was first established. It must
  be `b` or a later head. Repeating a witness, relabeling a finding, or changing
  preferences cannot make evidence new.
- On `C`, Actuating's [construction decision](../../actuating/construction.md#construction-decision)
  shows why the proposed replacement `new` resolves that discrepancy within
  scope, preserves earlier required behavior and respects all surviving
  counterevidence. Never reinstate a choice whose defeat still applies.

Recompute for the actual proposal, including cleanup and validation changes.
Any unsupported undo still stops the campaign. Supersession removes only
that decision's reversal veto. It cannot revive a stopped campaign, restore
writer eligibility, change authority, or carry votes to a successor.
