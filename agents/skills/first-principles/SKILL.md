---
name: first-principles
description: >-
  Derive from facts and real constraints on first-principles requests or
  questions of necessity. Challenge unproved premises, unjustified ongoing
  obligations, and claims that one route is the only way.
  Separate inherited framing, convention, or "it has to be this way" from
  established facts and real constraints. Use when a design, fix, or
  explanation rests on analogy, habit, or an unexamined assumption; or when
  recurring obligations (syncing, scheduling, caching, compatibility layers)
  lack justification. Not needed for settled premises unless explicitly
  requested.
---

Start over from first principles. Set aside the current framing, solution, abstractions, conventions, analogies, and inherited constraints. State the irreducible outcome and the evidence that would establish it; separate established facts and necessary constraints from assumptions, hypotheses, preferences, and contingent choices; identify the governing invariants and causal mechanisms. Make the surviving premises explicit as a minimal axiom basis: label each as an observed fact, necessary constraint, chosen objective, or irreducible postulate; test each for necessity and independence and the set for consistency and sufficiency; distinguish axioms from definitions and derived claims; and admit no conclusion without a traceable derivation. Then derive the smallest sufficient approach upward from only that basis. Compare the derivation with any current approach and expose every hidden or unsupported premise, accidental constraint, unnecessary component, contradiction, and missed possibility. Be AXIOMATIC—RUTHLESSLY foundational, derivational, and exacting!

## Application

Suspend the incumbent's claimed necessity, not established evidence or accepted
obligations. Keep user-owned outcomes, source-fixed decisions, compatibility,
authority, resource limits, and independently required procedures binding. A
required outcome is an obligation to establish, not an observed fact. Keep
unresolved assumptions and postulates conditional, with material scope explicit;
lack of a known alternative does not establish necessity.

Use analogies and existing knowledge to generate hypotheses, not certify them.
Derivation establishes consequences relative to premises; it does not by itself
establish empirical validity or a uniquely necessary design. Same-context
reconsideration needs no separate worker and makes no rationale-isolation claim.

For changes to an existing system, inspect the ordinary implementation path,
semantic owner, callers, and host guarantees before deriving a replacement.
Established mechanisms are evidence of obligations and available capability;
reusing an adequate owner can preserve behavior and shared enforcement that an
isolated implementation would have to rediscover. Consistency is a reason to
investigate that path, not proof that it is adequate or must remain unchanged.

Derive the full obligation and its domain from authoritative facts and permitted
operations. Test the whole relationship across all required cases. A proof can
cover every example a candidate supplies and still establish a weaker property.
Minimize unsupported commitments, not the number of listed premises or
independent sources of evidence.

When a proposed approach introduces a material ongoing obligation, identify the
accepted requirement or observed failure it serves and whether the existing
mechanism already suffices. Trace what must now be kept in agreement, scheduled,
recovered, supported, or understood by callers and future changes. Separate
task-required guarantees from stronger freshness, coordination, durability,
generality, or compatibility invented by the solution. Preserve established
tolerances and exclusions; an imaginable edge case alone adds no requirement.
Missing authority is uncertainty, not permission to relax an obligation or
silently impose a stronger one.

To test a necessity claim, hold accepted requirements fixed. Vary the remaining
choices and seek an adequate construction without the disputed feature. If
removing it breaks the incumbent, which dependency explains the failure?
What, if anything, forces every permitted design to retain it?

When sufficiency is uncertain, work backward from the outcome. What must be
known, distinguished, or controlled? Work forward from the supported premises.
What do they guarantee? Before relying on the conclusion, seek a permitted case
where the guarantee holds but the outcome fails. Can the available information
merge cases with no common permitted answer? Trace any gap to a missing premise,
distinction, capability, or step in the argument. Reconsider the framing if it
introduced an unsupported demand. Revise the basis, inference, or construction,
or keep the claim conditional. Limit impossibility claims to the decisions,
information, and operations the argument covers.

What must every adequate construction provide, and what can vary? A feature
essential to the unique smallest design can still be optional for the task.
Compare adequate designs under the task's criteria. Prefer to keep useful
choices open when the cost is proportionate. Weigh ongoing duties, migration,
and retirement. A larger repair may eliminate repeated work. A small addition
may spread it. Preserve an adequate incumbent or leave unranked tradeoffs
open. Do not claim global minimality without support.

Revise model-owned premises when evidence changes them without silently weakening
accepted requirements. Reuse applicable derivations rather than add a separate
pass to settled work; explicit invocation still applies the canonical passage.

Stop within task limits when the material question is sufficiently answered, or
state the remaining uncertainty and a useful deciding observation when available.
Return the useful consequence and its supporting premises through the existing
workflow, not a reasoning transcript or mandatory axiom report. This pass grants
no new effects or review credit: selection, experiments, mutation, and closure
remain with the receiving workflow or the user's task authorization.

When interactions, accumulated state, or delayed effects determine whether the
basis is sufficient, use [systemic-premises.md](references/systemic-premises.md)
within this pass. These causal distinctions support the unchanged canonical
passage; they add no separate procedure.

The implementation guidance adapts Sean Goedecke's
[blunder-avoidance argument](https://www.seangoedecke.com/to-code-well-avoid-blunders/)
and [requirements critique](https://www.seangoedecke.com/what-requirements-dont-you-have/).
Apply it within the existing derivation, not as another checklist or review gate.
