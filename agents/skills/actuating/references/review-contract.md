# Static Review Contract

[review-contract.json](review-contract.json) is checked-in policy, not mutable
state. [review-closeout.md](../review-closeout.md) owns standard screening,
initial review waves, convergence and the separate Consilium policy. This
contract owns executor binding, hash formulas, file selection, credit
admission and recovery.

## Binding and owner authority

Read contract and custom instruction sources verbatim without normalization.
Bind `execution_mode` before dispatch: honor an explicit selection (e.g.
`with subagents`), otherwise default by executing harness (`codex` -> `codex`,
`claude-code` -> `claude`, `antigravity` -> `subagents`, other -> `codex`).
Use the executing harness, not inherited parent environment variables.

| Executor | Changeset standard | Execution evidence |
|---|---|---|
| `codex` | Native Codex default review (no custom prompt/argument) | Host-attributed native execution + exact `ExitedReviewMode.review_output` under [cas/reviews.md](../../cas/reviews.md) |
| `claude` | Bundled `/review <standard_level> <base_sha>..HEAD` (no custom prompt) | Pinned session + readback under [cc/SKILL.md](../../cc/SKILL.md): original text for standard; transcript-verified prompt + schema-validated JSON for custom reviews |
| `subagents` | Packaged [Codex rubric](upstream/codex-review-rubric.md) with Actuating precedence | Host-attributed terminal structured output under [subagent-reviews.md](subagent-reviews.md) |

`standard_level` is null outside `claude` mode; in `claude` mode it defaults to
`high` (never the session effort setting) and uses `max` only on explicit request.
Never silently switch executors, mix credit across modes/policies, or represent
one executor's output as another's native review. Resume under the recorded
mode on whichever harness resumes the campaign.

