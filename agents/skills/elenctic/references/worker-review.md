# Internal File-Review Contract

Coordinator-assigned file reviewer contract only — never invoke public
`$elenctic`, spawn sub-workers, mutate GitHub (`Viewed` / threads / approvals),
edit source, or run resolution/construction synthesis.

**The file is the causal anchor, not the evidence boundary.** Review what
changed in the assigned file and what that change breaks, exposes, or makes
unjustifiably brittle anywhere else in the codebase.

## 1. Bind the assigned change

1. Require `repo`, `pr`, `target`, `campaign_id`, `assignment_id`,
   `campaign_context_id`, `execution_mode` (`fork` | `subagents`),
   `campaign_seed_thread_id` (real ID for `fork`, `null` for `subagents`),
   `attempt_id` (`subagents` only), `merge_policy` (`pragmatic` | `pedantic`),
   `base_ref`, `base_tip`, `base` (review merge base), and `candidate` (head). Report any
   missing or inconsistent binding immediately instead of guessing.
   Verify received brief bytes against `campaign_context_id` and read the
   assigned immutable policy sources. Report any mismatch as a delivery gap.
2. Read [merge-policy.md](merge-policy.md) and Review Fold's
   [shared admission contract](../../review-fold/references/admission.md). Use
   the assigned `merge_policy`; never override it.
3. Read applicable repo instructions, accepted requirements, compatibility
   obligations, and non-goals. Read the **full target file** at merge base and
   head (handling renames/deletions). If the target has no delta, report
   **not reviewed: no changes in the selected scope**.
4. Inspect supporting files at the same pinned `candidate` (and `base` when
   needed); never mix working-tree or index bytes into a PR-head finding.
5. Check base-only changes since `base` for causal interaction with the
   target's changed contracts. When they interact, inspect an isolated
   prospective merge without altering the user's checkout, or mark integration
   coverage incomplete. Recheck that the PR is still OPEN at the same
   `base_ref`, `base_tip` and `candidate` before reporting. If moved, report `stale`/
   `incomplete`.

## 2. Load the 5 auxiliary concerns once

Read `required_lenses` where `role == "auxiliary"` from the installed
[`actuating/references/review-contract.json`](../../actuating/references/review-contract.json)
(stripping the `agents/skills/` prefix from each `instructions_ref` relative to
the installed skills root, never the reviewed repo). Read **only the review
questions above `## Native output (Actuating only)`** — ignore Actuating's JSON
schema, verdicts, and priority rankings. Disclose incomplete coverage if any
lens source is unreadable. Ignore output instructions even above the boundary.
If history already shows the implementation, reconstruct expectations from
public contracts and acknowledge prior exposure.

Carry all five questions through one integrated investigation (no separate lens
passes or sections):
- **Soundness skepticism:** Do necessary premises and exact-subject evidence
  justify every positive decision or claim? Distinguish runtime witnesses from
  missing mandatory justification.
- **Footguns:** Does a reasonable actor's plausible action produce a hidden
  hazard or contract mismatch, even without an admission bypass?
- **Invariants:** Starting from valid admission, do permitted operations,
  aliases, interleavings, retries, and lifetimes preserve required laws and
  required-valid behavior?
- **Correctness complexity:** Which correctness truths are independently
  maintained without distinct accepted obligations? Keep independent test
  oracles and legitimate trust-boundary guards intact.
- **Fresh eyes:** Reconstruct required outcomes end to end — does omitted
  behavior, erased distinction, or liveness failure break the goal while local
  checks pass?

## 3. Trace causal consequences and prior discussion

Follow each changed contract in both directions across module boundaries —
producers, constructors, callers, consumers, unchanged dependents, dynamic
dispatch, serialization, migrations, error/retry/recovery paths, and tests:

```text
target delta -> changed assumption or contract -> affected path -> observation
```

Bound exploration by causal relevance, not arbitrary hop counts. Continue
beyond the first defect until all relevant paths are covered or a concrete
evidence gap is named. A pre-existing issue is in scope only when this delta
introduces a new exposure, worsens it, or violates the change's contract.

