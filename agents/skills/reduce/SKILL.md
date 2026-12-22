---
name: reduce
description: >-
  Find work a system can stop doing. Use for architectural simplification,
  removing a layer, tool or dependency, or judging whether recurring
  coordination, checks or maintenance are necessary. Also use when indirection
  makes small changes expensive. Skip local diff cleanup and ordinary bug
  fixes without a reduction question.
---

# Reduce

**What could the system stop doing and still deliver everything it owes?**

A useful reduction can keep a layer, add an operation or remove an entire
workflow. Show what work disappears and why it stays gone. Keep a working
design when the alternatives offer no demonstrated advantage. Reduce
recommends changes. It grants no permission to make them.

## Find what creates the work

Trace a real request, change or failure through the relevant owners. What
must someone repeatedly know, decide, synchronize, repair, verify or explain?
Which outcome requires that work? Which design choice makes it recur?

Try removing the cause. If two writers must agree, could one fact be derived?
If callers must perform a delicate sequence, could one operation guarantee
the result? If a procedure exists to fix a mistake, could ordinary use make
the mistake impossible? A local deletion can suffice. Follow the cause only
while it could change the recommendation.

Suppose every new command requires editing a registry, a help page and a
completion list. Generating all three from one declaration can remove two
editing duties. First check whether hidden commands must stay out of help
or aliases must remain usable. One source can still need different views.

Use repository evidence, including actual callers, registrations, contracts,
data and operating conditions. For a broad audit or a disputed cost, see
[tracing work and comparing alternatives](references/evidence-model.md).
Lack of evidence never authorizes deletion. Keep public contracts, access
restrictions, data integrity, auditability and external commitments unless
the responsible authority changes them.

## Challenge the proposed system

Test the arrangement that would remain, including the transition to it.
Use the questions that can change this decision.

- **What must still work?** Try a required use and its closest forbidden
  counterpart. Can a caller still finish, choose, replace or recover what was
  promised? Has it gained an operation it must never have? One implementation
  can still need a narrow interface.
- **What can be forgotten?** Find two cases the new representation merges.
  Can any permitted next operation, including composition or restart, force
  different answers? Show why all supported operations respect the merger
  or how the deciding owner can recover the distinction in time with the
  access it actually has. Preserve every promised option and any binding
  identity, order or effect. Matching current outputs alone proves little.
- **Which duties does each check serve?** Separate deciding the rule, enforcing
  it at a trust boundary, compensating for permissive admission, supporting
  older clients, observing failures and providing an independent oracle. One
  site can do several jobs. Derive repeated production decisions where possible.
  Preserve required defenses and independent verification even when they check
  the same law.
- **What happens off the ordinary path?** When a cut affects a buffer, fallback,
  recovery path or feedback channel, use [recovery obligations](references/recovery-obligations.md).
  Include pending work. A refusal can prevent damage and still lose a required
  result.
- **Do the changes work together?** For each duty that disappears, establish why
  it ended or prove that the surviving owner covers it. Two cuts
  can each be safe only because the other mechanism remains. Recheck the
  affected assumptions against the combined change and every supported path.

For a bug, locate the state, transition or effect the contract actually forbids.
Compare where the failure can still occur and how it could bypass the proposed
fix. Moving detection while leaving the same violation possible proves no
prevention. Earlier exclusion is useful only if required behavior survives.

## Compare the consequences

Count work created or transferred to callers, operators, future changes and
verification, including migration, compatibility and rollback. Compare costs
in their own units. Among adequate alternatives, claim dominance only
for a material improvement with no material loss elsewhere.
Explain tradeoffs. If evidence is missing, name the smallest check that
could change the decision.

For a standalone request, say what can go, what must stay, who carries any
remaining duty, the deciding evidence or uncertainty and the first safe change.
For a larger audit, give a disposition for each affected layer and flag cuts
that depend on one another. Use [RC-v1](references/reduction-certificate.md)
only for an explicitly requested certificate or an independently required
durable handoff outside Actuating.

## Actuating composition

Use Actuating's candidate, obligations and evidence directly. Return only a
material challenge to its existing comparison. Name the affected code, the
role at stake, a concrete removal, derivation or replacement and what would
verify or defeat it. Report a consequential gap, unresolved tradeoff or missing
construction when that changes selection. Actuating owns the decision. Do not
call Universalist, reopen architecture or start a second audit. Without a
material challenge, return nothing.

## Implementation mode

When implementation is requested, hand the supported change to Actuating
within the authorized scope and endpoint. Bind it to the current source.
Make one coherent change at a time. Retain a working transition until direct
removal is justified. Verify the combined result, affected admission paths,
required uses, recovery, remaining checks and obsolete dependencies. Revisit
the decision if a premise changes.

For evaluation of this skill itself, see [paired cases](references/eval-prompts.md).
Keep expected outcomes out of the agent's assignment.
