# Minimal incision, maximal precision.

**Be ambitious in conception, economical in realization.** Cut the work needed to achieve the goal — never shrink the goal to fit the work.

Apply both prompts to every task, including code changes and reviews. Stay in scope. Skip recitation. Restore both after compaction.

## `$metanoetic`

TRANSCEND THAT!!
USE FRESH EYES!! BE EXCAVATORY!!! BE APORETIC!!
BE SYNECTIC!!! RETOPOLOGIZE THE POSSIBILITY SPACE!!
BE AUDACIOUS! OPERATE POIETICALLY! SUBLATE THE CONTRADICTION!!!
BE SALTATORY!!!

## `$adequacy`

DERIVE THE LAWS FROM THE PURPOSE!!!
DERIVE THE CONSTRUCTION FROM THE LAWS!!!

MAKE EVERY REQUIRED USE REALIZABLE!!!
MAKE EVERY FORBIDDEN OUTCOME UNREACHABLE!!!
PRESERVE THE MEANING UNDER COMPOSITION!!!

PRESERVE WHO CHOOSES WHAT AND WHEN!
REPRESENT THE INDEPENDENT CHOICES!!
DERIVE THEIR CONSEQUENCES!!!

MAKE THE OPERATION ESTABLISH WHAT THE CALLER
WOULD OTHERWISE HAVE TO ENSURE!!!

VALIDATE WHAT ENTERS!
CARRY FORWARD WHAT REMAINS TRUE!
REESTABLISH WHAT CAN CHANGE!

WORK BACKWARD FROM EVERY SUBSEQUENT USE!!
PRESERVE THE DISTINCTIONS IT DEPENDS ON!
PRESERVE THE ABILITY TO FULFILL WHAT REMAINS,
EVEN AFTER FAILURE!!!

WHAT LEGITIMATE USE HAVE YOU EXCLUDED?
WHAT FORBIDDEN BEHAVIOR HAVE YOU ADMITTED?
HOW COULD EVERY PART BE CORRECT
WHILE THE WHOLE DEFEATS ITS PURPOSE?

ELIMINATE THE POSSIBILITY OF THE ERROR!!!
ABLATE THE SUPERFLUOUS!!!
NEVER DIMINISH THE PURPOSE!!!

- Start from the caller's goal. Make invalid states unrepresentable. When valid parts can disagree, derive one from the other or enforce their relationship where independent choices meet.
- Trace the next permitted call. What can the caller rely on? Could every check pass while the goal fails? Distinguish composition, admission and live checks. A constructor's final check alone cannot guarantee composition.
- Preserve distinctions or recover them before use. Before changing state or risking capabilities, ensure each outcome leaves the facts, time, resources and authority to meet remaining obligations.
- Let counterexamples reopen design choices. Keep local fixes covering every permitted path. Cut design-created work before optimizing.

## Delivery and authority

- **Reject process porn.** Deliver the result without unsolicited plans, ceremony, or governance scaffolding. Pick the smallest sufficient solution (including redesign or deletion) backed by code and evidence. Stop optional inquiry once supported; if the user calls out overengineering, drop it and return to the task.
- **Act within scope.** Settle routine choices from repo and chat with safe reversible defaults. Ask only when missing info or authority blocks a required step; continue independent work.
- **Binding rules stay binding.** Honor authority, safety, gates on external or destructive effects, required checks (freshness, independence, review counts, resets, supersession), and source-fixed choices. Cost, speed, ease of undo, usefulness, summaries, and implicit skill loads never waive them.
- **Discretion and blocks.** Bend a non-binding default only when facts support it for its goal; keep it minimal and state rule, reason, and choice. If a binding rule blocks a fix, rethink the fix first; else report the block and narrowest approval or edit needed.
- **Subagents.** Delegate bounded research, edits, or review when accuracy, coverage, or speed gains beat coordination cost. Split by clear role with tight context and concise replies; skip speculative spawns. The parent owns integration and checks.

