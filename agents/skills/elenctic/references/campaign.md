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
`base_tip` (`baseRefOid`), `base` (review merge-base SHA), `candidate`
(`headRefOid`), complete changed-file inventory, initial `Viewed` map,
`selection` (`unchecked` default, or explicit `all-changed`), `merge_policy`,
`execution_mode`, coordinator session ID, and a fresh opaque instance token:

```text
elenctic-campaign-v1:<owner/name>#<pr>@<head>:<selected-digest>:<coordinator-session>:<instance-id>
```

Reuse the resolved PR URL, host, and GraphQL `viewer` across every `gh` call;
never borrow git identity or another account.

```bash
gh pr view <resolved-pr-url> --json id,number,url,state,baseRefOid,headRefOid,changedFiles

gh api --hostname "$host" graphql --paginate \
  -f owner="$owner" -f name="$repo" -F number="$pr_number" \
  -f query='query($owner:String!,$name:String!,$number:Int!,$endCursor:String){
    viewer{id login}
    repository(owner:$owner,name:$name){pullRequest(number:$number){
      id number state baseRefOid headRefOid
      files(first:100,after:$endCursor){
        totalCount nodes{path additions deletions changeType viewerViewedState}
        pageInfo{hasNextPage endCursor}
      }
    }}
  }'

gh api --hostname "$host" \
  "repos/$owner/$repo/compare/$base_sha...$head_sha" --jq .merge_base_commit.sha
```

Require `OPEN`, error-free pages, matching PR/base/head/viewer on every page,
and unique path count == `totalCount` == `changedFiles`. Keep `base_tip` and
review merge-base `base` distinct. Do not silently exclude renames, deletions,
or binary/generated files. Freeze the partition once:

| Selection | Frozen selected set | Frozen excluded set |
|---|---|---|
| `unchecked` *(default)* | `viewerViewedState != VIEWED` (includes `DISMISSED`/null/unknown) | `viewerViewedState == VIEWED` |
| `all-changed` *(explicit)* | Every path in the complete changed-file inventory | Empty |

Pre-Viewed exclusions are user-owned scope exclusions, never Elenctic-reviewed
or clean. Later UI checkbox flips do not alter the frozen cut; changing
selection needs an explicit new campaign instance.

**Epoch freshness:** Re-read compact PR identity before launches, admission,
GitHub mutations, or finalization. If `state != OPEN` or `base_tip`/`candidate`
moved: stop old-epoch launches/writes, mark unadmitted work `stale`, retain old
findings only as hypotheses, invalidate the brief/seed, and require an explicit
restart/resume with fresh preparation. Never undo observed GitHub writes.

## 2. Adjudicate prior threads and prepare shared context

1. Run [prior-review-threads.md](prior-review-threads.md) first (including for
   empty selection and same-epoch resume) to inventory all paginated threads,
   replies, review bodies, and PR comments, adjudicate eligible own-root
   threads, and build the discussion index.
2. With empty selection, create no brief, seed, or workers; skip to step 6.
3. With nonempty selection and launch authority, verify the selected execution
   route before deep preparation: [native-forks.md](native-forks.md)
   for `fork` or [subagents.md](subagents.md) for `subagents`. Never
   silently switch modes; if unavailable, report `INCOMPLETE` while preserving
   prior-thread findings.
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
  equality, FIFO tail-requeue (single ID or list), active-attempt bindings, and
  unique selected-file counts. Pass observed GitHub facts, never copied
  expectations; the helper creates no files or effects and never replaces
  semantic admission.
- Launch every worker under the bound `execution_mode` preserving the
  coordinator's resolved model, reasoning effort, and read-only permissions.
  Fill this canonical assignment without dropping obligations:

```text
Elenctic campaign <campaign-id>, assignment <assignment-id>, context <context-id>,
execution_mode <fork|subagents>, seed <actual-seed-id-or-null>,
merge_policy <pragmatic|pedantic>.
You are the assigned file reviewer, not the coordinator. Read and follow
<installed-skills-root>/elenctic/references/worker-review.md for repository
<owner/name>, PR #<number>, target <path>, base tip <base-tip>, review merge
base <merge-base>, and head <head>. Load Review Fold's shared admission and the
5 Actuating auxiliary lenses (questions above `## Native output (Actuating only)`)
from the installed skills root. Do not invoke public $elenctic or inherit
coordinator authority.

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
(`subagents`) with a fresh `attempt_id` and explicit prior findings. Every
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
3. Semantic admission passes [merge-policy.md](merge-policy.md) and
   [worker-review.md](worker-review.md) blocker falsification.

`complete` + consistent verdict (`APPROVE` or `BLOCKED`) + consolidated report
+ no material gap earns `accepted`. Incomplete reports retain admissible
findings and trigger continuation.

**Pre-Viewed exclusions:** Never create assignments or workers for excluded
files. Existing terminal single-file Elenctic reports (supplied directly or
recovered cleanly via `$seq`) may be admitted if provenance, PR/path/merge-base/
head/view match on the current OPEN epoch and they are re-adjudicated under the
current `merge_policy`. Supported blockers count even from incomplete excluded
reports; only complete, base-tip-current excluded reports count toward whole-PR
coverage.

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
reconcile against current evidence without rewriting the frozen seed.

