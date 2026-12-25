# Static Review Contract

[review-contract.json](review-contract.json) is checked-in policy, not mutable
state. [review-closeout.md](../review-closeout.md) owns the Adaptive Funnel
(Stage 1 fast gate → Stage 2 targeted wide wave → Stage 3 convergence) and
Consilium closeout. This contract owns executor binding, hash formulas, file
ranking/stability filtering, credit admission, and recovery.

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

Canonical ephemeral `review_context`:

```yaml
review_context:
  execution_mode: codex | claude | subagents
  standard_level: null | low | medium | high | xhigh | max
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
  enter Stage 1. Discovering missing required pre-review proof later invalidates
  prior credit.

## Focused file reviews

Before Stage 2 dispatch, inspect the rename-aware base-to-head inventory via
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

- **Epoch 1:** Dispatch the 3 file-local lenses (`standard`, `footgun-finder`,
  `invariant-ace`) for each selected file (the 5 auxiliaries cover the full
  changeset).
- **Epoch 2+ (change-scoped stability filter):** Re-rank from the full bound
  base, then omit a ranked file **only** when pre-dispatch evidence establishes
  all four conditions since its last adequate review:
  1. `prior_adequate`: all prior lenses for this file were adequate;
  2. `behavior_stable`: supported behavior (including failure/recovery) is unchanged;
  3. `dependencies_stable`: callers, callees, data, and contracts still justify prior reasoning (identical file bytes alone are insufficient);
  4. `material_risk: false`: no elevated risk of silent wrong answers, lost state, false success, or recurring failures.
  Any unknown (`null`) keeps the file.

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

Adjudicate every full review result (findings, verdict, and `overall_explanation`)
against its assigned scope and current evidence before crediting:

```text
authentic current result + no unresolved entailed findings + adequate inquiry
  for the assigned obligation -> credit; otherwise -> hold
```

Record `credit_disposition: credit | hold` and a concise `credit_basis` in the
Working Set (absent disposition means `hold`; never infer adequacy from
`clean`, `"patch is correct"`, exit code 0, or confidence scores). Resolve
reported limitations explicitly:

| Limitation disposition | Basis required for credit |
|---|---|
| `recovered` | Missing observation completed and dependent review reasoning reassessed. |
| `covered` | Current exact-subject evidence discharges the obligation (valid only when independent review reasoning did not depend on seeing it). |
| `not-required` | Assigned scope supports the conclusion without this check; no requirement weakened. |
| `unresolved` | Materiality or sufficiency unestablished -> **hold credit**. |

A changeset standard observing only `--stat` or commit messages holds until the
complete patch is read and reassessed. A held result pauses confirmations until
recovered or invalidated. Once credited:
- **Changeset standard with zero admitted current entailed findings** advances
  the clean streak (even if non-entailed/refuted/preference findings were
  raised and logged in `$review-fold`).
- **Any review with an admitted current entailed material finding** invalidates
  the candidate and all credit immediately.

## Review recovery

For an infrastructure-blocked invalidated Stage 2 wave, consider
[invalidated-batch supersession](../review-closeout.md#invalidated-batch-supersession)
first.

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
| `soundness-skeptic` | `auxiliary` | changeset | Positive judgment -> weakest necessary premise and supporting evidence |
| `footgun-finder` | `auxiliary` | changeset + file | Reasonable caller expectation vs actual behavior, defaults, partial failure, and bypasses |
| `invariant-ace` | `auxiliary` | changeset + file | Valid admission -> permitted transitions, aliases/interleavings, preservation, and simulator/lifecycle fidelity |
| `complexity-mitigator` | `auxiliary` | changeset | Independently maintained truths -> distinct live obligations vs competing owners |
| `fresh-eyes` | `auxiliary` | changeset | Accepted outcome -> independent end-to-end reconstruction and introduced obligations |

These are search priorities, not exclusive defect categories or quotas.
Convergence is adversarial falsification evidence, not universal soundness proof.
