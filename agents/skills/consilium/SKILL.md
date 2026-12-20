---
name: consilium
description: >-
  Explicit-only cross-model review and convergence for a PR, branch, or
  standalone Git-backed document via `$consilium`: up to 3 model families (host
  and/or installed peer CLIs) review one frozen commit in an isolated worktree
  and, when edits are authorized, rotate fixes under the selected convergence
  rules. Discloses degraded 2-seat quorum when a seat is unavailable.
  Never merges. Excludes single-model review (`$cas`, `$cc`, `$elenctic`).
---

# Consilium

The host orchestrates independent cross-family review and may hold one voting seat.

## Invocation and authority

- **Explicit-only:** activate only on explicit user selection of Consilium—directly via `$consilium` /
  `/consilium` or via an explicitly user-selected caller option invoking
  [review mode](references/review-mode.md) (such as `$actuating ... with consilium` in
  [Actuating closeout](../actuating/review-closeout.md#consilium-review)), never as an implicit default
  hard-wired by another workflow or skill. Discussion alone does not activate it.
- **Edit authority:** edit passes need a request that grants edits ("converge", "fix findings");
  anything else is a [review-only run](#review-only-run).
- **Local mutations:** the parent orchestrator alone owns the isolated worktree's lifecycle,
  validation runs, and local `git commit`s. Seat sessions never commit, push, call `gh`, or write
  outside that worktree (authorize any read-only external inputs uniformly across seats per
  [transports](references/transports.md), keep private attempt logs and other seats' outputs
  outside every granted directory, and enforce each transport's documented read boundary —
  `:minimal` allowlist on Codex, `read_file` allowlist on `agy`, and `--restricted` native tools
  plus `denyRead` deny-list on Claude's `$cc`-style read-only Git Bash envelope).
- **Publication:** Only [Ship](../ship/SKILL.md) or its host-selected alias owns pushes, PR creation
  and updates, managed proof, assignment and live readback. Naming a PR grants no publication authority.
  Keep commits local unless publication is explicit, and always for non-PR repos such as gists.
  Never merge. Landing needs explicit merge intent via `$land`.
- **Credit boundary:** convergence is cross-family evidence. Only an Actuating closeout explicitly
  bound to Consilium can use that campaign's convergence to discharge its review obligation.
  Standalone runs and standard Actuating campaigns have separate credit. Never mint or transfer
  single-model receipts.

## Freeze kickoff parameters

Establish the [host toolchain](references/transports.md#host-toolchain) before setup, then
[bind each external seat's native executable](references/transports.md#native-executable) before
model discovery; use that absolute path wherever a CLI is named from inventory through dispatch.

Establish these before Round 1:
1. **Subject:** repository, remote, base ref and immutable `base_sha`, head branch and initial
   `head_sha`. Verify `git merge-base --is-ancestor <base_sha> <head_sha>`. Keep `kickoff.head_sha`
   immutable. The current commit `C` starts there. For standalone documents and multi-file gists
   starting in the root commit, use an ancestor or, at the root, `base_sha == C`
   (empty history, never the empty tree). In those cases set `scope: whole-file` in every voting prompt to audit
   selected files in full at `C` with history `base_sha..C`. Identify external read-only references
   and frozen API snapshots by immutable revision or digest.
2. **Premise:** the substantive goal, its acceptance criteria, the allowed file scope (default:
   files in the PR/task), and `goal_type` — `preservation` (keep existing semantic/behavioral
   obligations intact), `policy-change` (judge against the stated goal, not divergence from base),
   or `mixed` (name which contracts stay frozen and which behavior changes).
3. **Mode:** review-only is parallel. Convergence is `parallel` (default) or `serial` (opt-in).
   There is no fixed edit-round cap.
4. **Seats (`2` or `3`, default `3`):** ordered `(cli, family, model, effort)` list with distinct
   voting model families and optional caller-named per-seat fallbacks with their own `family`. Bind family
   to the resolved model across aliases, versions and CLIs. The **default voting roster** uses the latest available
   release of each line. Only an explicit caller override at kickoff or caller-named fallback may change lines.
   - **Anthropic (`claude`):** latest available **Fable** (e.g. `claude-fable-5-2`)
   - **OpenAI (`codex`):** latest available **Astra** (e.g. `gpt-6.2-astra`)
   - **Google (`agy`):** latest available **Carbon** (e.g. `gemini-4-carbon-high`)

   Resolve each seat's latest available version dynamically at kickoff (e.g. `agy models`, Codex
   `model/list` or `$CODEX_HOME/models_cache.json`, Claude's installed CLI model/alias inventory).
   For **effort**, pin **`xhigh`** when supported by that model and permitted by managed policy;
   otherwise pin **`high`** (never drop below `high` unless the caller explicitly requests it).
   The invoking host holds a voting seat **only** when it is itself running that target family's
   resolved model and effort; otherwise act as a **non-voting orchestrator** dispatching all
   voting seats externally as fresh CLI sessions. Pin explicit `model` and `effort` for every
   external seat before dispatch, and verify the reported model in each seat's output or
   transcript (also labelling any disk default as configured rather than requested).
5. **Required validation:** the exact test/lint/build/structural commands that must pass on each
   commit before reviewers inspect it. When a document-only repository has no test suite, use a
   deterministic structural check (encoding, balanced fences, table column counts, local and
   anchor link targets with no network).
6. **Review guidance:** by default, inline the exact UTF-8 bytes of Consilium's amalgamated
   [review rubric](references/review-rubric.md) into every **whole-head voting pass** prompt
   (initial reviews, inspection follow-ups, rebuttals, and standalone edit-capable voting passes, in
   both standalone runs and caller-invoked [review mode](references/review-mode.md)), appending any
   requested focus without altering the rubric bytes. A caller may override the default by
   supplying complete replacement instructions and binding an unambiguous verdict/severity output
   convention before dispatch per [review mode](references/review-mode.md#review-guidance-and-overrides).
   **Non-verdict assignments** to voting seats ([finding cross-review](#actuating-finding-cross-review)
   ballots and [Actuating panel](#actuating-panel) writer passes) still receive the frozen subject
   and premise (`base_sha`, `C`, `goal_type`, acceptance criteria, frozen contracts under `mixed`,
   allowed file scope) but use their own assignment-specific instructions and response formats
   instead of the whole-head rubric.

Build assignments from [one frozen input](references/review-mode.md#freezing-the-common-premise).
Every whole-head voting pass prompt states `base_sha` and `C` and carries the complete frozen input
specified there. Combine those frozen common bytes with the selected reviewer to form the **verdict key**.
Identify the reviewer at kickoff or substitution:

```text
reviewer = (roster_slot, alternative, transport, family, model, effort)
```

`alternative` is the configured primary or caller-named fallback. For a CLI, `transport` is its
[bound installation](references/transports.md#native-executable); for a host reviewer, use the
selected host execution route. Verify the family, model and effort. Send every whole-head voting
pass the same frozen inputs, keeping the reviewer binding and any pass-specific addendum outside
the common prompt. A fresh session or retry of the same assignment preserves the key and its retry
limits. A replacement can use only its own matching review, recovery evidence and rebuttal
history. On eligible rejoin, restore evidence matching the returning reviewer's own key
within the uninterrupted common input. Recover a missing binding from the original dispatch
when unambiguous. Otherwise keep its findings and leave the vote pending.

## Isolated workspace and logs

- Use a clean **isolated `git worktree`**. If `git worktree list` shows the target branch elsewhere,
  detach at `C`. Never move the other worktree's branch. For authorized publication
  have Ship push the final validated `C` as `<C>:refs/heads/<branch>`.
- Keep prompts, settings, raw outputs and stderr private outside the worktree. Never commit or
  publish secrets, tokens, raw transcripts or private reasoning.
- Keep the worktree and report path and SHA until Ship verifies publication or a ref preserves the commits.

## Seats, state, and convergence

Before launching a peer CLI, read [transports](references/transports.md) for verified flags,
read and edit boundaries and failure classification. Use a **fresh session** on the frozen SHA for
each external assignment except permitted [standalone](#shared-loop-rules) or [panel](#actuating-panel)
inspection resumptions. Verify reported model metadata wherever exposed. A standalone host may review
directly or through a fresh subagent or CLI. A host seat on the panel requires an isolated reviewer.

At entry, on resume and after every return or change of binding, use the original dispatches,
results, limits and Git evidence. Settle [outstanding work](#shared-loop-rules) before acting.
Derive votes and objections with [`standings`](references/review-mode.md#freezing-the-common-premise),
including for unavailable reviewers. Never restore a tally independently of its evidence.

- `active_seats` contains one eligible reviewer binding per available slot after
  [fallback resolution](#availability-and-degraded-quorum). Use the same family-uniqueness check
  against the other active voters before restoring that seat on rejoin. A colliding return
  stays unavailable. `active_families` are the distinct model families across `active_seats`.
- Quorum requires `len(active_seats) >= 2` and `len(active_families) >= 2`. Loss of quorum
  means `HALTED (insufficient quorum)`, except where the
  [unavailable-objector rule](#availability-and-degraded-quorum) applies.
- On each active key use its latest [clean vote](#assignment-evidence), holds and spent attempts.
  Count only unheld approvals on those keys. A missing review has neither a clean vote nor a hold.
  A hold or objection removes approval. Only explicit unheld approval withdraws an objection.
  Retain inactive keys' evidence for eligible rejoin. Never transfer it to a substitute.
- Only standalone convergence permits one initial author-implied approval. Seed it only for
  the active binding that authored `kickoff.head_sha` in this task with matching complete inspection of
  the entire frozen subject and history, zero remaining blockers and no explicit objection.
  Treat that seed as a clean approval on its original key.
  Pre-existing heads, review-only runs, panels and successors start without implied credit.

On validated `C` only the selected [standalone](#standalone-convergence) or [panel](#actuating-panel)
decision can declare convergence. It requires every active key approved and no verified blocker,
including from dropped or ineligible seats. Panels also require every admitted liability resolved.

## Actuating panel

Complete [finding cross-review](#actuating-finding-cross-review) before Review Fold admission,
including for partial and carried findings from every source. Only unresolved defects
admitted on the current head (**open liabilities**) authorize repair.

Use the table between rounds. Enter it only with [cross-family quorum](#seats-state-and-convergence).
Collection requires Actuating's [review-entry proof and applicable re-injection](../actuating/review-closeout.md#consilium-review)
and any required Ship observation on the exact head. Use [read-only collection](#mode-1-parallel-default) under either schedule.
Review assignments are read-only. Complete the admitted round before tally or writer dispatch,
including serial seats still due on its frozen input. A replacement reviews on its own key.
If the common bytes change, drain outstanding attempts, preserve findings and return on the new binding.
Use [shared inspection recovery](#shared-loop-rules) with Actuating's
[observation recovery](../actuating/references/review-contract.md#review-credit-admission)
within bound permissions and resources. Exhausted recovery on an active key means `HALTED (blocked)`.

Finish recovery and fold all findings, including recovery and rebuttal evidence.
All configured assessments remain required. Open liabilities of either severity take precedence.
Apply the [unavailable objector rule](#availability-and-degraded-quorum) before active votes.
A contested loss sets the review status to unresolved after rebuttal.
Otherwise use active current keys. A missing review takes priority. An objection counts as returned.

| Open liabilities | Repair capacity | Review status | Action |
| --- | --- | --- | --- |
| yes | eligible writer | any | Assign repair |
| yes | edit access held | any | HALTED (blocked) |
| yes | writers exhausted | any | STOPPED (oscillation / policy-split) |
| no | any | missing current-key review | Collect missing reviews |
| no | any | all approved | CONVERGED |
| no | any | objection awaiting rebuttal | Rebut |
| no | any | unresolved after rebuttal | STOPPED (oscillation / policy-split) |

Derive repair capacity from the [writer assignments](#writer-assignments) for the open liabilities.
Rotate among eligible writers, preferring one other than the author. Give one writer Actuating's
[construction assignment](../actuating/review-closeout.md#consilium-review) for its eligible liabilities.
A reporter may take a new finding within the edit grant. Inspect each writer report against its assignment and edits.
Discard or repair unassigned edits and take the shared commit path for an in-scope change.
Follow [edits and commits](#edits-and-commits) before dispatch and after return.
Apply [assignment evidence](#assignment-evidence) to count a decline only for a liability in that assignment.

Before the next panel decision, cross-review applicable new and carried findings on the resulting
clean, validated head: `C` for a no-change return or `C+1` for a committed edit. Review Fold then
decides admission on that head. A finding confined to discarded edits stays with its original evidence.
Re-enter the table after either a commit or a no-change return.

Under either schedule, each objecting seat gets at most one rebuttal on its verdict key.
Fold its full reply before using the table again.
A maintained or ambiguous reply is unresolved, including after loss without a completed replacement review.
Among complete active reviews, unresolved objections take priority over those awaiting rebuttal.

Every counted whole-head vote requires a fresh, independent read-only review of that head, including
the implementing host's seat and the author of a successor. Start each head with no approvals. Writer
assessments carry forward open findings but award no vote. Dispatch even a matching host-family
reviewer in a fresh CLI or independently attributed, no-history seat context with the bound model,
effort and verified read boundary. Keep the parent's deliberation, writer rationale and sibling
verdicts out of initial review assignments. Use the availability rules if the seat cannot be isolated.
Reuse on resume only an original dispatch and verdict with the same key that meets these requirements.

Decode whole-head voting responses only under the output convention bound at kickoff per
[review mode](references/review-mode.md#review-guidance-and-overrides). For `adopt-existing`,
every approving seat's dispatch and result must bind
[Ship's observation](../ship/existing-publication.md#existing-publication-observation) on that
head; obtain a matching observation for a successor before its review.

## Actuating finding cross-review

Cross-review outside the initial whole-head assignments to preserve their independence. Drain any open
review round first. Give each other configured reviewer the same claim, cited evidence and relevant
counterevidence on the frozen head, with the [frozen subject and premise](#freeze-kickoff-parameters)
to judge Goal-entailed severity. Withhold peer votes until replies are in. Batch findings by reviewer
if useful. Ask for an independent read-only `support`, `reject` or `insufficient evidence` on each
claim, with a reason and, for support, blocking or non-blocking severity. An independent reviewer's
explicit finding and severity count as its assessment. Count assessments, including ballots,
only from `view["checked"]` under [round admission](references/review-mode.md#freezing-the-common-premise).
A whole-head verdict supplies no finding assessment. A report from a writer, the parent or a provider
supplies evidence only. Ask every reviewer in that case.

| Configured seats | Individual assessments required | Distinct families supporting the same claim |
| --- | --- | --- |
| 3 | 3 | 2 |
| 2 | 2 | 2 |

Collect every assessment before deciding, even if the first two agree. An explicit abstention completes
an assessment without endorsing the claim. A missing reply leaves it pending. Apply bound availability
and recovery rules. If quorum survives but collection cannot finish, report `HALTED (blocked)`.
Degraded quorum never reduces the configured row. Reuse a current assessment once per seat, bound to
its reviewer, verdict key, claim and evidence. A valid explicit reassessment replaces that seat's
earlier one on the same question. Omission does not. Keep failed or superseded assessments as
evidence only. Collect only missing or invalidated assessments. Apply the same rule to new findings
from cross-review, recovery, rebuttal or repair before the next panel decision.

Pass only the scope a majority explicitly supports to Review Fold for admission. Classify a panel
finding as blocking only when a majority also supports that severity. Record the votes, dissent and
evidence for each disposition. Review Fold still checks applicability and proof. Required verification
failures still block on their own evidence. If a binding defect remains established without majority
support, retain its evidence and report `STOPPED (oscillation / policy-split)`. These assessments
neither spend a rebuttal nor grant or withdraw whole-head approval.

## Shared loop rules

- **Outstanding work:** including on resume, wait for every dispatched attempt to exit, including
  rebuttals and recovery. Account for all results, failures and breaches before writer selection,
  parent worktree changes or a terminal decision. Run each edit pass alone.
- **Admission check:** before dispatch on `C` and after read-only passes require `git rev-parse HEAD`
  equal to `C` and clean `git status --porcelain`. Require passing validation of exact `C`
  before the first dispatch on that head or report `HALTED (validation-failed)`.
  A validation repair continues the original assignment on the failed candidate.
  On every authorized-edit return, including validation repairs, check `HEAD == C` and inspect
  `git status --porcelain`, `git diff`, `git diff --cached` and untracked files before using the result.
  On moved HEAD restore `C` and report `HALTED (blocked)`.
- **Read-only breach:** if admission fails after read-only work, discard that round's verdicts,
  restore `C` and rerun the round once. A second breach means `HALTED (blocked)`.
  Use the [round admission](references/review-mode.md#freezing-the-common-premise)
  of the original work, even after restoration. Retry the affected assignments,
  including earlier serial seats. For ballots retry affected assessments only. On resume finish
  only work still due. Keep findings and spent attempts. Rerunning grants no new rebuttal.
- **Restore `C`:** after all processes exit, save any needed evidence privately, then recreate the
  worktree at `C` or run `git reset --hard <C>` and `git clean -fdx` **inside the isolated worktree
  only**. Prove `HEAD == C` with no tracked changes, untracked or ignored leftovers.
- **Assignment result:** bind the expected response to the assignment before dispatch.
  [Non-verdict assignments](#freeze-kickoff-parameters) keep their own formats. An Actuating writer,
  including a validation repairer, reports work performed or declined, evidence, and remaining or new
  findings. No review verdict is required or credited. A rebuttal follows its bound reply rule.
  Every role retains identity, permissions, worktree and [transport checks](references/transports.md#failure-classification).
- **Seat verdict:** every voting pass (including standalone review/edit) is a
  [whole-head voting pass](#freeze-kickoff-parameters) carrying the kickoff-bound review guidance.
  Inspect `base_sha..C` or the selected whole files at `C` plus the commit log since `base_sha` in
  both scopes. Require decisive evidence on the exact subject under defaults and overrides
  (`file:line`, source trace, or command evidence for a blocker). Apply
  [response validation](references/review-mode.md#review-guidance-and-overrides).
- **One review verdict per seat per verdict key.** On an unchanged key, contact a seat again only
  for an action authorized by the bound [Actuating panel](#actuating-panel) or standalone mode, or
  by the shared inspection, validation, breach, and transport recovery rules. Each action retains
  its own authority and limits, including [serial re-review after discard](#mode-2-serial-opt-in).
- **Complete inspection:** Inspect the original session first. Hold any `APPROVE`, `REQUEST_CHANGES`
  or rebuttal reply unless the response and session evidence establish complete inspection on the
  current key. Treat disclosed gaps and unverified scope alike, up to the whole assignment if
  coverage is unknown. Incomplete inspection alone never removes a seat from quorum.
  Preserve both responses and count the completed review once.
  For each due active hold give that same seat a read-only follow-up on its original key.
  Deliver the frozen common bytes unchanged and name the omission separately. Resume its isolated session
  only when read-only context survives and the reviewer can still see the relevant earlier observations.
  Otherwise give a fresh isolated session of that seat its own original result separately. Have it
  reread the relevant frozen source or supply those bytes inline within the original read boundary.
  Keep private logs outside its grants. Before credit, completion or rebuttal require evidence that
  the deciding reviewer inspected the omitted change together with the earlier evidence it affects
  and reassessed the whole-patch verdict. Never pool independent partial reads.
  If an active seat still lacks evidence after permitted recovery, mark recovery exhausted.
  Standalone recovery is caller-neutral and uses no Actuating credit rules.

## Assignment evidence

Preserve every finding with its original subject, even on failure. Settle every attempt before
scheduling. Use `action` only for failures under [transport](references/transports.md#failure-classification)
or admission. Restore `C` after a failed edit. Complete required transport retries before deciding
the assignment's outcome. Keep the original limits. Only the same writer can retry a validation
repair on the exact failed input after admission. If unavailable, apply the validation stop.

Use these definitions in both schedules. Python notation specifies the rules without a runtime
dependency. `vote` includes standalone writers, `writer` means panel writer. `report` is a usable
role response even when inspection is incomplete, otherwise `None`. Compare `C`'s tree with the
original returned tree before cleanup. `granted` covers only actual edit access for each finding.
`assigned` and `own` identify the findings handed to it and those it reported, including fixes.
`remaining` means those same defects still open after rechecking on `C` or `C+1`.
Use the original grant and all reports, including validation repair, to decide declines.
Follow any returned action before using campaign decisions, including on resume.
A blocked assignment stays blocked until its cause changes. Preserve partial evidence separately.

```python
def consequences(exit_code, action, role, report, C, returned, granted, assigned, own, remaining):
    if action is None and (exit_code != 0 or report is None):
        action = "HALTED (blocked)"
    if action is not None or role not in ("vote", "writer"):
        return action, None, set()
    vote = report if role == "vote" and returned == C else None
    scope = assigned | own if role == "vote" else assigned
    return None, vote, granted & scope & remaining
```

- **Clean vote.** Only a whole-head pass (`vote`) on clean `C` supplies a vote for its own key.
  This includes an untouched standalone grant. Read-only votes remain provisional until
  their round passes admission. Apply the inspection hold even to a replacement response.
  It must cover outstanding gaps. A panel `writer` or `ballot` consumes no review verdict.
- **Declines.** Charge the returned set to that binding once, even if its vote is held.
  Apply declines only to the same unresolved blocker and reviewer binding in standalone runs,
  or the same still-admitted assigned liability and binding on the panel. A lack of edit access,
  failed attempt or retry in progress consumes no pair. A completed edit discarded in scope
  cleanup can consume a pair. Recompute [writer assignments](#writer-assignments) on that evidence.
- **Modified return.** Bind the standalone report to the exact tree at return. A modified pass
  never replaces a clean vote or hold. If cleanup restores `C`, keep any prior vote or hold.
  If neither exists, hold any surviving post-edit objection for inspection on `C`. Only a
  missing review remains due for read-only collection. Findings confined to discarded edits stay historical.
- **Standalone findings.** Before recovery, selecting a writer or stopping, check all new and
  carried evidence against the resulting tree and current premise, including after cleanup,
  validation or repair. Preserve even writer-resolved reports and findings from held replies.
  Separate verified blockers from false positives and preferences. Panel findings instead
  require [cross-review](#actuating-finding-cross-review) and Review Fold admission.

## Edits and commits

Compare the **net** proposal with this campaign's ordered commits using actual Git parents.
Require the complete chain from `kickoff.head_sha` through `C`. Recover missing or inconsistent
evidence (`None`), including parent or attribution, before authorizing any edit or commit.
If that fails, report `HALTED (blocked)`. Compare clauses and design decisions (`changes`).
For `undoes`, establish both transitions and the commitment reversed, even across rewording.
A shared line, file or issue is insufficient. Every undo is a reversal unless the Actuating
panel establishes [supersession](references/review-mode.md#evidence-for-supersession).

```python
def reversals(kickoff, rounds, C, proposal, parent, changes, undoes, *, supersessions=()):
    commits = [r.commit for r in rounds if r.commit is not None]
    parents = [parent(h) for h in commits]
    if parents + [C] != [kickoff.head_sha] + commits:
        return None
    proposed = tuple(changes(C, proposal))
    panel = getattr(kickoff, "actuating_supersession", False) is True
    return [(old, new) for i, (a, b) in enumerate(zip(parents, commits))
            for old in changes(a, b) for new in proposed if undoes(old, new)
            and not (panel and any((b, old, C, new, first) in supersessions for first in commits[i:]))]
```

Check before writer dispatch on the proposed repair and before commit on the actual change.
Use only known proposals before dispatch. Check emerging changes against the same history.
A draft, cleanup or validation correction never becomes a prior round.
A reversal bars all further edits and commits in this campaign, including on resume.
If found after editing, restore `C` immediately. Preserve the comparison.
The panel reports `STOPPED (oscillation / policy-split)`. In standalone convergence return to
the decision on `C` with oscillation detected, including any due recovery.

**Commit path** after successful assignment return. Enter only for a modified return relative to `C`.
Validation repairs stay within step 2. They complete the same assignment and create no separate
vote or decline. Inspect each report and actual edit before further use.

1. Discard or repair out-of-scope changes. If that fails, restore `C` and stop as
   `HALTED (blocked)`. If no in-scope diff remains, commit nothing and return on clean `C` as a
   no-change return under [assignment evidence](#assignment-evidence). Otherwise check for reversal.
2. Run required validation. On failure the same seat may repair once within scope and repeat the
   checks. If the failure goes unrepaired or the retry fails, restore `C` and stop as `HALTED (validation-failed)`.
   If validation or a repair modifies files, including generated artifacts, reapply step 1's scope,
   clean-tree, and oscillation checks before step 3. Commit only a tree covered by passing validation.
3. Commit `C+1` with round and author-model attribution, carrying forward open findings.
   Keep `base_sha` fixed. Freeze `C+1` with every seat pending, including its author.
   In standalone convergence, obtain an author vote only through a normally due voting pass on the
   new key, including an untouched writer return. A precommit report alone supplies neither vote.
   Reuse only that binding's unheld, complete observations of the exact returned tree and prior
   history if the committed tree and all other inputs match, including scope, guidance, required
   proof, validation evidence and observation. Supply matching bytes within the read boundary or
   reread the source. The deciding session must inspect the new log entry together with
   the affected source and reassess the whole successor before crediting either `APPROVE` or `REQUEST_CHANGES`.

## Writer assignments

Form pairs of an active reviewer binding and an open finding it has not declined. A decline belongs to
the binding that actually received edit access for that finding. For each remaining pair, verify that
the edit transport can perform the assignment with its required inputs and permissions. Hold any pair
requiring an unauthorized operation, including rewriting committed history. A writer-only
hold preserves voting eligibility, earlier votes and declines. If only a required edit was denied
during a writer pass, preserve the evidence and restore clean `C` after exit. Hold the affected pairs
until their edit capability changes. Record no decline, even if the writer returned no usable report.
For an ordinary repair, recompute capacity using the table below. For a validation retry that cannot
finish, the shared commit path stops as `HALTED (validation-failed)`.

| Undeclined pairs | Pairs with verified edit access | Repair capacity |
| --- | --- | --- |
| some | some | eligible writer |
| some | none | edit access held |
| none | none | writers exhausted |

Assign only verified pairs. Let [standalone convergence](#standalone-convergence) order its repair stops.
Held access means `HALTED (blocked)` with the finding and missing capability until it changes.
Exhausted writers mean `STOPPED (oscillation / policy-split)`.

## Review-only run

With quorum run one round in parallel read-only. On resume settle outstanding attempts first.
For each active key use [assignment evidence](#assignment-evidence). Author-implied credit alone leaves a review missing.

| Review | Action |
| --- | --- |
| Missing | Initial review |
| Held, recovery due | Same-key follow-up only |
| Held, recovery exhausted | No dispatch |
| Unheld approval or objection | Reuse without dispatch |

Wait for every seat and rerun admission. Disclose retained verdicts, findings and unavailable seats.
Without cross-family quorum, report `HALTED (insufficient quorum)`. Finish other due inquiries
before halting for exhausted inspection as `HALTED (blocked)`. Only complete unheld inspections
by all active seats with quorum complete the round. It **always** ends as `REVIEWED (read-only)`,
even with objections. This mode never launches rebuttals or edits. Never report `CONVERGED`
or `STOPPED (oscillation / policy-split)`.

## Standalone convergence

At entry, on resume and after every return or substitution, settle [outstanding work](#shared-loop-rules).
Respect admission, validation and transport halts. On the admitted head, derive [assignment evidence](#assignment-evidence),
recheck findings and apply availability and quorum rules. Use the first matching row.
With quorum the [unavailable objector](#availability-and-degraded-quorum) row applies in every phase,
including resume. An active objector never matches that row. A replacement uses only its own key.

An executable repair requires a verified open blocker and an eligible writer under
[writer assignments](#writer-assignments). No repair is executable after oscillation, even for a new blocker.
A recoverable hold is an active held vote or reply with a follow-up still due.
Refuting a blocker neither withdraws an objection nor restores a spent rebuttal.

| Current evidence | Parallel | Serial |
| --- | --- | --- |
| Executable repair | Select writer | Select writer |
| Recoverable hold | Recover same key | Recover same key |
| Oscillation detected | `STOPPED (oscillation / policy-split)` | `STOPPED (oscillation / policy-split)` |
| Verified blocker without executable repair | Apply repair stop | Apply repair stop |
| Unavailable objector | `STOPPED (oscillation / policy-split)` | `STOPPED (oscillation / policy-split)` |
| Required recovery exhausted | `HALTED (blocked)` | `HALTED (blocked)` |
| Missing verdict | Collect missing reviews | Next missing seat |
| Active objection after rebuttal | `STOPPED (oscillation / policy-split)` | Inapplicable |
| Active objection awaiting decision | Rebut | `STOPPED (oscillation / policy-split)` |
| All active seats approved | Converge | Converge |

Both schedules return here after [edits and commits](#edits-and-commits), including no change,
and after any review or recovery. Never dispatch directly from a return.

## Mode 1: `parallel` (default)

Collect only missing reviews in parallel read-only, including the host seat when due. Apply
[admission](#shared-loop-rules) before and after collection. The [Actuating panel](#actuating-panel)
uses this collection under its own decision and serializes it when requested.

In [standalone convergence](#standalone-convergence), never silently overrule an objecting seat.
For Rebut, give each unheld objector at most one evidence-backed rebuttal query per verdict key.
On a spent key a maintained or ambiguous objection is unresolved after rebuttal. Check every
reply under [assignment evidence](#assignment-evidence) even if the objection was withdrawn.

For repair rotate among [eligible writers](#writer-assignments), preferring a reviewer other
than the author. Give the **single writer** the explicit in-scope edit grant and assigned blockers,
labelling contested items.

## Mode 2: `serial` (opt-in)

In [standalone convergence](#standalone-convergence), select one [eligible writer](#writer-assignments)
for repair or the next missing reviewer round-robin for collection. Give the seat prior round summaries,
open blockers and flagged tradeoffs. Include its assigned blockers when selecting a writer.
Give the [explicit in-scope edit grant](references/review-mode.md#review-guidance-and-overrides)
with a verified edit boundary. When collecting, use read-only access if the edit role is held
or a missing review follows a discarded edit on that key. Inspection recovery is read-only.
A read-only objection carries its blockers forward without recording a decline.
Apply [assignment evidence](#assignment-evidence) to all returns. A serial Actuating panel
uses only its own read-only collection and separate writer.

## Availability and degraded quorum

Classify failures per [transports](references/transports.md#failure-classification).
- **A wait timeout is not a failure:** keep observing the process. Never retry, reset, reassign, or
  mark a seat `unavailable` while its process may still be alive; first confirm it exited, or
  terminate it and confirm exit.
- **Resolve fallback first.** On terminal quota/cap, missing CLI/auth/model, model/effort/boundary
  mismatch, or exhausted transient retry, try only the caller-named fallback for that seat.
  Verify its **model family uniqueness** against every other active voting seat. Check its model,
  effort and voting filesystem/hook/MCP boundary before dispatch. Keep verified findings even from an
  ineligible fallback. Edit-only holds follow [writer assignments](#writer-assignments).
  Mark the slot `unavailable` and recompute quorum only if no eligible fallback exists or it too
  fails terminally. On substitution record the failed primary (reason, round, `last_reviewed_sha`)
  and replacement in the round table. Selection takes effect before review. Use only the substitute's own
  [key](#freeze-kickoff-parameters). Without a matching review it is pending even on the same model.
- **Degraded quorum:** record `(seat, reason, round, last_reviewed_sha)` and disclose the loss
  immediately. With surviving cross-family quorum, continue under the selected campaign's rules.
- **Unavailable objector:** for slots left unavailable after fallback use
  [`standings`](references/review-mode.md#freezing-the-common-premise).
  Preserve held and complete objections for rejoin. A displaced reviewer can still have an
  outstanding objection even when it was available at the time of substitution.
  [Review-only runs](#review-only-run) have their own rule. In convergence use
  [`contested`](references/review-mode.md#freezing-the-common-premise) to decide
  whether a loss counts, including on resume. With quorum apply that result in the
  [standalone decision](#standalone-convergence) or [panel decision](#actuating-panel).
  Without quorum report `STOPPED (oscillation / policy-split)` for a contested loss
  and `HALTED (insufficient quorum)` otherwise.

## Stopping conditions

Always end in one explicit status:
- `CONVERGED (N/N)` — all `N >= 2` configured seats converged on validated `HEAD`.
- `CONVERGED (degraded quorum K/N)` — `K >= 2` active seats converged; name the `N - K` unavailable
  seat(s) and reason. Never report it as `N/N` consensus.
- `REVIEWED (read-only)` — review-only run completed with no edits.
- `STOPPED (oscillation / policy-split)` — an edit would cause a [reversal](#edits-and-commits)
  in a convergence run, a seat maintained a contested blocker, an unavailable objector triggered the
  [unavailable-objector rule](#availability-and-degraded-quorum), an established binding defect
  lacked majority support, or every eligible seat declined an open blocker; list the open blockers
  (including any outstanding Review Fold liabilities with source and original label) and present
  concise Option A vs Option B choices.
- `HALTED (insufficient quorum | validation-failed | blocked)` — report the exact blocker, last
  validated SHA, completed verdicts, and resume step.

## Publication and output

Publish PR branches only when explicitly requested, by handing Ship the final validated SHA and its
facts (verdicts, degraded quorum, unrun evaluations); otherwise (and always for non-PR repositories
such as gists) report the local commit SHA and worktree path. Report concisely:
1. Final status line, including each activated fallback (primary → fallback), PR link (if
   published), `base_sha` → final `C`, changed files.
2. Round table: round, seat (`model:effort`), session/thread ID, mode, commit SHA, duration,
   verdict (marking author-implied approvals), key findings.
3. Unavailable seats (if any) with exact failure reason and last reviewed SHA.
4. Validation commands run on final `HEAD` (pass/fail/limits) and remaining `NON-BLOCKING` notes or
   escalated tradeoffs.