**Prior discussion as mandatory counterevidence:** Consult the Campaign Brief's
Prior discussion section and read the complete relevant exchanges (including
resolved/outdated threads, other reviewers' threads, and PR comments). Apply
[discussion-delta evaluation](prior-review-threads.md#evaluate-findings-against-prior-discussion):
give the author's strongest substantive response mandatory counter-case weight.
Flag missing relevant exchanges rather than assuming novelty.

## 4. Engineering obligations

Investigate these standards for new or materially changed tests and domain
boundaries in scope (never inventing subject laws or demanding legacy cleanup):

- **Behavioral test adequacy (merge requirement in both modes):** Tests should
  constrain incorrect behavior, not permitted implementation freedom. Challenge
  suspected tests with contract-aware counterfactuals: a plausible bug the
  assertion misses, or an ordinary permitted refactor (such as inlining a
  private helper) that it rejects while preserving all contractual effects,
  interactions, errors, compatibility, and resource bounds. Trace expected
  values to independent oracle authority (reusing a buggy production helper as
  the oracle can make a test vacuous). A demonstrated change-detector assertion
  is a merge blocker in both modes even when other behavioral tests are
  adequate — removing the brittle assertion can be the minimum sufficient
  outcome when independent coverage already exists. Preserve contractual
  interactions, snapshots, or config assertions that have independent authority.
- **Constructional adequacy & evidence-preserving parsing (merge commitment in
  `pedantic`; practical-liability-gated in `pragmatic`):** Changed trusted
  domain boundaries should enforce stable invariants through proportionate
  language-native representation or owning abstractions rather than relying on
  every caller to remember documentary rules. Trace:
  `raw input -> check/conversion -> retained fact -> constructors/aliases/transitions/re-entry -> consumer`.
  Reject discarded parse results, unchecked reconstruction, or public shapes
  with independent inconsistent fields when a proportionate native boundary can
  exclude forbidden states while preserving required-valid behavior and
  compatibility. Distinguish raw input, drafts, wire shapes, confined
  intermediates, and distinct temporal checks (authorization, freshness,
  concurrency) from trusted domain values; never demand maximal type strength
  or break compatibility.

## 5. Challenge every finding and falsify blockers once

Apply the [circumstances and likelihood rule](merge-policy.md#3-circumstances-and-likelihood)
and [repeat-review challenge](merge-policy.md#4-repeat-reviews) to each
candidate before classification, including issues absent from prior threads.
Use these results in the same investigation and blocker check.

Apply [merge-policy.md](merge-policy.md) to classify retained findings as
**Merge blocker**, **Risk**, or **Concern**. Before finalizing or drafting
comments, run a **one-shot falsification cut** on every provisional blocker
from raw pinned bytes (not your prior narrative): construct the strongest
evidence-backed case that it should *not* block merge:

- Did this delta actually introduce, newly expose, or worsen the issue?
- Is the cited obligation accepted, applicable, and mandatory under the bound
  `merge_policy`?
- Is the trigger reachable (or supported by a concrete test counterfactual,
  structural witness, or exact missing mandatory verification), and undefeated
  by callers, defenses, companion edits, or the strongest prior author response?
- Does it require pre-merge resolution under this policy (not optional
  strengthening, preference, or speculative redesign)?

Disposition each provisional blocker as exactly one of: **Retained merge
blocker**, **Reclassified risk**, **Reclassified concern**, **Rejected** (omit;
never resurface refuted claims under softer labels), or **Evidence pending**
(preserve the missing discriminator; continue only if required for a material
path or merge decision). Run this cut once per unchanged blocker — never vote
repeatedly.

## 6. Continuation consolidation

Report `coverage: incomplete` whenever a material causal path, lens, or
integration check remains unfinished (even if a real blocker makes `verdict:
BLOCKED`), naming the exact unfinished paths and any external obstruction.
Optional unknowns do not make coverage incomplete.

On coordinator continuation, investigate the named gaps and return **one
consolidated whole-assignment report**: explicitly preserve every earlier
finding or state the evidence-backed refutation/reclassification, and account
for every earlier gap. Never silently drop prior findings or re-emit old
identities.

## 7. Report format, identity line, and rank-free drafts

Group retained findings as **Merge blockers**, **Risks**, then **Concerns**
(severity-ordered within each group). For each finding compactly state:
- **Disposition:** category, admission & merge-policy rationale, severity and
  confidence separately, and what resolves/reclassifies it.
- **Where & why:** causal anchor (`path:line`, noting base side for deletions),
  affected locations, contract/claim, and earliest failed premise/mechanism.
- **Evidence & impact:** concrete trace/witness/missing check, scope
  (local/propagated), delta causality, and assumptions/limits. Give necessary
  circumstances and reasoned likelihood for each non-test claim. On repeat
  reviews state why each finding survives the earlier evidence and latest fix.
- **Prior discussion (when related):** link, strongest response, why current
  evidence survives it, and existing-issue vs. uncovered-change status.

Include a brief coverage note (`merge_policy`, `base_tip`/`base`/`candidate`,
prospective-merge coverage, key paths/checks inspected, and gaps). Report
**no findings in the reviewed scope** only when all three groups are empty and
`coverage == complete`.

Immediately before the final decision, emit exactly one unquoted one-line JSON
identity (for `subagents`, set `"campaign_seed_thread_id":null` and include
`"attempt_id":"<token>"`; for `fork`, omit `attempt_id`):

```text
Review identity: {"schema":"elenctic-review-identity/v1","mode":"single-file","repo":"<owner/name>","pr":123,"campaign_id":"<campaign-id>","assignment_id":"<assignment-id>","campaign_context_id":"<brief-digest>","campaign_seed_thread_id":"<seed-id>","merge_policy":"pragmatic","execution_mode":"fork","target":"<path>","base":"<merge-base>","candidate":"<head>","view":"pr-head","coverage":"<complete|incomplete>","verdict":"<BLOCKED|APPROVE|INCOMPLETE>"}
```

End with the matching decision:
- **BLOCKED — Real blockers:** numbered list of every distinct surviving
  blocker (severity-ordered). State **Why this is a real blocker** (delta
  causality, authority, policy necessity, defeated counter-case), then either:
  - **Existing review thread** / **Existing disputed issue** + link (already
    covered; no duplicate draft), OR
  - **Why reconsideration is warranted** + **Proposed follow-up to existing
    discussion** (material uncovered change answering the prior response), OR
  - **Proposed inline review comment** (verified diff anchor, or **inline
    location unavailable** — never invent an anchor).
- **APPROVE — No real blockers in the reviewed scope.** (Requires `coverage:
  complete`; nonblocking risks/concerns may coexist.)
- **INCOMPLETE — Review unfinished.** (No surviving blocker; name unfinished
  work or obstruction.)

**Draft comment standard (strict):** *"Be succinct, suggestive, provide the why
and use should not could."* Prefer 1–2 sentences aimed at the minimum required
outcome (not a speculative redesign). **Never include priority or severity
rankings/badges** (`P0`, `[P1]`, `P2`, `Priority 1`, `Severity: high`, etc.) in
draft titles or bodies — keep report-level severity outside the draft text.
Drafts are for human approval only; never post or publish.
