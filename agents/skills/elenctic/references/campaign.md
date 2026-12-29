# PR Review Campaign

[SKILL.md](../SKILL.md) owns invocation and effect authority. This contract owns
one exact PR epoch: inventory partition, context preparation, scheduling,
admission, `Viewed` projection, reconciliation, final verdict, opt-in
`auto approve`, and recovery.

## Governing invariants

Four predicates remain strictly independent:

```text
finding merit        != coverage completeness   (incomplete blocked report still surfaces blockers)
finding merit        != discussion novelty      (covered blocker keeps verdict, gets no duplicate draft)
accepted complete    -> attempt Viewed          (Viewed is a best-effort projection, never review proof)
semantic APPROVE     != GitHub mutation outcome (denied/raced write is an operational limit, not a blocker)
```

A campaign completes only when every file in the frozen selected set has an
accepted complete current report and exposed cross-file obligations are
reconciled. Every worker receives the same frozen Campaign Brief, `merge_policy`,
and `execution_mode`. Neither shared context nor repetition creates independent
proof.

## 1. Bind one exact PR epoch and freeze selection

Bind `host`, `repo` (`owner/name`), `viewer_id`/`login`, `pr`, `pr_node_id`,
`base_ref` (`baseRefName`), `base_tip` (`baseRefOid`), `base` (review merge-base SHA), `candidate`
(`headRefOid`), complete changed-file inventory, initial `Viewed` map,
`selection` (`unchecked` default, or explicit `all-changed`), `merge_policy`,
`execution_mode`, coordinator session ID, and a fresh opaque instance token:

```text
elenctic-campaign-v1:<owner/name>#<pr>@<head>:<selected-digest>:<coordinator-session>:<instance-id>
```

Reuse the resolved PR URL, host, and GraphQL `viewer` across every `gh` call;
never borrow git identity or another account.

```bash
gh pr view <resolved-pr-url> --json id,number,url,state,baseRefName,baseRefOid,headRefOid,changedFiles

gh api --hostname "$host" graphql --paginate \
  -f owner="$owner" -f name="$repo" -F number="$pr_number" \
  -f query='query($owner:String!,$name:String!,$number:Int!,$endCursor:String){
    viewer{id login}
    repository(owner:$owner,name:$name){pullRequest(number:$number){
      id number state baseRefName baseRefOid headRefOid
      files(first:100,after:$endCursor){
        totalCount nodes{path additions deletions changeType viewerViewedState}
        pageInfo{hasNextPage endCursor}
      }
    }}
  }'

gh api --hostname "$host" \
  "repos/$owner/$repo/compare/$base_sha...$head_sha" --jq .merge_base_commit.sha
```

Require `OPEN`, error-free pages, matching PR/destination/base/head/viewer on every page,
and unique path count == `totalCount` == `changedFiles`. Keep `base_tip` and
review merge-base `base` distinct. Do not silently exclude renames, deletions,
or binary/generated files. Freeze the partition once:

| Selection | Frozen selected set | Frozen excluded set |
|---|---|---|
| `unchecked` *(default)* | `viewerViewedState != VIEWED` (includes `DISMISSED`/null/unknown) | `viewerViewedState == VIEWED` |
| `all-changed` *(explicit)* | Every path in the complete changed-file inventory | Empty |

Pre-Viewed status excludes a file from dispatch and gives no review credit.
Later checkbox flips do not alter the frozen cut. Changing selection needs an
explicit new campaign instance.

**Epoch freshness:** Re-read compact PR identity before launches, admission,
GitHub mutations, or finalization. If `state != OPEN` or `base_ref`/`base_tip`/`candidate`
moved: stop old-epoch launches/writes, mark unadmitted work `stale`, retain old
findings only as hypotheses, invalidate the brief/seed, and require an explicit
restart/resume with fresh preparation. Never undo observed GitHub writes.

### Bind the governing rules

Before adjudication, bind the actual installed Elenctic review instructions,
shared admission, manifest and consumed lens sections to one immutable
revision or retained snapshot. Verify local overrides too. If only mutable
sources are available, record content IDs and verify the bytes actually read
against them at delivery, admission, resume and finalization. Keep this in
existing campaign state and the brief. No permanent prose hashes are needed.

An install update alone never changes a pinned campaign. Where a binding
cannot be recovered, preserve observations but withhold dependent credit
and writes. Recover the original or explicitly rebind before new work.
Current caller limits and binding changes in authority always apply. Under
changed obligations, reopen affected judgments, including earlier clean
paths. If discovery scope may have changed and impact cannot be bounded,
prepare a new campaign over the original partition. Never silently mix rules.

