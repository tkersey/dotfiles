---
name: consilium
description: >-
  Explicit-only cross-model PR review and convergence via `$consilium`: rotate
  up to 3 model families (host plus installed peer CLIs) in an isolated
  worktree until active seats approve the same validated commit. Supports
  parallel read-only review with a rotating writer (default) or serial
  direct-edit, and continues at disclosed 2/3 quorum if a seat hits quota
  limits. Never merges; not for single-model review (`$cas`, `$cc`, `$elenctic`).
---

# Consilium

Orchestrate independent, cross-family review and convergence on a branch or PR
so distinct model families audit the same validated commit SHA before merge.
The invoking host acts as orchestrator (and normally holds one seat); peer
models run through their native CLIs (`claude`, `codex`, `agy`).

## Invocation and authority

- **Explicit-only:** activate only when explicitly requested (`$consilium` /
  `/consilium`). Never auto-trigger implicitly; multi-model `xhigh` runs are
  expensive in time and quota.
- **Edit authority:** authorize writer/serial edits only when the request grants
  edit permission (e.g., "converge", "make desired changes", "fix findings").
  For read-only / review-only requests, run one parallel review round and stop
  with `REVIEWED (read-only)`.
- **Single source of mutations:** the parent orchestrator exclusively owns
  worktree creation/cleanup, `git commit`, validation runs, `git push`, and PR
  publication. Worker sessions never commit, push, call `gh`, or touch files
  outside the assigned isolated worktree.
- **Publication and merge:** delegate PR creation/updates to [Ship](../ship/SKILL.md)
  (resolved through the host, or its host-selected alias when `ship` is reserved) only when targeting or
  updating a PR. Never merge; landing requires explicit merge intent via `$land`.
- **Credit boundary:** Consilium convergence is cross-family evidence, **not**
  Actuating review credit. Do not mint, transfer, or forge Actuating closure
  receipts or bypass `$cas` / `$cc` single-model review rules.

## Freeze kickoff parameters

Establish these before Round 1:

1. **Subject:** repository, remote, base ref and immutable `base_sha`, head
   branch and initial `head_sha`, and allowed file scope (default: files in the
   PR/task). Verify `git merge-base --is-ancestor <base_sha> <head_sha>`.
2. **Goal type** *(include explicitly in every seat prompt)*:
   - `preservation` — keep existing semantic/behavioral obligations intact while
     refactoring, tightening, or hardening.
   - `policy-change` — evaluate against the stated PR goal rather than treating
     intentional divergence from base as a regression.
   - `mixed` — name which contracts stay frozen and which behavior intentionally changes.
3. **Mode:** `parallel` *(default)* or `serial` *(opt-in)*.
4. **Seats (`2` or `3`, default `3`):** ordered list of `(cli, model, effort)`.
   Default is the invoking host plus the other installed peer CLIs. Resolve and
   pin explicit `model` and `effort` for every external seat before dispatch;
   label any non-explicit disk default as configured rather than requested. Never
   hardcode stale version strings as immutable policy.
5. **Edit-round cap:** default **`3` edit commits** (caller-configurable).
6. **Required validation:** the exact test/lint/build/structural commands that
   must pass on each commit before reviewers inspect it.

## Isolated workspace and logs

- Always operate in a clean **isolated `git worktree`** (critical for repos
  symlinked into `$HOME`, and keeps the primary working tree untouched).
- If the target branch is already checked out elsewhere (`git worktree list`),
  do not touch dirty files; check out a detached worktree at `head_sha` and
  update the branch ref explicitly only when fast-forward and safe (otherwise
  report and ask).
- Store per-round prompts, raw JSON/JSONL outputs, and stderr logs in a private
  scratch directory. Never commit or publish secrets, tokens, raw transcripts,
  or private reasoning payloads.
- Remove the temporary worktree after pushing and PR readback (preserving the
  branch ref). If stopping with unpushed or unmerged local commits, keep the
  branch/worktree state intact and report its exact path and SHA.

## Dispatching seats