- **Reconcile evidence, not votes:** Combine selected, excluded, and
  prior-thread findings. Complementary verified premises across files can
  jointly establish (or defeat) a blocker; verify every premise on the exact
  candidate. Deduplicate by earliest failed mandatory obligation and causal
  mechanism, retaining all witnesses and affected paths.
- **Rebind and falsify aggregate blockers:** Re-verify anchors, delta causality,
  authority, defenses, and strongest prior responses on candidate bytes; run the
  one-shot falsification cut on unchanged evidence. If reconciliation exposes a
  material unreviewed selected path, withdraw that assignment's `accepted`
  status, record the gap, and tail-requeue it before finalizing.
- **Separate PR delta from discussion delta:** Covered issues link **Existing
  review thread** / **Existing disputed issue** (retaining merge consequence, no
  duplicate draft); material uncovered changes get a **Proposed follow-up**;
  distinct uncovered blockers get rank-free inline drafts (or **inline location
  unavailable** if no diff anchor exists).

**Coverage scopes:**
- `selected_scope_coverage`: `complete` iff every selected path is `accepted`
  and scoped obligations/integration are reconciled; else `partial`.
- `whole_pr_coverage`: `complete` iff `selected_scope_coverage == complete`,
  every excluded path has complete current-head base-tip-current evidence, and
  whole-PR obligations are reconciled; `partial` if at least one changed file
  has complete evidence; else `not-established`.
- Legacy v1 `coverage`: `complete` iff `whole_pr_coverage == complete`, else
  `partial`.

| Final verdict | Condition |
|---|---|
| **BLOCKED** | >= 1 retained merge blocker survives aggregate falsification (even if other files are incomplete or the anchor is excluded/resolved). |
| **INCOMPLETE** | No surviving blocker, but selected coverage, relevant integration, own-thread inventory/ownership, or a material scoped obligation is unresolved. |
| **Scoped APPROVE** | `selected_scope_coverage == complete`, no surviving blocker, no decision-limiting thread gap, but `whole_pr_coverage != complete`. |
| **Whole-PR APPROVE** | Scoped APPROVE conditions hold **and** `whole_pr_coverage == complete`. Never grant vacuous approval for an empty selection without complete evidence for every excluded file. |

## Auto approve when requested

Enabled only by explicit caller `auto approve` (never in `construction` or
read-only modes). Submit **only** after normal finalization establishes
**Whole-PR APPROVE** (`verdict: APPROVE` and `whole_pr_coverage: complete`).
Nonblocking risks/concerns remain compatible with approval. Never silently
expand selection or rerun complete work to qualify.

1. Recheck OPEN PR, host, bound viewer, `base_tip`, `candidate`, and late
   discussion. Abort on movement or unverifiable epoch.
2. POST via `gh` to `repos/{owner}/{repo}/pulls/{number}/reviews` with
   `event: "APPROVE"`, explicit `commit_id: <candidate>`, and **no body or
   inline comments**. Never submit pending reviews, other events, or merge.
3. Read back the created review and verify matching PR, viewer, `commit_id`,
   `state: "APPROVED"`, and submission timestamp at the unchanged epoch.
4. On resume or ambiguous timeout, inspect current reviews for that viewer +
   `commit_id` before any retry; reuse an existing verified approval without
   duplicating, never auto-reapprove a dismissed/superseded review, and report
   permission/self-review denials as operational limits (not code blockers).

## Resume and recover

Recover the identified campaign (via direct session state, or `$seq` by exact
campaign ID only when state was lost). Recheck OPEN epoch and refresh prior
threads. Preserve accepted reports, FIFO queue order (if order was lost, queue
untouched paths first then unfinished paths in frozen inventory order and note
age was unavailable), and active attempt reservations.

## Campaign report

Report compact prior-thread outcomes, reconciled numbered findings (`#1`, `#2`,
…), coverage/counts (changed, selected, excluded, accepted/incomplete/failed/
stale, `Viewed` outcomes, `execution_mode`, `merge_policy`, context/seed IDs,
and any `auto approve` result). Run `resolution` ([resolution.md](resolution.md))
or `construction` ([construction.md](construction.md)) synthesis when selected,
then automatically render the offline HTML tracker ([html-report.md](html-report.md))
unless `text-only`/`no-file` applies.

Link the verified HTML path, then emit exactly one unquoted canonical JSON line
immediately before the final decision:

```text
Review identity: {"schema":"elenctic-review-identity/v1","mode":"campaign","repo":"<owner/name>","pr":123,"campaign_id":"<id>","campaign_context_id":"<brief-digest-or-null>","campaign_seed_thread_id":"<seed-id-or-null>","merge_policy":"pragmatic","execution_mode":"subagents","base":"<merge-base>","candidate":"<head>","view":"pr-head","coverage":"partial","selected_scope_coverage":"partial","whole_pr_coverage":"not-established","verdict":"INCOMPLETE"}
```

Use JSON `null` (never `"null"`) for `campaign_context_id` /
`campaign_seed_thread_id` when never created (`subagents` always has a `null`
seed; if a known `fork` seed is temporarily inaccessible, retain its real ID
and note the recovery gap). Keep the final decision and blocker list last.