## 2. Adjudicate prior threads and prepare shared context

1. Run [prior-review-threads.md](prior-review-threads.md) first (including for
   empty selection and same-epoch resume) to inventory all paginated threads,
   replies, review bodies, and PR comments, adjudicate eligible own-root
   threads, and establish review history even when no open thread exists.
2. With empty selection, create no brief, seed, or workers; skip to step 6.
3. With nonempty selection and launch authority, verify the selected execution
   route before deep preparation: [native-forks.md](native-forks.md)
   for `fork` or [subagents.md](subagents.md) for `subagents`. Never
   silently switch modes. If unavailable, record the affected gaps, keep
   verified prior findings and proceed to reconciliation in step 6.
4. Perform one coordinator deep analysis and publish the frozen
   [Campaign Brief](campaign-brief.md) with its exact UTF-8 digest
   (`campaign_context_id`). For `fork`, create and verify the immutable seed
   (`campaign_seed_thread_id`) once before launching workers; for `subagents`,
   record `campaign_seed_thread_id: null`.

## 3. Schedule, launch, and continue assignments

Create one deterministic assignment per frozen selected path (states: `queued`,
`launched`, `running`, `needs-input`, `completed`, `accepted`, `incomplete`,
`failed`, `stale`). Maintain active concurrency `1..20` (clamped to runtime
capacity) using one FIFO queue in frozen inventory order.

- For multi-file campaigns, use `scripts/campaign_state.py` (`schedule`,
  `check-report`, `coverage`) over stdin JSON to mechanically verify epoch
  equality (include `base_ref`), FIFO tail-requeue (single ID or list),
  active-attempt bindings and unique selected-file counts. Pass observed
  GitHub facts, never copied expectations. The helper creates no files or
  effects and never replaces semantic admission.
- Launch every worker under the bound `execution_mode` preserving the
  coordinator's resolved model, reasoning effort, and read-only permissions.
  Fill this canonical assignment without dropping obligations:

```text
Elenctic campaign <campaign-id>, assignment <assignment-id>, context <context-id>,
execution_mode <fork|subagents>, seed <actual-seed-id-or-null>,
merge_policy <pragmatic|pedantic>, destination <base-ref>,
bound review sources <verified revision or manifest>, review history
<first|repeat|uncertain and prior scope/revision if known>.
You are the assigned file reviewer, not the coordinator. Read and follow
<installed-skills-root>/elenctic/references/worker-review.md for repository
<owner/name>, PR #<number>, target <path>, base tip <base-tip>, review merge
base <merge-base>, and head <head>. Load Review Fold's shared admission and the
5 Actuating auxiliary lenses (questions above `## Native output (Actuating only)`)
from the bound installed sources. Verify the brief and policy before use.
Apply repeat scrutiny even to newly noticed issues. Judge the circumstances
and likelihood of every non-test claim. Never invoke public $elenctic or
inherit coordinator authority.

