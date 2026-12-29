# PR Feedback to Construction Proposals

Proposal-only composition with the installed **`$actuating analyze`** — not
another reviewer, patch scheduler, or fix loop. [SKILL.md](../SKILL.md) enforces
construction's strict **no-GitHub-mutation** and **no-source-edit** boundary
(including when fresh review was requested via `review for construction`). Never
invoke bare `$actuating`, `implement`, `review-closeout`, `$ship`, native
reviews, or corpus capture through this route.

## 1. Select evidence before campaign preflight

Apply [merge-policy.md](merge-policy.md) to every claim. Challenge
[verification changes](worker-review.md#4-engineering-obligations) in scope.
Preserve likelihood or test evidence and any comparison with earlier reviews
through proposals and handoffs.

- **Campaign-backed:** Reuse an explicitly supplied Elenctic campaign's full
  reconciled findings (or run an ordinary campaign first under construction's
  no-GitHub-mutation limit only when the caller explicitly asks for a fresh
  review such as `review for construction`). Preserve its campaign identity,
  verdict, coverage, and `merge_policy`.
- **Feedback-only (`for construction` without an existing campaign):** Resolve
  the unique `OPEN` PR, bind `repo`, `pr`, `base_ref`, `base_tip`, `base` (merge base),
  `candidate` (head), `merge_policy` (`pragmatic` default, or explicit
  `pedantic`), and a fresh opaque `analysis_id`. Discover complete paginated
  review threads, replies, review bodies, and PR comments per
  [prior-review-threads.md](prior-review-threads.md) (read-only: no resolution
  mutations, `Viewed`, brief, seed, or file workers). Read current code and
  unchanged causal dependencies needed to adjudicate the feedback without
  widening into an unrequested whole-PR audit. Use
  `elenctic-construction-identity/v1` (`mode: "analysis"`) — never invent
  campaign provenance, file coverage, or a review verdict.

## 2. Compose once with installed `$actuating analyze`

Resolve `$actuating` and its dependencies from the installed skills root (never
the reviewed repo). Follow `$actuating`'s `analyze` route with
`corpus_write_authorized: false` on every `$review-fold` handoff. Supply full
evidence — obligations, non-goals, compatibility, exact candidate, findings,
prior discussions, author rebuttals, `merge_policy`, and verification (never
lossy comment drafts alone).

- `$review-fold` owns law authority (`entailed`, `strengthening`, `preference`,
  `new-requirement`, `underdetermined`) and disposition (`accepted`, `rejected`,
  `follow-up`, `blocked`). Verification adequacy remains mandatory in both
  modes; additional constructional adequacy is a pre-merge commitment in
  `pedantic` and practical-liability-gated in `pragmatic`.
- `$actuating analyze` owns causal explanation and smallest adequate
  construction; `$glaze`, `$metanoetic`, `$universalist`, and **Reduce**
  participate only through Actuating's own triggers (do not run
  `resolution.md`'s Glaze/Metanoetic pass first). A local fix, deletion, or
  adequate incumbent can be the right answer. Preserve each distinction
  still required, including gains in the proposed change, and allow
  variations the contract leaves free.
- Preserve every substantive feedback item in `adjudications`, including
  `rejected` items (`finding_ids: []`) — never launder rejected comments into
  fake findings or turn optional work into blockers. If analysis uncovers
  counterevidence changing a campaign finding, reconcile it before regenerating
  proposals. Reconcile substantive source items in the discussion index with
  adjudication references, including split claims, superseded items and
  rejections. A complete finding list cannot establish complete feedback.
  Name any unaccounted source and withhold a complete synthesis until resolved.

## 3. Deliver code-bound proposal units

Reuse [resolution.md](resolution.md)'s canonical finding numbers (`#1`, `#2`,
…), stable `R1`-style units, lossless membership, per-finding
`completion_checks`, and acyclic `depends_on`. Check all selected units
together and record one `compatibility` judgment for conflicts/ownership/
migrations. Each unit carries one `proposal`:

| Status | Required fields & rules |
|---|---|
| `proposed` | Concrete `changes` (`path` repo-relative, `symbol`, explicit `change`), `mechanism`, `exclusion_argument`, `preserve`, `migration`, `retirements`, `verification` (distinguishing executed vs. planned), and `limits`. Generic advice like "centralize ownership" is insufficient. |
| `preserve-incumbent` | Decisive `reason` (no `changes`); cannot discharge a retained merge blocker. |
| `unresolved` | `reason` naming the missing decision/evidence and next discriminator (no `changes`). |
| `obstructed` | `reason` stating the claim-scoped obstruction and reopening condition under Actuating's rules (no `changes`). |

A proposal is neither an implemented fix nor an elimination proof. If Actuating
or required evidence is unavailable, deliver all original findings/adjudications
with `{"status":"unavailable","reason":"...","adjudications":[...]}`.

## 4. Recovery and delivery

On initial analysis and resume, recheck the OPEN PR, destination, base tip,
merge base, head and relevant full discussions before synthesis and delivery.
Refresh affected judgments and proposals after material discussion edits.
If freshness is unavailable, disclose the last verified revision and gap.
Withhold current recommendations for affected work. Preserve historical
evidence on epoch movement. Rebind on explicit restart/resume with a fresh
identity and handling namespace, also required for a policy change.

Never backfill a missing `base_ref` on an earlier v1 identity. Keep the
archive separate. For feedback-only continuation rebind and re-adjudicate
current feedback under a fresh analysis ID. For supplied campaigns apply
[campaign recovery](campaign.md#resume-and-recover) without initiating a
fresh review unless requested.

Otherwise retain the identity, numbering and report path. Render the shared
[HTML workspace](html-report.md) unless `text-only`/`no-file` applies.
Feedback-only analysis ends with its scoped judgment and open decisions,
never a campaign verdict.
