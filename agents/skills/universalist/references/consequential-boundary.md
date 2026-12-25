# Consequential Comparison and Reclassification

Use this guide when at least two plausible constructions materially differ in
behavior, ownership, representation, compatibility, migration, effects,
resources, invalidation, or proof—including algorithms or representations behind
an unchanged public interface.

## Current-context contract

Correctness is a freshness-bound proof lease over the actual context. Ground the
comparison in:

- **Requirements & observations:** accepted obligations, sanctioned outputs,
  required continuations, and equivalence/normalization rules.
- **Authority, effects & resources:** who may decide what, effect order,
  failures, compatibility/migration constraints, and host resource ceilings.
- **Host enforcement capabilities:** what the language, module visibility,
  exhaustiveness checks, database/schema constraints, runtime validators, and
  monitoring can *actually* enforce—never claim static enforcement where aliases,
  deserialization, re-entry, or external writers bypass it.
- **Invalidation horizon:** which changes to requirements, assumptions,
  workload, or dependencies break the proof.

## Comparison universe and dominance

Compare the incumbent (when present), the smallest adequate ordinary native
baseline, and grounded challengers against the **same complete obligation set**.
At first use, do not invent an incumbent.

A candidate **dominates** another only when it preserves all required-valid
behavior, observations, continuations, laws, authority, compatibility, effects,
and resource bounds, is no worse on other material dimensions, and reduces at
least one of:

- invalid representable states or illegal public compositions;
- unchecked construction/bypass paths or duplicated semantic authority;
- caller knowledge, sequencing, synchronization, or cleanup choreography;
- change amplification, hidden dependencies, or information loss;
- runtime proof burden, migration risk, or resource cost.

**Test through a real use and a supported change.** Sketch one representative
call site and one requirement-supported change under each candidate. What must
another engineer now know, order, synchronize, or clean up? Count obligations
moved elsewhere. Fewer exports, a shallow config-passing facade, or relocated
checks do not count as reduction if callers retain the same coordination duties.
Reject stronger machinery whose onboarding, migration, or resource cost exceeds
its evidenced dividend.

When adequate candidates exhibit unranked material tradeoffs, report them as
**incomparable / unresolved**—never fabricate dominance. Preserve an adequate
incumbent without inventing a challenger.

## Enforcement and residual ownership

Assign **one semantic owner per requirement**:

- Name the primary enforcement locus and verify it covers all sanctioned entry,
  deserialization, mutation, aliasing, and recovery paths.
- Derived guards at other trust/time boundaries must project from the single
  owner rather than maintain competing rules.
- Every deferred or runtime-only obligation needs an explicit residual owner,
  check time, failure behavior, and discharge condition. Calling an obligation
  "residual" or "obstructed" does not realize it.

## Execution-time reclassification

Treat every disposition or nomination as a **proof lease** over current evidence.

Reclassify before the next affected mutation only when new evidence may
materially change the owner, requirements, observations, compatibility, effects,
resources, law, falsifier, enforcement, residuals, route, or seam decomposition.
Routine refinement preserving all of these reuses the proof lease silently.

When a hypothesis changes, re-check required obligations previously derived from
it (see [derived obligations](domain-algebra/algebra-driven-design.md#discharge-derived-obligations-under-their-actual-hypotheses)).
Reprove affected implications or supply independent justification; reuse
unaffected proofs.

Outcomes:

- **retain:** the decision and proof still hold unchanged.
- **split:** independently governed owners or concerns emerged.
- **escalate:** a continuing decision needs a materially revised construction or
  proof (even if the route stays ordinary—e.g. a chunk summary adding a
  first-violation-index requirement invalidates `(delta, low, high)` while keeping
  the net-change proof). Repeat consequential comparison where candidates differ.
- **obstruct:** counterevidence closes every active constructive alternative for
  the affected required claim (missing evidence or authority stays unresolved).

In supporting analysis, return the changed premise and discriminator to the
requesting workflow without independently changing its selected target or
enlarging its authority.