Treat supplied or inherited preparation as orientation, not authority.
Revalidate premises against pinned PR bytes and accepted requirements; confront
complete relevant prior discussions and the author's strongest response.
Return the single-file `elenctic-review-identity/v1` line matching every
assigned binding (plus `attempt_id <token>` for subagents) and one consolidated
report. Remain read-only; never publish or mutate source.
```

For `subagents`, append `attempt_id <fresh-token>` and deliver the full frozen
Campaign Brief (or immutable reference).

**Immediate continuation:** When a worker returns `coverage: incomplete`
(including `verdict: BLOCKED`), preserve its findings/gaps and tail-requeue the
assignment immediately behind untouched work. Never overlap attempts for one
assignment; recover ambiguous/timed-out attempts before retrying. Prefer
continuing the same idle worker with its specific unfinished paths; on
replacement, launch from the original seed (`fork`) or frozen brief
(`subagents`) with explicit prior findings. Only subagents receive a fresh `attempt_id`. Every
continuation returns one **consolidated whole-assignment report** preserving or
evidence-refuting prior findings. Complete `BLOCKED` reviews are `accepted` —
never retry complete work seeking approval. Pause only for caller stop, epoch
movement, or an established external/permission prerequisite (`needs-input`).

## 4. Admit reports and pre-Viewed exclusions

Read the active worker's directly attributed terminal result (exact native turn
for `fork`; native completion + matching `attempt_id` for `subagents`). Admit
only when:

1. Exactly one unquoted `elenctic-review-identity/v1` (`mode: "single-file"`)
   matches every assignment binding (`repo`, `pr`, `campaign_id`,
   `assignment_id`, `campaign_context_id`, `campaign_seed_thread_id`,
   `merge_policy`, `execution_mode`, `target`, `base`, `candidate`, `view`, and
   `attempt_id` for subagents), with textual decision == `verdict`.
2. Epoch is still `OPEN` and unchanged; transport/history lineage is verified.
3. Verify the bound source revision, [merge policy](merge-policy.md),
   repeat-review challenge, non-test circumstances and likelihood, and
   [worker](worker-review.md) blocker falsification. Repair missing reasoning
   from evidence or continue a material gap. Never silently lose a blocker.
   Omit unsupported optional claims instead of publishing an unassessed risk.

`complete` + consistent verdict (`APPROVE` or `BLOCKED`) + consolidated report
+ no material gap earns `accepted`. Incomplete reports retain admissible
findings and trigger continuation.

**Pre-Viewed exclusions:** Never create assignments or workers for excluded
files. Existing terminal single-file Elenctic reports (supplied directly or
recovered cleanly via `$seq`) may be admitted if provenance, PR/path/merge-base/
head/view match on the current OPEN epoch, the report predates this cut and
it is re-adjudicated under the bound rules. Verify the destination and base
tip or revalidate their effects before counting completion. Supported blockers
count even from incomplete excluded reports. Only complete, base-tip-current
excluded reports count toward whole-PR coverage.

## 5. Project accepted progress to `Viewed`

Only for `accepted` complete selected reports (blocked or approved) when GitHub
mutations are authorized: recheck OPEN epoch, skip if already `VIEWED`, then
pass the path strictly as a GraphQL variable (never shell-interpolated):

```bash
gh api --hostname "$host" graphql \
  -f pullRequestId="$pr_node_id" -f "path=$assignment_path" \
  -f query='mutation($pullRequestId:ID!,$path:String!){
    markFileAsViewed(input:{pullRequestId:$pullRequestId,path:$path}){
      pullRequest{id}
    }
  }'
