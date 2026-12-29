# Interactive Local Findings Report

Automatically render one self-contained offline HTML handling workspace for
every bound campaign or construction analysis (including `BLOCKED`, `APPROVE`,
`INCOMPLETE`, empty-selection, and capability-obstructed outcomes), unless the
caller requested `text-only` / `no HTML report` / `no-file`. Presentation never
changes review evidence, verdict, coverage, or GitHub state.

## 1. Render and regenerate atomically

Serialize the reconciled, sanitized report JSON to private scratch and run:

```bash
# Initial render (creates private 0700 temp dir + 0600 report.html):
uv run --no-project python <installed-skills-root>/elenctic/scripts/report.py \
  --input <private-report.json>

# Same-campaign regeneration (reuses exact path & validates report_key + finding_numbers):
uv run --no-project python <installed-skills-root>/elenctic/scripts/report.py \
  --input <private-report.json> --output <existing-report.html>
```

Never write reports or scratch JSON into the reviewed repository, commit them,
start a server, or open a browser without separate authority. Verify the
returned path exists before linking it; report render failures as a delivery
limitation alongside the full textual report.

**Archives.** Keep every tracker predating `base_ref` available offline.
Back up the page and export progress, including notes, before regeneration.
Run the command above with the original JSON, path and matching trusted
renderer **and template**. For campaigns and feedback analyses from before
PR #539 (including explicit modes), combined reports and pre-mode records,
use `tkersey/dotfiles` at `2b75eac9077b033cb975db91fac75f4f3de0567f`.
For interim builds use the producing revision, such as
`ee14a220f09ede50a885ea236652ae81784265f0`. If the matching inputs or
tools are unavailable, keep the archive as is.

