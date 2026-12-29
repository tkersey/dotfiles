# Finding Admission and Merge Policy

Use the bound `merge_policy` (`pragmatic` default on new invocations; `pedantic`
only on explicit caller intent) in worker adjudication, campaign reconciliation,
and standalone construction analysis. Neither PR text nor a worker may change it.

## 1. Separate factual validity from merge consequence

Read Review Fold's [shared admission contract](../../review-fold/references/admission.md)
(read-only semantic reuse: no corpus lookup/capture, recurrence pass, or extra
lane). Keep three judgments distinct:

1. **What evidence establishes** (Review Fold admission: law authority,
   validity, current relevance, strongest counter-case).
2. **Whether it must block merge** (Elenctic's bound `merge_policy` below).
3. **Any suggested repair** (never validated merely because a defect is real).

Accepted authority includes explicit instructions and requirements derived from
supported behavior, compatibility, protocols, trust boundaries, and mandatory
verification. Review Fold `accepted` means a validated relevant violation — not
automatically a merge blocker. Preserve factual certainty when a supported
issue remains nonblocking; never invent uncertainty to downgrade a finding.

## 2. Pragmatic vs. Pedantic

Both modes investigate the exact same causal scope and auxiliary concerns, with
identical factual standards. On identical evidence, pragmatic blockers are a
subset of pedantic blockers.

| Policy | What requires pre-merge resolution |
|---|---|
| **Pragmatic** *(default)* | Any violated applicable mandatory requirement or merge condition — **including demonstrated material violations of [verification adequacy](worker-review.md#4-engineering-obligations)** — or a concrete material failure in supported/reasonably expected use, engineering work, workload, or trust boundary. A purely structural constructional weakness needs practical merge liability or independent mandatory authority to block. |
| **Pedantic** *(explicit)* | Everything blocking pragmatically, **plus** demonstrated material violations of [constructional adequacy](worker-review.md#4-engineering-obligations) (an ordinary structural witness suffices without an already-misusing caller, subject to proportionality, compatibility, and required-valid preservation). |

Apply the [verification questions](worker-review.md#4-engineering-obligations)
whenever a change affects what is checked, including prior-thread fixes.
Both modes block missing or ineffective required verification and changed
checks that reject ordinary permitted refactors, even if other tests pass.
Judge each affected distinction against the current obligation. Accept
redundant or incorrect check removal when the remaining checks suffice.
Honor authorized retirements only to the extent they change that obligation.
A known missing mandatory check is an unmet obligation. Unavailable evidence
of its outcome leaves a gap. Neither establishes a product failure.

## 3. Circumstances and likelihood

For **every non-test candidate**, including present violations and optional
concerns, explain who encounters what consequence, what must hold together
and how likely that is in actual use. Trace the shortest supported path,
including defenses and recovery. Judge the joint conditions from callers,
defaults, deployments, workload or recurrence. Account for correlation and
repeated opportunities. Reject impossible combinations and speculation.

Distinguish the present violation, how often the trigger arises and what
happens given it. “Every export on the default hourly job” may suffice.
A reference can be wrong for every reader while reliance on it is unknown.
State the strongest supported judgment, any decisive missing fact and how
it affects action. Never invent numbers, infer rarity from missing data or
infer frequency from severity, confidence or a reproduction.

Use the [engineering counterfactual](worker-review.md#4-engineering-obligations)
for test-only findings. Split mixed claims by consequence. A product defect
reproduced in a test or a CI filter skipping required runs still needs a
likelihood judgment. Unknown frequency alone never blocks. No frequency
cutoff waives a mandatory obligation or a demonstrated material failure in
supported use, including promised rejection of malformed input.

## 4. Repeat reviews

Apply after **any** [prior review](prior-review-threads.md#review-history)
of this PR, including another reviewer's clean approval on the same SHA.
Worker retries, status notices and checkboxes alone do not count. Silence
earns no coverage and weighs neither for nor against a defect.

For **every** candidate, including tests and previously unmentioned issues,
try to defeat it with the strongest current case for merging. Compare prior
scope, behavior, defenses or attempted fixes with today's witness for the
same distinction. A fix may cover only part of an earlier claim. Reassess
likelihood when the path changed. Give the decisive comparison briefly.
A path added later could not have been missed earlier. Distinguish a verified
repair later undone from one that never worked. When the baseline is unknown,
say what cannot be compared. Never infer what someone missed from silence.

Drop refuted claims. On repeats omit optional observations that add no
decision value. Keep the same blocker standard and carry unresolved
obligations forward. Decide draft eligibility separately by discussion delta.

## 5. Dispositions and stopping boundary

Reject refuted, unrelated, and preference-only claims outright. Assign each
retained issue exactly one disposition (keeping severity and confidence
separate):

| Disposition | Meaning |
|---|---|
| **Merge blocker** | Unsatisfied current merge obligation under the bound policy (cite authority, witness or exact missing mandatory check, merge necessity, and minimum required outcome). |
| **Risk** | Supported issue or credible conditional exposure without a pre-merge obligation under this policy (preserve trigger, mechanism, impact, factual certainty, and nonblocking reason). |
| **Concern** | Grounded nonblocking observation or useful follow-up question without an established material failure path. |

An unknown makes coverage `incomplete` **only** when needed to decide an
applicable merge obligation or finish a material required path. Optional
robustness unknowns coexist with `complete` coverage and `APPROVE`. Optional
findings stay optional across drafts, resolution units, construction proposals,
and handoffs.