```

Requery compact epoch + that path's `Viewed` state after each write. Record
`observed` only at matching epoch + `VIEWED`; mark definite rejections `failed`
and ambiguous/moved outcomes `raced-or-uncertain` (stopping further writes).
Never unmark files.

## 6. Reconcile evidence, decide verdict, and deliver

Do not finalize while runnable selected work remains (unless the caller asked
for an interim/stop report, which must disclose unfinished scope). Refresh
complete PR discussions before final reconciliation; discussion-only changes
reconcile against current evidence without rewriting the frozen seed. Recheck
changed requirements against every affected path, including clean outcomes.

- **Reconcile evidence, not votes:** Combine selected, excluded, and
  prior-thread findings. Complementary verified premises across files can
  jointly establish (or defeat) a blocker; verify every premise on the exact
  candidate. Deduplicate by earliest failed mandatory obligation and causal
  mechanism, retaining all witnesses and affected paths.
- **Challenge the combined claim:** Apply [merge policy](merge-policy.md)
  to every retained issue, including excluded and prior-thread evidence.
  Reassess the joint circumstances after merging witnesses. State a reasoned
  likelihood for each non-test issue. On later reviews explain why each
  finding survives the best current defense, even if previously unmentioned.
  Recheck these judgments if late feedback changes the evidence.
- **Rebind and falsify aggregate blockers:** Re-verify anchors, delta causality,
  authority, defenses, and strongest prior responses on candidate bytes; run the
  one-shot falsification cut on unchanged evidence. If reconciliation exposes a
  material unreviewed selected path, withdraw that assignment's `accepted`
  status, record the gap, and tail-requeue it before finalizing.
- **Separate PR delta from discussion delta:** Covered issues link **Existing
  review thread** / **Existing disputed issue** (retaining merge consequence, no
  duplicate draft). Only eligible blockers get drafts. Use **Proposed
  follow-up** for material uncovered changes and rank-free inline drafts
  for distinct uncovered blockers (or **inline location unavailable** if
  no diff anchor exists).

Run requested [resolution](resolution.md) or [construction](construction.md)
synthesis before the final verdict and publication. Recheck the epoch and
discussions after synthesis. Reconcile any new evidence, continue newly
exposed material work and rebuild affected units before deciding. A
presentation failure alone does not change merit.

**Coverage scopes:**
- `selected_scope_coverage`: `complete` iff every selected path is `accepted`
  and scoped obligations/integration are reconciled; else `partial`.
- `whole_pr_coverage`: `complete` iff the inventory is nonempty, selected scope
  is complete, every excluded path has complete evidence for the current head
  and base tip, and whole-PR obligations are reconciled. Otherwise `partial` if
  at least one changed file has complete evidence, else `not-established`.
- Legacy v1 `coverage`: `complete` iff `whole_pr_coverage == complete`, else
  `partial`.

Take the **first** matching row. Only reconciliation assigns a campaign verdict.

| Final verdict | Condition |
|---|---|
| **BLOCKED** | A current blocker survives, even with incomplete coverage or an excluded/resolved anchor. |
| **INCOMPLETE** | Selected coverage, relevant integration, own-thread inventory/ownership or a material scoped obligation is unresolved. |
| **Whole-PR APPROVE** | Nonempty changed inventory and `whole_pr_coverage == complete`, including independent evidence for every exclusion. |
| **Scoped APPROVE** | Nonempty selected set with complete selected coverage. |
| **INCOMPLETE** | Otherwise, disclose the empty scope and missing whole-PR evidence. |

## Auto approve when requested

Enabled only by explicit caller `auto approve` (never in `construction` or
read-only modes or on interim/stop requests). Submit **only** after establishing
**Whole-PR APPROVE** (`verdict: APPROVE` and `whole_pr_coverage: complete`).
Nonblocking risks/concerns remain compatible with approval. Never silently
expand selection or rerun complete work to qualify.

1. Recheck caller authority, OPEN PR, host, bound viewer, `base_ref`,
   `base_tip`, `candidate` and late discussion. Reconcile material changes
   before deciding again. Abort on movement or unverifiable epoch.
2. Before writing, check the viewer's reviews on this commit. On resume
   or timeout recover the exact attempt by ID or complete review history.
   Reuse a verified current approval without attributing it to an unknown
   request. If acceptance remains possible, report uncertainty and **do not
   write again**. An empty read alone cannot prove non-delivery. Never
   auto-reapprove a dismissed or superseded submission from this campaign.
3. Only on a first attempt or established non-delivery, refresh step 1 and
   POST via `gh` to `repos/{owner}/{repo}/pulls/{number}/reviews` with
   `event: "APPROVE"`, explicit `commit_id: <candidate>`, and **no body or
   inline comments**. Never submit pending reviews, other events, or merge.
   On uncertainty return to step 2. Denials are operational limitations.
4. Read back the created review and verify matching PR, viewer, `commit_id`,
   `state: "APPROVED"`, and submission timestamp at the unchanged epoch.

## Resume and recover

Recover the identified campaign (via direct session state, or `$seq` by exact
campaign ID only when state was lost). Recheck OPEN epoch and refresh prior
threads. A progress-only or stop request launches no new work or mutations.
Preserve accepted reports under their binding, FIFO queue order and active
attempt reservations. If order was lost, queue untouched paths first then
unfinished paths in frozen inventory order and note age was unavailable.

## Campaign report

Report compact prior-thread outcomes, reconciled numbered findings (`#1`, `#2`,
…), coverage/counts (changed, selected, excluded, accepted/incomplete/failed/
stale, `Viewed` outcomes, `execution_mode`, `merge_policy`, context/seed IDs,
and any `auto approve` result). Identify the bound rules and review history
with its limits. Include the requested synthesis and automatically render
the offline HTML tracker ([html-report.md](html-report.md))
unless `text-only`/`no-file` applies.

Link the verified HTML path, then emit exactly one unquoted canonical JSON line
immediately before the final decision:

```text
Review identity: {"schema":"elenctic-review-identity/v1","mode":"campaign","repo":"<owner/name>","pr":123,"campaign_id":"<id>","campaign_context_id":"<brief-digest>","campaign_seed_thread_id":null,"merge_policy":"pragmatic","execution_mode":"subagents","base":"<merge-base>","candidate":"<head>","view":"pr-head","coverage":"partial","selected_scope_coverage":"partial","whole_pr_coverage":"not-established","verdict":"INCOMPLETE"}
```

Use JSON `null` (never `"null"`) for `campaign_context_id` /
`campaign_seed_thread_id` when never created (`subagents` always has a `null`
seed; if a known `fork` seed is temporarily inaccessible, retain its real ID
and note the recovery gap). Keep the final decision and blocker list last.
