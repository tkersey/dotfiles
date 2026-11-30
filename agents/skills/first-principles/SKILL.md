---
name: first-principles
description: >-
  Rebuild the reasoning from established facts and real constraints instead of
  accepting inherited framing, convention, or "it has to be this way". Use when
  the user asks to reason from first principles or asks why something is
  necessary; when a design, fix, or explanation rests on analogy, habit, or an
  unexamined assumption; when a constraint is claimed but not shown or one
  option is called the only way; or when a
  proposed solution adds ongoing obligations (syncing, scheduling, caching,
  compatibility layers) whose need is unclear. Not needed when the premises
  for the current decision are already established.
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

Test sufficiency against the complete source-required relationship and
required-valid domain. Derive obligations from authoritative facts and permitted
operations, not only the current example or candidate-supplied collection. A
coherent argument for a weaker property does not establish the required one.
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

Before relying on a conclusion whose sufficiency is uncertain, work backward
from the required outcome: what must be known, distinguished, or controlled for
it to follow? Seek a source-permitted case where the proposed guarantee holds
but that outcome fails. For a decision based on observations, can the available
information merge cases with no common source-permitted answer? Use the missing
distinction to revise the basis, inference, or construction, or keep the claim
conditional. Missing information limits the implicated decision; it does not
establish global impossibility. Reuse a decisive argument from the receiving
workflow rather than add a separate pass.

Compare adequate constructions under the receiving task's criteria, including
their ongoing obligations rather than only patch size or local elegance. A larger
repair may remove repeated duties; a small addition may spread them. Account for
required migration and retirement when replacing an owner. Do not claim global
minimality without support. Preserve an adequate incumbent or material
underdetermination rather than manufacture a change or uniquely necessary answer.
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