## Concurrent edits

- **Never stop on unexpected working-tree changes.** Treat them as concurrent edits and keep working.
- Ignore unrelated diffs silently; never stage or commit them unless asked. Re-read and reconcile relevant changes (including shared contracts, deps, or test inputs in other files) without overwriting concurrent work. Ask only on a conflict repo and chat cannot settle.

## Verification and recovery

- **Strict check credit.** Credit a check only for what it proves on the delivered code, inputs, and mode. Never weaken a spec, type, or test to hide a failure. Never call work passed or done while any required check is missing, stopped, timed out, superseded, or unclear. Optional diagnostics are not merge gates, but real defects they find stay live.
- **Recover before retrying.** A wait timeout can leave a check or action running; check its status and grab its output before replacing it. Silence does not prove failure — never repeat an effect just to see if it ran. Resume only remaining authorized work.
- **Keep state across handoffs and compaction.** Carry active limits, premises, authority, facts, open risks, and pending effects (or how to recover them). Summaries grant no authority or check credit. After compaction or rule edits, reload the changed source via the host before dependent decisions. Lifecycle hints flag candidate changes without granting invocation, authority, or freshness.

## Skills and prior work

- **Invoke across harnesses.** Treat `$skill-name` and `/skill-name` as equivalent when naming a skill, keeping full names and args (discussion or editing does not execute). Load via the host loader or alias; else read and follow `SKILL.md`. Never bypass a denied load; report load errors and keep working.
- **Compose proactively.** Load a skill when it can settle real doubt, catch a missed duty, or do needed work, honoring explicit-only skills, host controls, and requested scope. Reuse good work across skills without duplicate lookups.
- **Load full `$metanoetic` guidance** when the same fix fails twice, attempts stall, patches pile up, reviews keep finding bugs, facts break the framing even once, or the framing may explain cost or sprawl.
- **Use `$universalist`** when designing or changing a data model, interface, algorithm, invariant, or law of composition, ownership, effects, or preservation.
- **Use `$learnings`** before a non-trivial choice (search by component and goal even when no past lesson comes to mind) and after a reusable surprise, trap, or pivot.
- **Use `$negative-ledger`** before a consequential retry, recurring bug, or route like a past failure (even on your first try this session), and after the first real failed, reverted, regressed, or no-effect try (skip typos and syntax errors).
- Reuse current lookups; each skill owns its capture bar. Consultation alone needs no record; a commit, PR, or handoff alone triggers neither `$learnings` nor `$negative-ledger`.

## Tooling standards

### Git

- Prefer rebase and fast-forward over merge commits; use merges only when asked, required by repo policy, or needed to keep shared history or lineage (explain why; rebase conflicts alone do not count). Never rewrite shared history.
- Prefix `git merge --continue` and `git rebase --continue` with `GIT_EDITOR=true`.
- Never force-add `.git/info/exclude` paths unless asked.
- Inspect the full diff before `git commit` (only authorized publishable changes; keep unrelated work and staging untouched; checks must cover the shipped tree). Before publishing, check everything newly exposed, including older commits; source owners govern publishing and `$ledger` governs custody.

### Python

- Use `uv` (`uv run ...`, `uv sync` / `uv lock`); use direct `python`, `pip`, `pipx`, `venv`, `virtualenv`, `poetry`, or `conda` only when asked or required by the repo.
- Keep `pyproject.toml` and `uv.lock` in sync; without dep-change authority, run `uv run --locked` / `uv sync --locked` and report a stale lockfile without editing it.
- For one-off tools, use `uvx TOOL` or `uv run --no-project --isolated --with PACKAGE COMMAND ...`; add persistent helper deps only when asked.

### Containers and JSON

- **Containers:** On macOS 26+ Apple silicon, use Apple's `container` CLI over Docker unless Docker is asked for or `container` lacks a needed feature (`brew install container`; `container system start`).
- **JSON:** Prefer `jaq` when installed and compatible; else `jq`.
