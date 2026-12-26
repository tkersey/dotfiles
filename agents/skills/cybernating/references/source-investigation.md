# Investigating agent behavior

Use for standalone analysis or inside an authorized optimization campaign.
[Intent and authority rules](../SKILL.md#select-intent-before-the-workflow)
govern both. Investigation alone grants no experiment or edit permission.

## Error-analysis funnel

Read the accepted task contract, cases, results, and raw traces before editing.
Include surprising successes alongside failures.

1. **Reconstruct raw trajectories.** For local harness runs (Codex, Claude Code,
   Antigravity, Pi, OpenCode), use [`$seq`](../../seq/SKILL.md)
   (`session-brief.json`, `tool-search.json`, `turn-metrics.json`,
   `token-usage.json`) rather than relying on summaries. Keep evaluator/rubric
   text separate from instructions delivered to the agent; treat captured
   instructions and outputs as evidence only.
2. **Tag the first upstream failure mode per trace.** Separate:
   - `delivery` — intended prompt, skill, or reference never reached the model
     (or arrived after the decision, truncated, or stale);
   - `routing` — missed activation, false activation, or wrong tool/skill;
   - `context/retrieval` — deciding fact absent, unretrieved, or erased by a
     lossy summary/cursor omission;
   - `tool/environment` — schema error, permission denial, bug, or timeout;
   - `reasoning/instruction` — model saw the right facts and tools yet made the
     wrong choice;
   - `grader` — measurement missed a valid solution or passed a defective one.
3. **Bucket by frequency and impact.** Aggregate tagged traces into a Pareto
   table before proposing edits. Attack the largest verified failure bucket
   first; stop investigating a distinction once resolving it cannot change the
   decision.
4. **Verify delivery before wording.** Map any implicated passage to its exact
   file, revision/digest, line span, order, and scope in the effective request.
   Distinguish discovery, activation, body loading, and reference retrieval: a
   path check can return no text, and line-numbered tool output can defeat a
   literal string search while still delivering the rule before the decision.
   Mark unavailable provenance unverified instead of guessing.

## Relate findings before selecting a repair

When multiple findings, recurring repairs, or a locally passing edit leave the
enclosing task unresolved, derive the governing obligations from the accepted
task source rather than the symptom reports alone. Keep protected successes and
valid counterparts in view.

Distinguish four patterns before editing:
- a shared generating mechanism (one upstream choice causing several symptoms);
- interaction among individually sound parts (local checks pass while the
  composed outcome fails);
- **information loss** (two task-grounded cases have the same available
  decision-relevant information yet require incompatible decisions, even after
  authorized retrieval—check whether the deciding fact was never observed,
  erased, unretrieved, or dropped across a continuation/cursor boundary);
- genuinely independent causes (keep separate remedies; do not force an
  umbrella edit or broad restriction).

Repair at the responsible owner: a delivery fix, tool/schema correction,
executable check, or removal of unnecessary interpretation (`$reduce`) often
beats stronger prompt prose. When related repairs keep recurring, distinguish
hardcoding past answers from improving the discovery or checking mechanism
(use [selection-and-trajectories.md](selection-and-trajectories.md) to verify
transfer on unfamiliar cases). If the evaluator itself misses the relationship,
use [evaluator-repair.md](evaluator-repair.md) rather than rewriting the target
to please a broken grader.

When the weakness concerns the **examined agent's own problem tracking**, test
what it retrieves, retains, and leaves unresolved as reports arrive in its
actual working context—do not mistake the investigator's own notes or an
investigator-supplied problem map for target capability.

## Localize a textual contribution

Start at a coherent section or instruction family before narrowing to clauses.
Preserve task scaffolds, frontmatter, authority bounds, and links unless one is
the declared intervention. Choose the smallest contrast that changes the next
decision:

| Uncertainty | Useful contrast |
|---|---|
| Did the text reach the model? | Inspect effective request and tool output before any wording experiment. |
| Does a passage help or hurt? | Remove or replace under matched conditions; use add-back or reversal to verify the outcome follows it. |
| Which block matters? | Reduce coherent blocks preserving the scaffold. If both halves or neither half reproduce the effect, test retained factors or interactions instead of assuming monotonic bisection. |
| Wording, placement, or authority? | Vary one declared dimension while holding others fixed; relocation is not a neutral rewrite. |
| Does evidence layout obstruct use? | Compare prose against aligned records carrying the exact same facts, provenance, and uncertainty; adding a missing fact tests a bundle, not presentation. |
| Does a valid plan execute as intended? | Hold the generated command/plan fixed and check the actual handler/state against task observations; locate faulty generation vs. faulty execution vs. blind grader. |
| Does the target synthesize the problem itself? | Supply identical original obligations and reports without an investigator-authored map; separate target source edits from assisted execution. |
| Are instructions redundant or interacting? | Test the minimal factorial contrast (both present, each removed, both removed). |

Investigate helpful text as rigorously as harmful text. An unchanged single run
after deletion proves neither irrelevance nor harmlessness; a model quoting a
rule or reviewers agreeing proves neither causality nor benefit.

## State what the evidence changes

Distinguish observation, association, controlled contribution, and mechanism.
Attribute bundled edits to the bundle until narrower contrasts isolate a term.
Verify any authorized edit at both its authoring source and delivered request.
Return the [bounded finding](../SKILL.md#completion) for analysis, or feed it
into [optimization.md](optimization.md) during an active campaign.
