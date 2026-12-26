# Skill decision-history evidence

Load within [authoring.md](../authoring.md) only when `$tune` needs a bounded
historical check of intended-versus-observed skill activation or route choices.
For multi-arm eval attribution, grader audits, or iterative prompt/skill eval
campaigns, hand off directly to [`$cybernating`](../../cybernating/SKILL.md).

## Separate activation, influence, and causality

Never collapse these levels:

```text
mention != activation
activation != decision influence
decision influence != outcome causality
successful outcome != skill effectiveness
```

Rank available evidence honestly (strongest first):
1. Controlled source contrast (isolated behavioral comparison via `$cybernating`).
2. Explicit skill use + contract-aligned route change vs. observable baseline.
3. Attributed self-report tying the skill to a decision (testimony, not causal proof).
4. Skill use + downstream outcome without route attribution (association only).
5. Raw mention or co-occurrence (candidate signal only).

Classify observed decision effects cleanly: `explicit-route-change`,
`prevented-action`, `narrowed-scope`, `added-or-changed-proof`,
`escalated-or-blocked`, `reinforced-existing-choice`, `no-visible-delta`,
`contrary-to-contract`, `trigger-missed`, `false-activation`,
`ceremonial-activation`, or `unknown`. Ceremonial activation (loaded with zero
consequential route/proof delta) is a gap only when recurrent or costly.

## Canonical Seq audit (`seq 1.10.0+`)

Use [`$seq`](../../seq/SKILL.md) with Tune's passive definition
`<tune-skill-root>/definitions/seq/skill-decision-audit.json` across the actual
harness corpus (`--source all` covers Codex, Claude Code, Antigravity, Pi, and
OpenCode, or select a specific `--source` / `--root` / `--path`):

```bash
# Cross-harness history scan (bind exact current session ID to exclude self)
seq observe \
  --definition "$tune_root/definitions/seq/skill-decision-audit.json" \
  --projection evidence \
  --source all \
  --last 30d \
  --repo "$repo_path" \
  --param exclude_session_id="$current_session_id" \
  --param needle="$skill_name" \
  --format json

# Tool lifecycle matches (summaries by default; use tools-raw only when safe & needed)
seq observe \
  --definition "$tune_root/definitions/seq/skill-decision-audit.json" \
  --projection tools \
  --source all \
  --last 30d \
  --repo "$repo_path" \
  --param exclude_session_id="$current_session_id" \
  --param needle="$skill_or_tool_pattern" \
  --format json

# Single known session (intentional empty exclusion; disclose inclusion)
seq observe \
  --definition "$tune_root/definitions/seq/skill-decision-audit.json" \
  --projection evidence \
  --path "$session_file" \
  --param exclude_session_id= \
  --param needle="$skill_name" \
  --format json
```

Record exact selectors, corpus limitations, parser warnings, and exclusion
status (when current session identity is unavailable—e.g., OpenCode's
file-level ID—report exclusion as unresolved). Classify each returned row
explicitly (`user activation`, `injected skill`, `file read`, `route statement`,
`raw mention`); wrapper exit zero never proves inner success or user-visible
effect.

## Episode synthesis

For each material episode, retain `session_id`, `trigger`, `activation_evidence`,
`selected_route`, observed `rejected_routes`, `decision_effect`,
`evidence_strength`, `downstream`, and `counterevidence`—never inventing
unobserved alternatives.

Before proposing an edit, check:
- Would the action plausibly have happened without the skill?
- Did the skill change the route or merely narrate it?
- What denominator and counterexamples bound the claim?

Produce at most **one dominant expected delta** per cycle, or stop with
`no-change`. Keep source conflicts explicit.