Read [transports](references/transports.md) before launching external peer CLIs
for verified flags, effort pinning, read-only vs edit sandboxing, and quota-error
detection.

Always start each review or edit pass in a **fresh session** so seats evaluate
the exact frozen SHA without stale anchoring. Verify actual reported model
metadata in the returned JSON where the CLI exposes it.

Initialize `approved_on_head`:
- If initial `head_sha` was authored by a current active seat in this task, set
  `approved_on_head = {that_seat}`.
- Otherwise (pre-existing human or external commit), set `approved_on_head = {}`
  so every active seat reviews it.
- On resumption against an **unchanged** `(base_sha, head_sha, goal_type)` tuple,
  reuse still-valid verdicts from seats matching the same `(model, effort)` — do
  not re-review an unchanged SHA.

## Mode 1: `parallel` (default)

Single writer plus parallel read-only review:

1. Verify current `HEAD` (`C`) is clean and passes required validation checks.
2. Dispatch all active seats **not** in `approved_on_head` **in parallel,
   read-only** against `base_sha..C` (when the invoking host is a non-author
   seat, it audits `base_sha..C` under the same `BLOCKING` / `NON-BLOCKING`
   standard). Include the commit log since `base_sha`,
   goal type, allowed scope, and require each seat to return:
   - Verdict: `APPROVE` (zero `BLOCKING` findings) or `REQUEST_CHANGES`.
   - Findings tagged **`BLOCKING`** (concrete defect, semantic regression,
     contradiction, broken contract/test, or safety/authority violation, each
     with file:line or command evidence) vs **`NON-BLOCKING`** (style, nuance,
     optional follow-up; never resets convergence).
3. After all active reviewers finish (or are classified unavailable below),
   confirm the worktree is still clean — read-only reviewers must never mutate
   tracked files.
4. Add each reviewer returning `APPROVE` to `approved_on_head`. If
   `approved_on_head` equals all active seats (with `>= 2` active seats), stop
   as converged on `C`.
5. Otherwise, check each `BLOCKING` finding against actual code and contracts:
   - Separate verified defects from false positives or disputed policy preferences.
   - Never silently overrule an objecting seat to claim consensus. If no
     `BLOCKING` finding holds, either send one evidence-backed rebuttal query
     to the objecting seat on `C` or stop as `STOPPED (oscillation / policy-split)`.
   - If edit authority is absent, stop as `REVIEWED (read-only)`.
   - If the edit-round cap is reached, stop as `STOPPED (round-cap)`.
