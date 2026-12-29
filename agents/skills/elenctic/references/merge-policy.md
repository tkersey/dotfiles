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

## 3. Trigger circumstances and real-world exposure

Distinguish **unconditional / present obligations** (broken primary-path
contracts, brittle behavioral tests, public API/doc contradictions, missing
mandatory checks) from **trigger-gated / conditional claims** (races, retries,
chained preconditions, edge-case configs, or structural risks without an active
misusing caller). State unconditional violations directly with their witness or
counterfactual—do not pad them with boilerplate frequency disclaimers.

For **every trigger-gated candidate** (blocker, risk, or concern), establish
what must hold together and how realistically that occurs in actual use:

1. **Joint preconditions:** Trace the shortest supported path from an actor or
   operation to the failure (inputs, config, state, sequence, timing). Verify
   that preconditions can coexist and check guards, retries, and recovery paths.
   Reject infeasible triggers, hypothetical chains, and test-injected impossible
   private states.
2. **Real-world exposure:** Judge joint exposure using actual callers, defaults,
   deployment, workload, recurrence, observed incidents, or a justified bound,
   accounting for correlated steps and repeated opportunities. Keep **severity**,
   **diagnostic confidence**, and **trigger likelihood** strictly separate:
   reproducibility proves possibility, never frequency; never invent numbers or
   equate missing data with rarity.
3. **Proportionality without cutoffs:** State conditions, qualitative exposure,
   decisive evidence, and any limiting unknown concisely (usually one sentence).
   Unknown frequency alone never blocks, and never apply a frequency cutoff to
   waive a rare demonstrated material failure in supported use (auth bypass,
   data loss, compatibility break, explicit guarantee violation, or malformed
   untrusted input where safe rejection is promised).

## 4. Follow-up passes and convergence discipline

Apply whenever [prior review history](prior-review-threads.md#review-history)
contains prior discussions, author rebuttals, or fix commits on this PR:

- **No presumption from opaque approvals:** Another reviewer's clean approval or
  silence is **never** a presumption against a real defect. Only concrete prior
  exchanges, verified defenses, deliberate tradeoffs, or attempted fixes
  constitute counterevidence that a finding must defeat.
- **Confront prior defenses and fixes:** For any candidate touching a prior
  thread or fix commit, test the prior witness against today's code and the
  author's strongest defense; revisit exposure if the fix narrowed it. Reject
  defeated claims outright.
- **Tag convergence status:** Label each surviving finding on a follow-up pass
  as exactly one of: **`regression`** (introduced by a fix), **`incomplete fix`**
  (prior issue partially addressed), **`surviving`** (unchanged from prior
  review), or **`missed in prior pass`** (concrete current witness or unmet
  obligation on a previously unexamined path).
- **Anti-churn pruning:** Enforce stricter pruning on *nonblocking* noise on
  follow-up passes—drop preference churn and low-exposure concerns outright—while
  keeping the exact same proof bar (no novelty quota, no escalating threshold)
  for genuine merge blockers.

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
