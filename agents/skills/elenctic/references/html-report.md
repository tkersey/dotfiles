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

**Historical files.** Standalone HTML remains readable offline. To regenerate
an archived combined report or a v1 record predating explicit modes, use the
matching original JSON and the archived Elenctic renderer **and template**
from `tkersey/dotfiles` commit `2b75eac9077b033cb975db91fac75f4f3de0567f`.
Run the same regeneration command above from that trusted snapshot, retaining
the original output path and namespace. Back up the page and export progress
first. Never infer missing modes, promote historical coverage to current
credit, or use this exception to create a new campaign.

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
      "detail": "<evidence, authority, impact, counter-case, circumstances and likelihood for non-test claims, prior review comparison when applicable, limits>",
      "required_outcome": "<minimum obligation or optional follow-up>",
      "draft": "<eligible rank-free comment/follow-up for merge-blocker only; omit otherwise>",
      "sources": [{ "label": "Existing review thread", "url": "<verified https URL>" }]
    }
  ]
}
```

- **Strict identity keys:** Both campaign (`elenctic-review-identity/v1`) and
  feedback-only construction (`elenctic-construction-identity/v1`, `mode:
  "analysis"`, fields: `schema`, `mode`, `repo`, `pr`, `analysis_id`,
  `merge_policy`, `base`, `candidate`, `view`) reject extra/unknown keys and
  worker-only bindings. `merge_policy` (`pragmatic` | `pedantic`) is always
  required; `execution_mode` (`fork` | `subagents`) is required on campaigns
  and forbidden on feedback-only analyses.
- **Approval** requires complete selected-scope coverage and at least one
  changed file with complete evidence. A scoped `APPROVE` can have partial
  whole-PR coverage. No `APPROVE` can have `not-established` coverage.
- **Dispositions & fingerprints:** Exactly `merge-blocker`, `risk`, `concern`
  (`[]` when zero findings). Only `merge-blocker` may carry `draft`. Include the
  necessary circumstances and reasoned likelihood for **each non-test claim**
  in `detail` and the original `report_text`. On later reviews preserve the
  comparison that justified retaining each finding, including test findings.
  This evidence travels with the finding into copied handoffs. Grouping and
  numbering never reset checks. Changed evidence reopens a check with its
  notes intact. Same-path regeneration recognizes a prior source-order
  fingerprint only after verifying the earlier body and its equivalence
  under canonical source sorting.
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
findings), copyable drafts and evidence-bound handoffs (preserving `Merge
policy`, `Execution`, and optionality), and print support.

Autosave merges the latest readable progress in this `report_key` namespace,
including findings absent from an older view. It skips unreadable stores,
warns about gaps, verifies writes by readback, and falls back from
`localStorage` to `sessionStorage` or an explicit unsaved warning.
Concurrent browser writes are not atomic. Export only this report's findings.
**Save portable copy** embeds the report and current handling state (preserving
unacknowledged changed-finding warnings) into a standalone HTML file for
retention outside OS temp directories; **Export/Import progress** validates the
matching `report_key` and merges newer per-finding edits safely.