Bind the caller's clean target (default five, explicit higher requests
apply) and scheduling choice. Freeze the exact UTF-8 JSON bytes of the
`review_context` below before each screen or epoch. A screen has no file
assignments. Before opening each epoch, [rank the eligible files](#focused-file-reviews)
and bind the selected files in rank order. Retain the ranking evidence
alongside it. Give the screen and the epoch standard distinct
request IDs and independent executions even on identical inputs.

Set `review_context_digest` to SHA-256 of those bytes and `review_contract_digest`
to SHA-256 of the unchanged [manifest bytes](review-contract.json). Recompute
from the original inputs on resume. Never revise a dispatched inventory in
place. Drain outstanding work before rebinding a changed subject. Preserve
the closeout's screen history across bindings.

```yaml
review_context:
  phase: screen | epoch
  execution_mode: codex | claude | subagents
  standard_level: null | low | medium | high | xhigh | max
  required_consecutive_clean_attempts: 5 | explicit higher integer
  scheduling: parallel | serial
  repository:
  base_sha:
  head_sha:
  target_fingerprint:
  goal:
    objective:
    non_goals: []
    required_observations: []
    compatibility: []
  counterexample_basis_digest:
  counterexample_horizon_complete_for_claims: true | false
  proof_inventory_digest:
  validation_summary:
  publication_observation_ref: null | sha256-digest
  focused_files: []
```

Identity formulas (scope `changeset` requires `focus: null`; `file` requires an
exact `{base_path, head_path}` from frozen `focused_files`):

```text
campaign_id = sha256(
  "actuating-review-campaign/v4" || NUL ||
  repository || NUL || base_sha || NUL || head_sha || NUL ||
  target_fingerprint || NUL || review_contract_digest || NUL ||
  review_context_digest
)
scope_digest = sha256(canonical JSON of {scope, focus})
instruction_digest =
  (execution_mode == codex and scope == changeset and lens_name == standard)
    ? sha256("codex-default-review/v1")
  : (execution_mode == claude and scope == changeset and lens_name == standard)
    ? sha256("claude-code-review/v1:" || standard_level)
    : sha256(exact delivered custom instruction bytes)
request_fingerprint = sha256(
  "actuating-review-request/v5" || NUL ||
  campaign_id || NUL || request_id || NUL || lens_name || NUL ||
  role || NUL || scope_digest || NUL || instruction_digest
)
```

Every **custom** request, including Codex changeset auxiliaries, must give
the reviewer the relevant accepted text or accessible exact ranges, scope,
evidence and material limits, without suggesting a verdict. For a Codex
changeset auxiliary, append the [JSON assignment](subagent-reviews.md#deliver-the-exact-assignment)
to the exact lens bytes separated by two newlines. Keep native Codex and
Claude changeset standards uncustomized. If two Goals look identical to
the reviewer but imply different judgments, which existing inquiry or
independent proof can actually distinguish them? Supply the premise where
permitted and verify access. A digest or repetition cannot convey it. Hold dependent
judgments until supported, including the assigned inquiry if it needed
that premise. Preserve independent findings.

- **`codex` mode:** Bind invocation, exact instructions/absence, native thread
  and root-turn IDs, `ExitedReviewMode.review_output`, and before/after Git
  subject per [cas/reviews.md](../../cas/reviews.md). Process exit, JSONL logs,
  or rendered prose alone are insufficient.
- **`claude` mode:** Follow [cc/SKILL.md](../../cc/SKILL.md) for sandboxed
  launch, pinned session ID, `--head-sha` verification, optional protected
  `--reference-patch` readback, and `--followup` observation recovery (a resumed
  `/review` session sees only the rendered text and supplies supplemental
  inquiry, never a second clean credit). Compose all non-standard reviews
  (auxiliaries and file reviews) per
  [subagent-reviews.md](subagent-reviews.md#deliver-the-exact-assignment) with
  the cc JSON schema; never inject lens/focus text into `/review`.
- **Review entry:** Only a locally proved `reviewable` candidate—satisfying
  [proof acceptance](../construction.md#proof-acceptance), applicable
  [simulation-first proof](../construction.md#simulation-first-correctness),
  and [confirmed-defect re-injection](../counterexamples.md#re-inject-confirmed-defects)—may
  enter screening or review. Discovering missing required pre-review proof
  later requires [entry proof recovery](../review-closeout.md#missing-entry-proof-discovered-later).

## Focused file reviews

Before each epoch, inspect the rename-aware base-to-head inventory via
`git diff --find-renames --numstat -z` and `--name-status -z` plus actual
changed hunks. If the changeset touches at most one logical file, select no
file supplement.

Eligible files are hand-maintained code with significant non-test behavioral,
contract, or structural changes. Exclude dedicated tests, test helpers,
fixtures/snapshots, non-code docs, generated/vendored files, lockfiles, and
binary changes; in mixed source/test files (e.g. Zig inline `test` blocks),
ignore tests, comments, formatting, and mechanical hunks. Rank eligible files
by filtered additions-plus-deletions descending (tie-break by head path, or
base path on deletion) and take up to three.

Each epoch assigns all six lenses independently to each selected file,
alongside the six changeset assignments. Recompute the selection from the full
bound base on every successor and run the complete selected inventory even
when a focal file is unchanged since its previous review. File-omission
comparisons are offline only.

For each ordinary text focal file, capture one full-context `focal_patch` once
under the authorized read-only boundary (`context` >= larger side's line count):

```bash
git diff --no-ext-diff --no-textconv --no-color --full-index --unified="$context" "$base" "$head" -- ":(top,literal)$path"
```

Verify matching paths, modes, blob IDs, and hunk coverage spanning both sides
(for renames, binary content, or unavailable capture, fall back to exact diff
and side reads). Supply the patch text or an immutable readable reference with
its digest in the hashed assignment. In `codex` mode, compose file requests
from [focused-file-review.md](focused-file-review.md), then (for auxiliaries)
the exact checked-in lens bytes, then the JSON assignment, separated by two
newlines. In `claude` and `subagents` modes, use
[subagent-reviews.md](subagent-reviews.md#deliver-the-exact-assignment). File
reviews never advance the changeset standard streak.

## Review-credit admission

Apply the same standards for evidence and adequacy to the
[pre-epoch screen](../review-closeout.md#pre-epoch-screen), using only
`screen_disposition` for its result. Its two-attempt limit governs entry
to the first epoch. It supplies no credit, including on recovery.

At each epoch dispatch retain the request and the owner evidence that
enabled it. Opening the epoch enables the entire frozen initial inventory,
including its own standard. Each eligible result discharges only its own
obligation, once. When the set is empty, all attempts are terminal and
folded, and the head remains valid, enable one fresh standard at a time,
each after the preceding credit, up to the bound target. Recovery can finish
the original obligation. A duplicate, supplement or early dispatch cannot
create a new one. For example, two identical clean replies can leave
different work. A recovered screen still owes the entire initial wave.
The wave's own standard discharges one assignment and can supply clean #1.

Keep four judgments distinct.

- Preserve the original attributed report, including findings, verdict and
  `overall_explanation`. Fold supported findings even from partial, stale
  or ineligible work, reassessing their applicability to the current head.
- Derive **inquiry completion** from authentic, terminal, correctly bound
  evidence of full assigned coverage and reasoning, including supplements.
  Resolve material observation gaps and adjudicate every finding. A verdict
  alone cannot discharge the assignment. A complete inquiry can establish
  a violation and finish with zero credit. Keep the reason in the existing
  `credit_basis`. Track unresolved claims across attempts until `$review-fold`
  disposes of each on evidence. A clean replacement cannot settle one.
- Award **credit** only for a completed inquiry on a still-valid candidate.
  A fully refuted report can pass. Rejection removes all credit while
  preserving completed inquiry on the frozen head.
- Spend that credit toward **convergence** only for the exact obligation
  enabled at dispatch and still valid at adjudication. Only the initial
  changeset standard and distinct serial changeset confirmations advance
  the streak. A late return
  cannot cure an early start. Preserve the evidence, repeat the missing
  inquiry when enabled and reopen dependent work that relied on it.

For epoch requests record `credit_disposition: credit | hold` and a concise
`credit_basis` in the Working Set (absent disposition means `hold`; never infer adequacy from
`clean`, `"patch is correct"`, exit code 0, or confidence scores). Resolve
reported limitations explicitly:

| Limitation disposition | Basis required for credit |
|---|---|
| `recovered` | Missing observation completed and dependent review reasoning reassessed. |
| `covered` | Current exact-subject evidence discharges the obligation (valid only when independent review reasoning did not depend on seeing it). |
| `not-required` | Assigned scope supports the conclusion without this check; no requirement weakened. |
| `unresolved` | Materiality or sufficiency unestablished -> **hold credit**. |

A changeset standard observing only `--stat` or commit messages has an
observation gap. Require full patch inspection and reassessment for credit.
A held epoch obligation pauses dependent advancement. Only a second screen's
observation-only hold may pass into Epoch 1 under the rule above.
Under standard review a material finding means any established violation of
a current binding requirement, regardless of severity or reporter. It
invalidates the candidate and all credit immediately, even if the
report earns no credit. A missing fact holds the dependent inquiry. A
suggested improvement alone does neither.

## Review recovery

Apply the same recovery rules on rejected heads. An outage, exhausted
budget or unavailable executor can [block repair](../review-closeout.md#before-repair).
None discharges an unfinished assignment.

Recover evidenced transient failures automatically without a fixed attempt
count or per-retry approval. Observe possibly live work and collect available
output before replacing it (a wait timeout or compaction is not failure). Prefer
completing missing inquiry over restarting; recover only the affected scope/lens
with identical frozen inputs and credit each obligation at most once.

Use provider retry delays or host-waited exponential backoff with jitter (never
model polling), staggering dispatches during shared outages. Judge continued
recovery by actual failure cause, cumulative spend, and elapsed time—never
treat unknown history as zero spend or enlarge task resource limits and
deadlines. Stop unchanged retries of known non-transient blockers, hold the
affected obligation, and continue independent authorized work.

## Lens ownership

| Lens | Role | Scope | Starting point |
|---|---|---|---|
| `standard` | `standard` | changeset + file | General best judgment (native Codex, Claude `/review`, or pinned rubric + Actuating precedence) |
| `soundness-skeptic` | `auxiliary` | changeset + file | Positive judgment -> weakest necessary premise and supporting evidence |
| `footgun-finder` | `auxiliary` | changeset + file | Reasonable caller expectation vs actual behavior, defaults, partial failure, and bypasses |
| `invariant-ace` | `auxiliary` | changeset + file | Valid admission -> permitted transitions, aliases/interleavings, preservation, and simulator/lifecycle fidelity |
| `complexity-mitigator` | `auxiliary` | changeset + file | Independently maintained truths -> distinct live obligations vs competing owners |
| `fresh-eyes` | `auxiliary` | changeset + file | Accepted outcome -> independent end-to-end reconstruction and introduced obligations |

These are search priorities, not exclusive defect categories or quotas.
Convergence is adversarial falsification evidence, not universal soundness proof.
