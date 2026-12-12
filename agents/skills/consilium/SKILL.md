---
name: consilium
description: >-
  Explicit-only cross-model review and convergence for a PR, branch, or
  standalone Git-backed document via `$consilium`: up to 3 model families (host
  and/or installed peer CLIs) review one frozen commit in an isolated worktree
  and, when edits are authorized, rotate fixes until every active seat approves
  the same validated commit. Discloses degraded 2-seat quorum when a seat is
  unavailable. Never merges; not for single-model review (`$cas`, `$cc`,
  `$elenctic`).
---

# Consilium

Orchestrate independent cross-family review of a branch, PR, or standalone Git-backed document so
distinct model families audit the same validated commit SHA before publication or merge. The invoking
host orchestrates and may either hold one voting seat or act as a **non-voting orchestrator**
dispatching every voting seat externally through its native CLI (`claude`, `codex`, `agy`).

## Invocation and authority

- **Explicit-only:** activate only on explicit user selection of Consilium—directly via `$consilium` /
  `/consilium` or via an explicitly user-selected caller option invoking
  [review mode](references/review-mode.md) (such as `$actuating ... with consilium` in
  [Actuating closeout](../actuating/review-closeout.md#consilium-review)), never as an implicit default
  hard-wired by another workflow or skill. Discussion alone does not activate it. Multi-model `xhigh`
  runs are expensive; shared frontmatter carries only `name` and `description`, so this relies on host
  explicit-only conventions (plus `agents/openai.yaml` where supported).
- **Edit authority:** edit passes need a request that grants edits ("converge", "fix findings");
  anything else is a [review-only run](#review-only-run).
- **Local mutations:** the parent orchestrator alone owns the isolated worktree's lifecycle,
  validation runs, and local `git commit`s. Seat sessions never commit, push, call `gh`, or write
  outside that worktree (authorize any read-only external inputs uniformly across seats per
  [transports](references/transports.md), keep private attempt logs and other seats' outputs
  outside every granted directory, and enforce each transport's documented read boundary —
  `:minimal` allowlist on Codex, `read_file` allowlist on `agy`, and `--restricted` native tools
  plus `denyRead` deny-list on Claude's `$cc`-style read-only Git Bash envelope).
- **Publication:** [Ship](../ship/SKILL.md) (resolved through the host, or its host-selected alias
  when `ship` is reserved) is the sole owner of pushes, PR creation/updates, managed proof blocks,
  assignment, and live readback. Reviewing a named PR grants no push or PR-update authority:
  commits stay local unless publication was explicitly requested. For non-PR repositories such as
  GitHub gists, Ship has no route and Consilium never pushes: keep commits local and report the
  validated SHA and worktree path so the user can publish separately. Never merge; landing needs
  explicit merge intent via `$land`.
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
   `head_sha`; verify `git merge-base --is-ancestor <base_sha> <head_sha>`. For a standalone
   Git-backed document or multi-file gist whose root commit already holds draft 1, set `base_sha`
   to an ancestor commit — or, when `C` is itself the root commit, to `C` (`base_sha == C`, empty
   history; never the empty-tree object, which fails the ancestry check) — set `scope: whole-file`
   in every whole-head voting pass prompt so reviewers audit every selected file in full at `C`
   with `base_sha..C` supplying history, and list the immutable identities of any read-only
   external reference paths or orchestrator-frozen API snapshots.
2. **Premise:** the substantive goal, its acceptance criteria, the allowed file scope (default:
   files in the PR/task), and `goal_type` — `preservation` (keep existing semantic/behavioral
   obligations intact), `policy-change` (judge against the stated goal, not divergence from base),
   or `mixed` (name which contracts stay frozen and which behavior changes).
3. **Mode:** `parallel` *(default)* or `serial` *(opt-in)*.
4. **Seats (`2` or `3`, default `3`):** ordered `(cli, family, model, effort)` list with distinct
   voting model families (and optional explicit per-seat fallback carrying its own `family`). Bind
   the family to the resolved model across aliases, versions and CLI transports. Unless explicitly
   overridden by the caller at kickoff, the **default voting roster** selects the **latest
   available release** of these three model lines—never substituting another line (e.g. Opus for
   Fable or Neon for Carbon) from a disk default without an explicit caller override or
   caller-named fallback:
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

Every whole-head voting pass prompt states `base_sha`, the reviewed commit `C`, the review scope
(`base_sha..C` or `whole-file`), selected file paths, the immutable identities (commit SHA,
revision ID, or content digest) of any required external inputs, the full premise (including any
caller-bound digests, required proof and validation evidence, and pre-review publication
observation), the delivered review guidance (and any focus), and the bound whole-head output
convention, frozen as the run's common bytes per
[freezing the common premise](references/review-mode.md#freezing-the-common-premise). Combine those
frozen common bytes with the selected reviewer to form the **verdict key**. Identify the reviewer at
kickoff or substitution:

```text
reviewer = (roster_slot, alternative, transport, family, model, effort)
```

`alternative` is the configured primary or caller-named fallback. For a CLI, `transport` is its
[bound installation](references/transports.md#native-executable); for a host reviewer, use the
selected host execution route. Verify the family, model and effort. Send every whole-head voting
pass the same frozen inputs, keeping the reviewer binding and any pass-specific addendum outside
the common prompt. A fresh session or retry of the same assignment preserves the key and its retry
limits. A replacement can use only its own matching review, recovery evidence and rebuttal
history. On eligible rejoin, restore evidence matching the returning reviewer's own key. Recover a
missing binding from the original dispatch when it identifies the reviewer unambiguously;
otherwise keep its findings and leave the vote pending.

## Isolated workspace and logs

- Always work in a clean **isolated `git worktree`** (critical for repos symlinked into `$HOME`;
  keeps the primary working tree untouched).
- If the target branch is checked out elsewhere (`git worktree list`), use a detached worktree at
  `head_sha` and never move that branch ref out from under the other worktree: report the commit
  SHA and worktree path for local inspection (including non-PR repositories), or have Ship publish
  a PR branch by explicit refspec `<head_sha>:refs/heads/<branch>`.
- Keep prompts, settings, raw outputs, and stderr logs in a private scratch directory **outside**
  the worktree. Never commit or publish secrets, tokens, raw transcripts, or private reasoning
  payloads.
- Remove the worktree only once its commits are published and read back by Ship or sit on a
  preserved ref; otherwise keep it and report path and SHA.

## Seats, state, and convergence

Read [transports](references/transports.md) before launching any peer CLI: it owns the verified
flags, enforced read-only and edit boundaries, and failure classification. Start each external
assignment in a **fresh session** on the exact frozen SHA; a permitted inspection follow-up may
resume its own isolated review under [complete inspection](#shared-loop-rules) or the
[panel recovery rule](#actuating-panel). In standalone campaigns the host seat may review in its
own context or through a fresh subagent or CLI pass; an [Actuating panel](#actuating-panel)
requires an isolated reviewer for that seat. Verify reported model metadata wherever exposed.

Track for the current head `C`:
- `active_seats` — the selected reviewer binding for each available roster slot.
- `active_families` — distinct model families across `active_seats`.
- `approved_on_head` — seats whose `APPROVE` is bound to exact `C`, including
  an **author-implied** approval only for the actual author binding where the bound policy permits it.
- `pending_seats = active_seats - approved_on_head`.

Resolve any declared fallback first. Recompute `active_seats`, `active_families`, and
`pending_seats` after every availability change. Fewer than two active seats **or fewer than two
distinct active model families** means `HALTED (insufficient quorum)`, except where the
[unavailable-objector rule](#availability-and-degraded-quorum) applies.

**Converged on `C`** only when `len(active_seats) >= 2`, `len(active_families) >= 2`,
`pending_seats` is empty (`active_seats <= approved_on_head`), no verified `BLOCKING` finding is
open (including one from a seat that later dropped or an ineligible fallback), and no unwithdrawn
objection stands on `C` under the [unavailable-objector rule](#availability-and-degraded-quorum).
Use the subset test so a departed approver or author cannot block the remaining quorum.

In standalone **convergence** campaigns, initialize `approved_on_head` to `{author}`
(author-implied) only when a current active seat authored initial `head_sha` in this task **and**
already holds matching complete-inspection evidence covering the full frozen scope (`base_sha..C`
or `whole-file`) and reports zero remaining blockers with no explicit `REQUEST_CHANGES`. Otherwise
preserve any explicit objection and initialize `approved_on_head = {}` (always `{}` in
[review-only runs](#review-only-run)—never skip a seat on author-implied credit alone—and `{}` for
any pre-existing or partially inspected commit). On rejoin, apply the same family-uniqueness check
against the other active voters before restoring that seat; a colliding return remains unavailable
while the family is represented. On resume or eligible rejoin, reuse each prior verdict whose
verdict key is unchanged and dispatch only the remaining seats.

## Actuating panel

At kickoff and after every return, head change, or change of verdict key, apply the shared
availability and quorum rules. Keep original results on their subjects. Before Review Fold admits any
finding on the current candidate, complete its [finding cross-review](#actuating-finding-cross-review),
including for carried and partial findings from reviewers, writers, the parent and provider. Recheck
their applicability after a commit. **Open liabilities** are the unresolved defects admitted on this
head. Only these authorize repair.

Use the table between rounds. Enter it only with [cross-family quorum](#seats-state-and-convergence).
When it selects collection, first require Actuating's
[review-entry proof and applicable re-injection](../actuating/review-closeout.md#consilium-review) and
any required Ship observation on this head. Use the
[parallel loop's admission and read-only collection](#mode-1-parallel-default) under either schedule.
Review assignments are read-only. Complete the admitted round before tally or writer dispatch,
including serial seats still to be called on its frozen premise. A replacement reviews on its own key.
If the common premise changes, drain outstanding attempts, preserve their findings, and re-enter the
table on the new binding. Credit only matching votes.

For a returned current-key review, hold the vote while required evidence is missing. Inspect its
original session first. If the seat missed part of the patch, give that same seat a read-only follow-up
on its original key. Deliver the frozen premise unchanged and identify the omission separately. Resume
the original session when the transport can preserve the bound read-only context and
the reviewer can still see the relevant earlier observations. Otherwise give a fresh isolated session
of that seat its own original result separately. Have it reread the relevant frozen source or supply
those bytes inline within the original read boundary. Keep private session logs outside its grants.

Require evidence that the deciding reviewer inspected the omitted change together with the earlier
evidence it affects and reassessed the whole-patch verdict. For example, a changed caller and callee
must be assessed together when their contract depends on both. Preserve both responses and count the
completed review once. Use Actuating's
[observation recovery](../actuating/references/review-contract.md#review-credit-admission) within the
bound permissions and resources. If an active seat still lacks required evidence and recovery is
exhausted, report `HALTED (blocked)`. Incomplete inspection alone never removes a seat from quorum.

Fold findings of either severity, including recovery and rebuttal evidence. Before each decision,
derive vote status from the active seats' current keys. If any seat lacks a current-key review, select
the missing-review status. An existing objection counts as a returned review. A held review follows the
recovery rule above. No vote discharges an open liability.

| Open liabilities | Repair capacity | Active seat votes | Action |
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
construction assignment for its eligible liabilities. Count a decline
only for a liability in that assignment which the writer leaves unresolved and the fold still admits.
A new finding may be assigned to its reporter when the edit boundary permits it. Apply the oscillation
check before assignment and commit. Inspect each writer report, including a validation repair, against
its assignment and the actual edits. Preserve its findings with their original evidence.
Discard or repair unassigned edits and take the shared commit path for an in-scope change. For a failed
pass, restore `C` and apply its failure classification.

Before the next panel decision, cross-review applicable new and carried findings on the resulting
clean, validated head: `C` for a no-change return or `C+1` for a committed edit. Review Fold then
decides admission on that head. A finding confined to discarded edits stays with its original evidence.
Re-enter the table after either a commit or a no-change return. A surviving admitted defect selects
repair or its applicable stop, even when every vote is missing.

Among complete current-key reviews, an outstanding objection awaits rebuttal unless one already remains
unresolved after its allowed reply. Under either schedule, each objecting seat gets at most one
rebuttal on this verdict key. Only an explicit approval changes its vote to approval. Fold its full reply
before using the table again. An admitted new defect takes the repair route even when the original
objection was withdrawn. With no open liability, any maintained or ambiguous objection after its
rebuttal is unresolved. An [unavailable objector](#availability-and-degraded-quorum) during
rebuttal (including rebuttal inspection recovery) retains Consilium's policy-split outcome. Report
convergence with its actual active quorum.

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
explicit finding and severity count as its assessment. A whole-head verdict supplies no finding
assessment. A report from a writer, the parent or a provider supplies evidence only. Ask every reviewer
in that case.

| Configured seats | Individual assessments required | Distinct families supporting the same claim |
| --- | --- | --- |
| 3 | 3 | 2 |
| 2 | 2 | 2 |

Collect every assessment before deciding, even if the first two agree. An explicit abstention completes
an assessment without endorsing the claim. A missing reply leaves it pending. Apply bound availability
and recovery rules. If quorum survives but collection cannot finish, report `HALTED (blocked)`.
Degraded quorum never reduces the configured row. Reuse a current assessment once per seat, bound to
its reviewer, verdict key, claim and evidence. Collect only missing or invalidated assessments. Apply
the same rule to new findings from cross-review, recovery, rebuttal or repair before the next panel
decision.

Pass only the scope a majority explicitly supports to Review Fold for admission. Classify a panel
finding as blocking only when a majority also supports that severity. Record the votes, dissent and
evidence for each disposition. Review Fold still checks applicability and proof. Required verification
failures still block on their own evidence. If a binding defect remains established without majority
support, retain its evidence and report `STOPPED (oscillation / policy-split)`. These assessments
neither spend a rebuttal nor grant or withdraw whole-head approval.

## Shared loop rules

- **Admission check:** require `git rev-parse HEAD` to equal `C` and `git status --porcelain` to
  be empty before initial dispatch on `C` and after read-only passes. On every authorized-edit
  return, including a clean tree or validation repair, require `HEAD == C`; if it moved, restore
  `C` and stop as `HALTED (blocked)`. Inspect `git status --porcelain`, `git diff`,
  `git diff --cached`, and untracked files for scope before using the result.
- **Assignment result:** bind the expected response to the assignment before dispatch;
  [non-verdict assignments](#freeze-kickoff-parameters) keep their own formats. An Actuating
  writer, including a writer repairing failed validation, reports the work performed or declined,
  its evidence, and remaining or newly discovered findings; check the report against the
  assignment and actual worktree. No review verdict is required or credited. A rebuttal follows
  its bound reply rule. All roles retain the identity, permission, worktree, and
  [transport checks](references/transports.md#failure-classification).
- **Seat verdict:** every voting pass (including standalone review/edit) is a
  [whole-head voting pass](#freeze-kickoff-parameters) carrying the kickoff-bound review guidance:
  it targets `base_sha..C` with the commit log since `base_sha` (or, when `scope: whole-file` is
  set, every selected file in full at `C` plus that history, empty when `base_sha == C`) and
  returns `APPROVE` (zero `BLOCKING` findings) or `REQUEST_CHANGES`. Findings are **`BLOCKING`**
  (concrete defect, semantic regression, contradiction, broken contract/test, or safety/authority
  violation, with file:line or command evidence) or **`NON-BLOCKING`** (style, nuance, optional
  follow-up); a label alone never resets convergence, and the [Actuating panel](#actuating-panel)
  adjudicates the underlying evidence. Decode whole-head votes only against a nonblank response
  matching the bound convention (verdict consistent with findings) and no blocking `denied_actions`;
  classify unusable output under [transport failures](references/transports.md#failure-classification).
- **Complete inspection:** in standalone runs, review-only included (see
  [complete inspection](references/review-mode.md#complete-inspection)), hold any `APPROVE` or
  `REQUEST_CHANGES` until the response and available session evidence establish complete inspection
  on the current verdict key. Treat disclosed gaps and unverified scope alike, up to the whole
  assignment if coverage is unknown. Preserve and check the findings before deciding on recovery,
  repair or a stop. Never add a held vote to `approved_on_head`, and
  while any active seat's (`active_seats`) vote is held, never report `REVIEWED (read-only)` or
  `CONVERGED`. If a held seat becomes `unavailable` or is substituted under
  [availability rules](#availability-and-degraded-quorum), retain its partial findings and hold on
  its original reviewer key for possible rejoin, and evaluate completion and convergence against
  the remaining `active_seats` (preserving degraded-quorum and fallback convergence when no
  verified blocker is open, subject to the unavailable-objector rule there: an objector that drops
  during pre-rebuttal or rebuttal inspection recovery still stops a convergence run as
  `STOPPED (oscillation / policy-split)`; incomplete inspection alone never removes a seat from
  quorum). Unless the commit path moved the head or a verified blocker on `C` advances an
  edit-authorized run to repair for `C+1`, give that active seat a caller-neutral same-key read-only
  follow-up (no Actuating `review-credit-admission` dependency): deliver the frozen premise
  unchanged and name the omission separately. Resume its isolated session when read-only context
  and prior observations survive; otherwise give a fresh isolated session its own prior result
  separately and have it reread the relevant frozen source, or supply those bytes inline, within
  the original read boundary. Before finishing review-only, tallying approval, or sending a
  `parallel` rebuttal or crediting its reply, require evidence that the deciding session inspected
  the omitted change together with the earlier evidence it affects and reassessed its whole-head
  verdict. If an active seat's required inspection remains incomplete after recovery, stop as
  `HALTED (blocked)`.
- **One review verdict per seat per verdict key.** On an unchanged key, contact a seat again only
  for an action authorized by the bound [Actuating panel](#actuating-panel) or standalone mode, or
  by the shared inspection, validation, breach, and transport recovery rules. Each action retains
  its own authority and limits. After discarded edits, a standalone `serial` read-only re-review
  supplies a missing verdict on clean `C` only when the seat lacked a prior valid current-key
  verdict on clean `C` and its post-edit verdict depended on discarded edits.
- **Restore `C`:** never commit a failed or partial pass's unverified edits. Confirm no seat
  process is still running, save a diagnostic diff to scratch if useful, then recreate the
  worktree at `C` or run `git reset --hard <C>` and `git clean -fdx` **inside the isolated
  worktree only**. The next pass (the next active seat after a mid-pass failure) starts from a
  provably clean tree at `HEAD == C`: no tracked, untracked, or ignored leftovers.
- **Read-only breach:** if the admission check fails after read-only passes, discard that round's
  verdicts, restore `C`, and rerun the round once; a second breach is `HALTED (blocked)`.
- **Oscillation check:** before dispatching a writer and before committing an edit, check whether
  it would revert or re-flip a clause or design already altered in an earlier round of this
  campaign. If so, restore `C` and stop as `STOPPED (oscillation / policy-split)`.
- **Commit path** (every edit pass, after process exit). Bind the standalone report to the exact tree at return.
  1. Discard or repair out-of-scope changes. If that fails, restore `C` and stop as
     `HALTED (blocked)`. If no in-scope diff remains, commit nothing and return on clean `C` as a
     no-change return: standalone convergence credits no approval and applies the declined-edit
     rule; an Actuating panel follows its no-change return. Otherwise apply the oscillation check.
  2. Run required validation. On failure the same seat may repair once within scope and repeat the
     checks. If the failure goes unrepaired or the retry fails, restore `C` and stop as `HALTED (validation-failed)`.
     If validation or a repair modifies files, including generated artifacts, reapply step 1's scope,
     clean-tree, and oscillation checks before step 3. Commit only a tree covered by passing validation.
  3. Commit `C+1` with round and author-model attribution, carrying forward open findings. For an
     [Actuating panel](#actuating-panel), every seat starts pending on the successor; writer
     output is evidence for adjudication and consumes no review verdict. For standalone
     convergence, freeze the successor premise before assigning any author verdict. A report qualifies
     only if unheld, from the same reviewer binding, and backed by complete inspection of the exact
     committed tree in scope. All other frozen inputs must match exactly, including guidance, required
     proof, validation evidence and observation. Allow only the inspected edit and its new commit SHA
     to differ. If it qualifies with zero remaining blockers, initialize
     `approved_on_head = {author}`. If it qualifies with open blockers, initialize `approved_on_head = {}`
     and record `REQUEST_CHANGES` for `author` on `C+1` without another review. Otherwise, including any
     unproved match or changed return tree, initialize `approved_on_head = {}`, record no verdict for
     `author`, and keep `author` pending for review on `C+1`.
- **Standalone findings:** Before selecting a writer or stopping, recheck new and carried findings
  against the resulting tree and current premise, including after cleanup, validation or repair.
  Preserve the original reports. Apply declines only to the same unresolved blocker and reviewer binding.
- **Standalone declined edit:** a seat has declined a blocker once it had edit access and left it
  unresolved after any commit-path discard, whether the blocker was handed to it or its own. Retain
  the blockers and use [writer assignments](#writer-assignments) for the next dispatch or stop.

## Writer assignments

Form pairs of an active reviewer binding and an open finding it has not declined. A decline belongs to
the binding that actually received edit access for that finding. For each remaining pair, verify that
the edit transport can perform the assignment with its required inputs and permissions. A writer-only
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

Assign only verified pairs to the chosen writer. If edit access is held, report `HALTED (blocked)` with
the outstanding finding and missing capability. Resume when that condition changes. If writers are
exhausted, report `STOPPED (oscillation / policy-split)`. The oscillation rules still apply. A
permitted validation retry remains restricted to its original writer.

## Review-only run

Without edit authority, run exactly one round: admit `C` (`parallel` step 1), start with
`approved_on_head = {}`, dispatch all `active_seats` lacking an unheld current-key verdict with
matching complete-inspection evidence on the frozen scope in parallel read-only (never skipping an
author on author-implied credit alone), wait for every seat, and rerun the admission check. Report
every seat's verdict and findings. Completion requires surviving cross-family quorum and unheld
complete inspections for all active seats. A completed round **always** ends as
`REVIEWED (read-only)` even on unanimous approval; it never reports `CONVERGED` and never launches
rebuttals or edits.

## Mode 1: `parallel` (default)

Parallel read-only review, then a single rotating writer. An [Actuating panel](#actuating-panel)
enters steps 1–3 only when its decision selects collection, then returns to that decision. Steps
4–7 govern standalone runs.

1. **Admit `C`.** Run the admission check; required validation must pass on exact `C`, else stop as
   `HALTED (validation-failed)` before any dispatch.
2. **Review.** Dispatch pending seats missing a current-key verdict in parallel and read-only. A
   host seat audits under the same standard.
3. **Admit the round.** Once all attempts finish, rerun the admission check and validate each
   returned verdict before tallying.
4. **Tally.** Add each `APPROVE` not held for inspection to `approved_on_head`. Check every
   `BLOCKING` finding against the actual code and contracts, separating verified defects from false
   positives and policy preferences. Stop if converged.
5. **Rebut.** Never silently overrule an objecting seat. If no verified blocker remains but a seat
   still holds `REQUEST_CHANGES`, send it (once unheld) at most one evidence-backed rebuttal query
   per verdict key. Check findings from every reply, including held replies and inspection follow-ups,
   against the actual code and contracts before recovery or a stop. If any reply establishes a verified
   `BLOCKING` defect (supporting the original objection or surfacing a new defect), proceed to step 6
   even if the original objection was withdrawn. Otherwise recover held replies under complete
   inspection and recheck their findings. Only an explicit, unheld `APPROVE` adds it to `approved_on_head`.
   With no verified blocker, if any seat maintains the objection, answers ambiguously, or triggers the
   [unavailable-objector rule](#availability-and-degraded-quorum) (even during pre-rebuttal or
   rebuttal inspection recovery), preserve the objection and stop as
   `STOPPED (oscillation / policy-split)`. Recheck convergence after rebuttals.
6. **Write.** With verified blockers open, apply the oscillation check and rotate among the
   [eligible writer assignments](#writer-assignments), preferring a reviewer other than `C`'s
   author. Give the **single writer** the explicit in-scope edit grant and its assigned blockers on
   `C`, and label any contested items. Use the same rule to stop when no assignment is executable.
7. **Commit.** For a clean writer return, apply the declined-edit rule and go directly to step 6.
   For edits, take the commit path: loop to step 1 on `C+1` only when it commits an in-scope change;
   if it discards every edit back to clean `C`, credit no approval and treat the return as clean.

## Mode 2: `serial` (opt-in)

For standalone convergence, one seat at a time reviews and may edit directly. An
[Actuating panel](#actuating-panel) serializes the read-only review step instead.
1. **Admit `C`** as in `parallel` step 1.
2. **Pick `S`.** With an open blocker, the declined-edit rule picks the writer. Otherwise stop if
   converged or pick the next active seat missing a current-key verdict, round-robin.
3. **Dispatch `S`.** Grant worktree-confined write access and the
   [explicit in-scope edit grant](references/review-mode.md#review-guidance-and-overrides) with a
   verified edit boundary. Include prior round summaries, open blockers and flagged tradeoffs. The
   seat edits **only for substantive issues** or leaves the tree clean. When collecting a missing
   review, use read-only access if the edit role is held or step 4 requires a read-only re-review.
4. **Admit the pass** once `S`'s process has exited:
   - **Clean + unheld `APPROVE`:** add `S` to `approved_on_head`; if `S` had edit access while open
     blockers remained, apply the declined-edit rule via [writer assignments](#writer-assignments);
     stop if converged. For a clean held `APPROVE`, record any decline immediately from `S`'s edit
     grant and unchanged tree. Hold only approval credit until [complete-inspection](#shared-loop-rules) recovery.
   - **Modified files:** take the commit path (after a read-only pass this is a read-only breach
     instead) and continue from step 1 on `C+1` only when it commits an in-scope change. If it
     discards every edit back to clean `C`, credit no approval from the discarded pass, drop
     findings confined to discarded edits, retain only findings that still apply to clean `C`, and
     apply the declined-edit rule to blockers still open on `C`. Preserve any valid current-key
     verdict `S` already held on clean `C` before that writer pass; leave `S` pending for a
     read-only re-review of clean `C` only if `S` lacked a prior valid current-key verdict on clean
     `C` and its post-edit verdict depended on discarded edits (`APPROVE`, or `REQUEST_CHANGES`
     whose only blockers were discarded).
   - **Clean + `REQUEST_CHANGES`:** do **not** add `S` to `approved_on_head`. A read-only objection
     carries its blockers forward without recording a decline. If `S` had edit access, apply the
     declined-edit rule. Select any next repair through [writer assignments](#writer-assignments).

## Availability and degraded quorum

Classify each seat failure with the table in
[transports](references/transports.md#failure-classification), then:
- **A wait timeout is not a failure:** keep observing the process. Never retry, reset, reassign, or
  mark a seat `unavailable` while its process may still be alive; first confirm it exited, or
  terminate it and confirm exit.
- **Resolve fallback first.** On terminal quota/cap, missing CLI/auth/model, model/effort/boundary
  mismatch, or exhausted transient retry, try only the caller-named fallback for that seat.
  Verify its **model family uniqueness** against every other active voting seat (a fallback sharing
  an already-represented family is ineligible for cross-family voting credit; retain any verified
  findings it surfaced), plus its model, effort, and required filesystem/hook/MCP boundary for the
  voting role before dispatch. A hold confined to the edit role follows
  [writer assignments](#writer-assignments). Mark the seat `unavailable` and recompute quorum
  (`active_seats` and `active_families`) only if no eligible fallback exists or it also fails
  terminally. On activation, record the failed primary (reason, round, `last_reviewed_sha`) and
  substitution in the round table and use the fallback's
  [reviewer binding](#freeze-kickoff-parameters) for every verdict lookup. If it has no matching
  review, it is pending even when its model matches the primary. Return to the bound decision with
  the substitute's own status.
- **Unavailable objector:** in a convergence run where no verified blocker sends `C` to repair, a
  seat left `unavailable` after fallback resolution before an explicit, unheld `APPROVE` withdraws
  its `REQUEST_CHANGES` keeps its objection in the phases scoped below: stop as
  `STOPPED (oscillation / policy-split)`, overriding degraded-quorum `CONVERGED` and
  `HALTED (insufficient quorum)`. Standalone convergence covers pre-rebuttal inspection recovery,
  rebuttal, and rebuttal inspection recovery, so degraded-quorum `CONVERGED` never silently
  overrules an unwithdrawn `REQUEST_CHANGES`. An [Actuating panel](#actuating-panel) covers only
  rebuttal (including rebuttal inspection recovery): losing cross-family quorum during pre-rebuttal
  initial inspection recovery, before the panel decides the finding, halts as
  `HALTED (insufficient quorum)`, preserving findings and resume step. Review-only runs never report
  `STOPPED (oscillation / policy-split)`. They require at least two active seats across at least two
  distinct active model families. Without that quorum, report `HALTED (insufficient quorum)`. With it,
  report `REVIEWED (read-only)` once all active inspections are unheld. In either outcome, disclose
  retained verdicts, findings, and unavailable seats.
- **Degraded quorum:** with `>= 2` active seats across `>= 2` distinct model families, record
  `(seat, reason, round, last_reviewed_sha)`, disclose the degradation immediately, and continue
  under the convergence rule. Single-seat or single-family review is never Consilium convergence.

## Stopping conditions

Always end in one explicit status:
- `CONVERGED (N/N)` — all `N >= 2` configured seats converged on validated `HEAD`.
- `CONVERGED (degraded quorum K/N)` — `K >= 2` active seats converged; name the `N - K` unavailable
  seat(s) and reason. Never report it as `N/N` consensus.
- `REVIEWED (read-only)` — review-only run completed with no edits.
- `STOPPED (oscillation / policy-split)` — in a convergence run, an edit would revert or re-flip an
  earlier round, a seat maintained a contested blocker, an unavailable objector triggered the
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
   published), `base_sha` → `head_sha`, changed files.
2. Round table: round, seat (`model:effort`), session/thread ID, mode, commit SHA, duration,
   verdict (marking author-implied approvals), key findings.
3. Unavailable seats (if any) with exact failure reason and last reviewed SHA.
4. Validation commands run on final `HEAD` (pass/fail/limits) and remaining `NON-BLOCKING` notes or
   escalated tradeoffs.
