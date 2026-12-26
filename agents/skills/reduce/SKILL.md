---
name: reduce
description: >-
  Find work a system can stop doing; read-only recommendation, never edits
  without explicit authority. Use for architectural simplification, "can we
  delete or remove X?", "do we still need this layer, wrapper or step?",
  removing a tool, dependency, workflow or check, or when indirection makes
  small changes expensive. Skip performance tuning (use tune), local diff
  cleanup and ordinary bug fixes without a reduction question.
---

# Reduce

**What could the system stop doing and still deliver everything it owes?**

A useful reduction can keep a layer, add an operation, split an essential core
out of an incidental wrapper or remove an entire workflow. Show what work
disappears and why it stays gone. Keep a working design when alternatives offer
no demonstrated advantage. Reduce recommends changes; it grants no permission
to mutate.

## Find what creates the work

Trace a real request, change, failure or workflow through the relevant owners.
What must someone repeatedly know, decide, synchronize, repair, verify or
explain? Which accepted outcome requires that work? Which design choice makes
it recur? Before trimming one leaf, check whether one upstream choice creates
several of those duties at once.

Look for the main sources of sheddable work:

- **Expired or unexercised variation:** check whether the second backend,
  migration, flag or extension point still exists.
- **Self-imposed guarantees:** separate what the accepted contract owes from
  stronger freshness, durability, synchronization or generality the
  implementation invented.
- **Repeated or split truth:** if two writers, stores or specs must agree,
  derive one from the owner.
- **Caller choreography and compensating repairs:** replace a delicate caller
  sequence with one owner operation, or make a repaired mistake impossible in
  ordinary use.
- **Incidental wrappers around a small core (split):** extract the small state
  table, narrow interface or invariant and retire the framework, gateway or
  pipeline around it.
- **Process and verification ceremony:** retire duplicate checks, handoff
  artifacts or coordination steps whose protective role already lives elsewhere.

A local deletion can suffice. Follow the cause only while it could change the
recommendation.

Suppose every new CLI command requires editing a registry, a help page and a
completion list. Generating all three from one declaration can remove two
editing duties. First check whether hidden commands must stay out of help or
aliases must remain usable. One source can still need different views.

Use repository evidence, including actual callers, registrations, contracts,
data and operating conditions. For a broad audit or a disputed cost, see
[tracing work and comparing alternatives](references/evidence-model.md).
Lack of evidence never authorizes deletion. Keep public contracts, access
restrictions, data integrity, auditability and external commitments unless the
responsible authority changes them.

## Challenge the proposed system

Test the arrangement that would remain, including the transition and
mixed-version states during rollout. Use the questions that can change this
decision.

- **What must still work?** Try a required use and its closest forbidden
  counterpart. Can a caller still finish, choose, replace or recover what was
  promised? Has it gained an operation it must never have? One implementation
  can still need a narrow interface.
- **What can be forgotten—and what must stay separate?** Find two cases the new
  representation merges. Can any permitted next operation, including composition
  or restart, force different answers? Show why all supported operations respect
  the merger or how the deciding owner can recover the distinction in time with
  the access it actually has. Preserve every promised option and any binding
  identity, order or effect. Matching current outputs alone proves little. When
  merging owners, queues, services or modules, also test whether failure blast
  radius, resource contention, privilege boundaries or release cadences must
  stay independent.
- <a id="check-duties"></a>**Which duties does each check serve?** Separate
  deciding the rule, enforcing it at a trust boundary, guarding a durable or
  irreversible boundary against bugs or bypasses, compensating for permissive
  admission, supporting older clients, observing failures and providing an
  independent oracle. One site can do several jobs. Derive repeated production
  decisions where possible. Preserve required defenses and independent
  verification even when they check the same law.
- **What happens off the ordinary path?** When a cut affects a buffer, fallback,
  recovery path or feedback channel, use
  [recovery obligations](references/recovery-obligations.md). Include pending
  work and concurrent old/new versions during cutover. A refusal can prevent
  damage and still lose a required result.
- **Do the changes work together?** For each duty that disappears, establish why
  it ended or prove that the surviving owner covers it. Two cuts can each be
  safe only because the other mechanism remains; other cuts only become safe or
  pay off together in a specific cutover order. Recheck affected assumptions
  against the combined change and every supported path.

When simplifying a bug fix or retiring downstream guards, locate the state,
transition or effect the contract actually forbids and compare every path that
can still reach it. Moving detection while leaving the same violation reachable
proves no prevention. Earlier exclusion is useful only if required behavior
survives.

## Compare the consequences

Count work created or transferred to callers, operators, future changes,
verification and runtime execution (memory, latency, contention and blast
radius), including migration, compatibility, rolling skew and rollback. Compare
costs in their own units, separating one-time transition costs from recurring
duties. Do not treat losing uncontracted speculative flexibility as a material
loss against an active recurring tax. Among adequate alternatives, claim
dominance only for a material recurring improvement with proportionate
transition cost and no material loss on contracted behavior, operations or
resources; use reversibility to sequence cuts and break near-ties. Otherwise
explain the tradeoff or name the smallest check that could settle the decision.

State the weakest preservation claim the evidence supports: `isomorphic`
(reversible structure-preserving correspondence), `observationally-equivalent`
(selected external observations match), `refinement-preserving` (all required
behavior and caller-owned choices survive while invalid, obsolete, duplicated or
implementation-internal behavior may disappear—the default for simplification;
never claim `isomorphic` merely because tests stay green), or
`intentional-contract-change` (behavior changes under explicit authority).

For a standalone request, say what can go, what must stay, who carries any
remaining duty, the deciding evidence or uncertainty, and either the first safe
change, why the current design earns its keep or the smallest check needed
before cutting. For a larger audit, give a disposition for each affected
mechanism (`cut`, `derive`, `split`, `hold` for missing evidence or `keep` when
proven necessary) and flag cuts that depend on or block one another.

## Actuating composition

Inside Actuating, activate on Actuating's triggers (adding a layer or recurring
coordination duty, retiring or replacing an existing mechanism or check, or
exploring a subtraction reframe). Reuse Actuating's candidate, accepted
obligations and evidence directly. Return only a material challenge to its
existing comparison: name the affected code, the duty at stake, a concrete
removal, split, derivation or retention risk, and what would verify or defeat
it—or report a consequential gap or unresolved tradeoff when that changes
selection. Actuating owns selection and mutation; do not call Universalist,
reopen architecture or start a second audit. Without a material challenge,
return nothing.

## Implementation mode

When implementation is explicitly requested, hand the supported change to
`$actuating implement` for local realization and verification (or bare
`$actuating` only when PR publication and closeout review are authorized),
binding the exact source and accepted transition and recovery constraints.
Revisit the reduction if implementation evidence changes a premise.

For evaluation of this skill itself, see [paired cases](evals/paired-cases.md).
Keep expected outcomes out of the agent's assignment.