Archive regeneration starts no campaign and grants no current review credit.
Never infer missing modes or a destination from today's PR. Use a separate
path and handling key for current work. Import old progress only into its
matching archive. A checkmark cannot prove a fix. For live recovery follow
[campaign](campaign.md#resume-and-recover) or
[construction](construction.md#4-recovery-and-delivery) rules.

## 2. Input schema (`elenctic-report/v1`)

```json
{
  "schema": "elenctic-report/v1",
  "workflow": "comments",
  "identity": {
    "schema": "elenctic-review-identity/v1",
    "mode": "campaign",
    "repo": "<owner/name>",
    "pr": 123,
    "campaign_id": "<campaign-id>",
    "campaign_context_id": "<brief-digest>",
    "campaign_seed_thread_id": null,
    "merge_policy": "pragmatic",
    "execution_mode": "subagents",
    "base_ref": "<base-ref>",
    "base": "<merge-base-sha>",
    "candidate": "<head-sha>",
    "view": "pr-head",
    "coverage": "partial",
    "selected_scope_coverage": "complete",
    "whole_pr_coverage": "partial",
    "verdict": "BLOCKED"
  },
  "title": "<PR title>",
  "pr_url": "<verified https PR URL>",
  "generated_at": "<ISO-8601 timestamp>",
  "summary": "<concise conclusion and scope>",
  "coverage_note": "<coverage, exclusions, checks, and material gaps>",
  "report_text": "<complete sanitized textual report, prior-thread outcomes, any groups, and identity>",
  "finding_numbers": { "f-stable-token": 1 },
  "findings": [
    {
      "id": "f-stable-token",
      "number": 1,
      "disposition": "merge-blocker",
      "title": "<finding title>",
      "location": "<causal anchor, affected path, view>",
      "detail": "<evidence, authority, impact, counter-case, merge-policy reasoning, limits>",
      "required_outcome": "<minimum obligation or optional follow-up>",
      "draft": "<eligible rank-free comment/follow-up for merge-blocker only; omit otherwise>",
      "sources": [{ "label": "Existing review thread", "url": "<verified https URL>" }]
    }
  ]
}
```

For feedback-only construction set `workflow` to `"construction"` and include
the `construction` result below. Replace the entire `identity` with an object
like this one using the bound analysis values.

<!-- example: feedback identity -->
```json
{
  "schema": "elenctic-construction-identity/v1",
  "mode": "analysis",
  "repo": "example/service",
  "pr": 42,
  "analysis_id": "analysis-73f1",
  "merge_policy": "pragmatic",
  "base_ref": "release/3",
  "base": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "candidate": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
  "view": "pr-head"
}
```

- Use exactly the keys shown for each identity. Both require `merge_policy`
  (`pragmatic` | `pedantic`). Campaigns require `execution_mode` (`fork` |
  `subagents`). Feedback-only analyses forbid it.
- **Approval** requires complete selected-scope coverage and at least one
  changed file with complete evidence. A scoped `APPROVE` can have partial
  whole-PR coverage. No `APPROVE` can have `not-established` coverage.
- **Dispositions & fingerprints:** Exactly `merge-blocker`, `risk`, `concern`
  (`[]` when zero findings). Only `merge-blocker` may carry `draft`. Preserve
  [merge-policy.md](merge-policy.md) reasoning in `detail`, `report_text` and
  copied handoffs. Include likelihood and its basis for every non-test claim
  and the prior comparison (or unavailable baseline) for every finding on a
  repeat review. Sources are sorted canonically before hashing `fingerprint`.
  Numbering, workflow, and grouping never reset checks, while changed evidence
  reopens a check with its notes intact. `base_ref` is part of both campaign and
  analysis identities and `report_key`.
- **Stable numbers:** `resolution` and `construction` require canonical
  positive integer `number`s (supplied directly or recovered via
  `finding_numbers` / same-path history). Renumbering and reusing retired
  numbers are rejected.
- **`workflow: "resolution"`** adds `"resolution": {"status":"complete","groups":[...]}`
  (lossless partition with `R1`-style `id`, `title`, `finding_ids`, `rationale`,
  `objective`, per-member `completion_checks`, acyclic `depends_on`) or
  `{"status":"unavailable","reason":"..."}`.
- **`workflow: "construction"`** adds `"construction": {"status":"complete","compatibility":"...","adjudications":[...],"groups":[...]}`
  (each group adds `proposal`: `proposed` with repo-relative `changes` +
  `mechanism`/`exclusion_argument`/`preserve`/`migration`/`retirements`/
  `verification`/`limits`, or `preserve-incumbent`/`unresolved`/`obstructed`
  with `reason`; `adjudications` accounts for every retained finding plus
  rejected feedback with valid `law_authority`/`disposition` pairs) or
  `{"status":"unavailable","reason":"...","adjudications":[...]}`.

All text fields are plain text (never inject HTML/JS, secrets, or raw
transcripts); only credential-free `http(s)` URLs are permitted.

## 3. Browser persistence and portable export

The generated HTML works completely offline (`Content-Security-Policy:
default-src 'none'; connect-src 'none'`), offering disposition/status filters,
search, per-finding checkboxes and notes, view switching (grouped vs. original
findings), copyable drafts and print support. Keep `Destination`, `Merge
policy`, `Execution` where applicable, and optionality in copied handoffs.
In the handoff header, give `Destination` as one JSON string so a reader can
distinguish punctuation inside the branch name from surrounding prose.

Autosave merges the latest readable progress in this `report_key` namespace,
including findings absent from an older view. It skips unreadable stores,
warns about gaps, verifies writes by readback, and falls back from
`localStorage` to `sessionStorage` or an explicit unsaved warning.
The live save outcome is `Autosaved`, `Session storage only`, or `Not saved`.
Use `Last edit: Not saved` only for a failed edit. Replace that outcome on
recovery in the open report. Keep the explanation and portable-copy advice
separate so they can be rephrased and reordered. A read warning can coexist
with a successful save to another store.
Concurrent browser writes are not atomic. Export only this report's findings.
**Save portable copy** embeds the report and current handling state (preserving
unacknowledged changed-finding warnings) into a standalone HTML file for
retention outside OS temp directories; **Export/Import progress** validates the
matching `report_key` and merges newer per-finding edits safely.
