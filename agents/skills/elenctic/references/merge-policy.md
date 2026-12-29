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
| **Pragmatic** *(default)* | Any violated applicable mandatory requirement or merge condition — **including demonstrated material violations of [behavioral test adequacy](worker-review.md#4-engineering-obligations)** — or a concrete material failure in supported/reasonably expected use, engineering work, workload, or trust boundary. A purely structural constructional weakness needs practical merge liability or independent mandatory authority to block. |
| **Pedantic** *(explicit)* | Everything blocking pragmatically, **plus** demonstrated material violations of [constructional adequacy](worker-review.md#4-engineering-obligations) (an ordinary structural witness suffices without an already-misusing caller, subject to proportionality, compatibility, and required-valid preservation). |

Behavioral test adequacy stays binding in **both** modes: a new/changed
assertion rejecting an ordinary permitted refactor (while preserving contractual
observations) creates an immediate maintenance defect; removing the brittle
assertion can be sufficient when independent coverage already exists. Neither
mode invents requirements, waives mandatory checks, or demands maximal type
strength or speculative redesign.

## 3. Realistic applicability

Trace triggers through actual permitted operations, entry points, callers,
supported configs/workloads, and trust boundaries. Representable values or
test-injected private-state corruption outside the trust model do not establish
a violation; malformed untrusted input *does* when safe rejection is the
boundary's contract.

Do not require past incidents, telemetry, or invented probability/severity
cutoffs. Rare supported auth bypasses, data-loss paths, compatibility breaks,
or explicit-guarantee violations remain blockers. For a pragmatic blocker,
answer the strongest source-backed case for safely merging now.

## 4. Dispositions and stopping boundary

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
