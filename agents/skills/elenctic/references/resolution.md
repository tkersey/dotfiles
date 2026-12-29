# Numbered Findings and Resolution Units

Coordinator-only post-adjudication presentation — not a second review lane,
worker task, or fix loop. [SKILL.md](../SKILL.md) owns selecting `comments`
(default) vs. `for resolution` (`workflow: "resolution"`). Switching output
workflows preserves the campaign's epoch, selection, coverage, `merge_policy`,
and review evidence.

## 1. Bind stable canonical finding numbers

After reconciliation, falsification, discussion-delta comparison, and eligible
draft derivation, assign one permanent positive integer (`#1`, `#2`, …) to each
retained finding's opaque ID (starting in blocker/risk/concern order on first
assignment). Preserve each finding's likelihood or test counterfactual and any
repeat-review comparison even when several findings share a repair.

- Preserve established ID→number mappings across regenerations regardless of
  sorting, grouping, line shifts, or edits; never derive numbers from array
  positions.
- Assign new findings numbers strictly greater than the highest ever assigned
  in this campaign; never recycle withdrawn numbers. Retain the `finding_numbers`
  map across regenerations (`scripts/report.py` merges same-path history and
  rejects renumbering or reuse).
- Use explicit `#2`, `#5`, `#8` references in headings, blocker indices, HTML
  cards, and group handoffs — never inside the rank-free proposed inline
  comment body.

In `comments` workflow, stop here and proceed directly to HTML/text delivery.

## 2. Synthesize work units with `$glaze` then `$metanoetic`

In `resolution` workflow with at least one retained finding, load and apply the
installed **`$glaze`** skill, then the installed **`$metanoetic`** skill from
the installed skills root (never lookalikes in the reviewed repo; apply each
canonical passage verbatim without copying it into Elenctic or substituting a
summary). Supply full reconciled findings, source evidence, counter-cases,
obligations, non-goals, compatibility constraints, eligible drafts, and the
bound `merge_policy`.

Ask: **What coherent changes satisfy these findings without defaulting to one
patch per comment, preserving an unnecessary design, or demanding an
unjustified rewrite?** Group by concrete shared resolution objective (missing
guarantee, competing owners, coupled transition, or coordinated compatibility
change) — never by shared file/topic alone. Local fixes and singletons are
valid.

## 3. Emit a lossless grouping

Partition **every** retained finding (including draftless blockers and
nonblocking risks/concerns) into exactly one `R1`-style unit:

- Required fields per unit: stable `id` (`R1`, `R2`, …), `title`, `finding_ids`,
  `rationale`, `objective` (explicitly preserving optionality of nonblocking
  members), per-member `completion_checks`, and acyclic `depends_on` (only real
  coordination dependencies). Keep every affected distinction in the
  completion checks, including when a single repair covers several.
- Group progress is derived solely from per-finding checkboxes; a shared group
  never turns optional findings into merge blockers.
- Synthesis cannot silently reject or reclassify findings. If synthesis uncovers
  new counterevidence or an unreviewed path, return it to ordinary
  reconciliation/continuation before rebuilding affected units.
- With zero retained findings, emit `{"status":"complete","groups":[]}` without
  invoking helpers (not vacuous approval). If either helper is unreadable, keep
  all original findings and emit `{"status":"unavailable","reason":"..."}`.

Recheck exact PR epoch and discussions before delivery. Deliver the full
original numbered findings/drafts alongside the `R1` units in both terminal
output and the HTML report before the canonical identity and final decision.
