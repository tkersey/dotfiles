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

## 3. Circumstances and likelihood

For **every non-test candidate**, on the first and every later review, ask
**what has to be true together, and how likely is that to happen in actual
use?** Apply this before retaining a blocker, risk or concern, including
documentation, tooling, design and prior feedback.

1. Trace the shortest supported path from an actor or operation to the
   consequence. Identify necessary inputs, configuration, state, sequence or
   timing. Check whether they can coexist and which guards, retries or
   recovery paths prevent the consequence. Reject an infeasible trigger.
2. Judge the **joint likelihood** in the relevant population or period.
   Use actual callers, defaults, deployment, workload, recurrence, observed
   incidents or a justified bound. Account for correlated steps and repeated
   opportunities. A reproduction proves possibility. Even a deterministic
   failure given the trigger says little about how often the trigger occurs.
3. In each retained finding give the conditions, qualitative likelihood and
   decisive evidence together, usually in one sentence. State what limits the
   estimate. When frequency is unknown after checking available evidence,
   give the missing fact and the strongest conditional judgment supported.
   Explain how likely use of that path affects the recommendation. Never
   invent a rate, multiply unsupported probabilities or equate missing data
   with rarity. Keep likelihood separate from confidence in the diagnosis
   and severity if it occurs.

For example, suppose eight of the last ten nightly runs committed before a
30-second retry and responded only afterward. If both writes persist without
deduplication, duplicates are likely on that batch while those timings hold.
These traces say nothing about interactive imports.

Evaluate a present structural or verification gap as such. Separate certainty
that it exists from the chance a permitted use suffers harm. A test-only
finding about test adequacy uses the engineering counterfactual instead.
Classify by claim, never path or evidence type. Split mixed claims. A product
defect reproduced by a test still needs a likelihood judgment.

**Use the result.** Reject unsupported chains of hypotheticals, including
test-injected impossible private states. If only a conditional exposure is
credible, narrow the claim and explain any practical reason to act now.
Unknown frequency alone never blocks. A rare demonstrated material
failure in supported use or a violated mandatory guarantee still blocks.
Malformed external input counts when safe rejection is promised. Never apply
a frequency cutoff or waive a binding test or construction obligation.

## 4. Repeat reviews

Use [the prior review record](prior-review-threads.md#review-history) for
every proposed finding on a later pass, including tests, minor concerns,
carried findings and issues with no matching comment. Challenge the finding
before seeking a fix. What would make the earlier outcome reasonable now?
Require an answer grounded in the current change before retaining the claim.

- Compare the previously reviewed behavior, any attempted fix and the current
  candidate. Try the prior witness against today's defenses. Test the strongest
  explanation for safe merge, including a deliberate tradeoff or a superseded
  premise. Revisit the likelihood if exposure changed.
- Distinguish a regression, incomplete fix, surviving issue and previously
  overlooked path. For an apparent miss, establish a concrete current witness
  or precise unmet obligation and explain what earlier evidence left uncovered.
  Never speculate about another reviewer's motives. Earlier silence or approval
  proves neither correctness nor novelty.
- Keep only what survives. Include a short reason it still matters now with
  the decisive comparison or missing baseline. Drop speculative objections,
  preference churn and defeated claims altogether. Reuse unchanged decisive
  evidence. No extra review round, mandatory novelty quota or progressively
  higher threshold for real failures. Draft eligibility is a separate decision.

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