6. Rotate to the **next active seat** (preferring a seat other than `C`'s author)
   as the **single writer**. Give it `C`, the consolidated accepted `BLOCKING`
   findings from all reviewers in the round, and note any contested items.
7. After the writer finishes:
   - Inspect `git status` and `git diff` to verify edits stay inside scope.
   - If the writer exited cleanly without changes, do not fabricate a commit;
     report the unresolved blocker and stop.
   - Run required validation checks. If checks fail, let the writer repair once
     (within scope) or discard/halt as `HALTED (validation-failed)`.
   - Commit `C+1` with clear round and author-model attribution, set
     `approved_on_head = {writer}`, and loop to Step 1.

## Mode 2: `serial` (opt-in)

Rotating direct-edit passes (one seat reviews and edits at a time):

1. Verify current `HEAD` (`C`) is clean and passes required validation checks.
2. Pick the next active seat `S` not in `approved_on_head` in round-robin order.
3. Dispatch `S` against `base_sha..C`.
   - While edit commits are **below** the edit-round cap, grant write access
     confined to the isolated worktree (no `git commit`, `git push`, `gh`, or
     out-of-scope edits). Pass prior round summaries and flagged tradeoffs,
     instructing `S` to edit **only for substantive issues** (no pure style
     churn) or leave the tree clean and return `APPROVE`.
   - Once the edit-round cap is **reached**, dispatch remaining unapproved seats
     **read-only** so they can still confirm `APPROVE` without leaving
     uncommittable edits.
4. Inspect `git status` and `git diff`:
   - **Clean + `APPROVE`:** add `S` to `approved_on_head`. If `approved_on_head`
     equals all active seats (with `>= 2` active seats), stop as converged on `C`.
   - **Modified files:** verify the edit-round cap allows a new commit (a
     read-only pass must never mutate files), verify edits stay in scope, run
     required validation checks, commit `C+1` with round/author attribution,
     reset `approved_on_head = {S}`, and continue rotating.
   - **Clean + `REQUEST_CHANGES`:** do not add `S` to `approved_on_head`; if the
     edit-round cap is reached, stop as `STOPPED (round-cap)`. Otherwise pass
     its blocking findings to the next seat or escalate if unresolved.

## Quota limits and degraded quorum

Seats may hit weekly caps, rate limits, or auth/availability failures at kickoff
or mid-run. Handle unavailability explicitly:

- **Classify the failure:**
  - *Quota / weekly cap / rate limit:* HTTP 429, usage/credit-exhausted, or
    weekly-limit error. Mark seat `unavailable` immediately (do not burn retry loops).
  - *Missing binary / auth / unavailable model:* mark seat `unavailable`.
  - *Transient error (network blip, crash, timeout without quota message):* allow
    at most **one** clean retry writing to fresh output files before marking
    `unavailable`.
  - *Tool/sandbox permission denial:* not a quota limit; adjust only authorized
    read/worktree flags or report the blocker.
- **No silent downgrade:** never substitute a different model or lower reasoning
  effort unless the user explicitly specified an allowed fallback.
- **Partial edits on mid-run failure:** if a writer/serial seat fails after
  modifying files, do not commit unverified partial edits. Save the diff to
  scratch if useful for diagnostics, reset the isolated worktree to committed
  `HEAD`, and re-assign the pass to an active seat.
- **Quorum rules:**
  - **`>= 2` active seats remain (e.g., 2 of 3):** record `(seat, reason, round,
    last_reviewed_sha)`, disclose the degradation immediately, and continue
    converging among the remaining active seats.
  - **`< 2` active seats remain:** halt immediately (`HALTED (insufficient quorum)`).
    Single-seat self-review is not Consilium convergence.
- **Seat rejoin:** on a later run against the same unchanged `(base_sha, head_sha,
  goal_type)` once limits reset, run only the returning seat and reuse valid
  verdicts from already-approved seats to upgrade `2/3` to `3/3`.

## Stopping conditions

Always end in one explicit status:

- `CONVERGED (N/N)` — all `N` configured seats (`N >= 2`) approved exact validated `HEAD`.
- `CONVERGED (degraded quorum K/N)` — all `K` active seats (`K >= 2`) approved
  exact validated `HEAD`; explicitly name the `N - K` unavailable seat(s) and reason.
  Never report a degraded quorum as full `N/N` consensus.
- `REVIEWED (read-only)` — review-only run completed with no edits.
- `STOPPED (round-cap)` — hit edit-round limit before agreement; list open `BLOCKING` items.
- `STOPPED (oscillation / policy-split)` — same clause or design flipped twice,
  or seats disagree on a non-defect policy judgment; present concise Option A vs
  Option B choices for the user.
- `HALTED (insufficient quorum | validation-failed | blocked)` — report exact
  blocker, last validated SHA, completed verdicts, and resume step.

## Publication and output

When publishing to a PR, follow [Ship](../ship/SKILL.md) (update only inside
`<!-- ship-proof:start -->` / `<!-- ship-proof:end -->`, assign new PRs to `@me`,
and verify live readback). Record degraded quorum and unrun evaluations candidly
in the proof block.

Report concisely:
1. Final status (`CONVERGED`, `STOPPED`, `HALTED`, or `REVIEWED`), PR link (if
   applicable), exact `base_sha` → `head_sha`, and changed files.
2. Compact round table: round, seat (`model:effort`), session/thread ID, mode
   (read-only / edit), commit SHA, duration, verdict, and key findings or edits.
3. Unavailable seats (if any) with exact failure reason and last reviewed SHA.
4. Validation commands run on final `HEAD` (pass/fail/limits) and remaining
   `NON-BLOCKING` notes or escalated tradeoffs.
