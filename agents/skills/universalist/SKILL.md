---
name: universalist
description: >-
  Derive software architecture from how computations compose. Use for data
  models, interfaces, algorithms, ownership, effect order, or what a change
  must preserve. Use algebra and category theory to design, review or explain
  types, state, operations and proofs. Find shared constructions, distinguish
  behaviors and reason about merging, caching, recovery, retries and undo.
  A fixed interface can leave the implementation open. Skip mechanical edits,
  unchanged checks, formatting, rebases, Ship and Land.
---

# Universalist

**Derive the construction from the relationships it must preserve.**

<a id="boundary-decision-trigger-uni-boundary"></a>
<a id="common-path"></a>

## Generative common path

**Which computations must work together?** Follow a required use through
the system, including what can happen afterward. Keep the requirements,
source-fixed choices and limits. Leave the rest of the architecture open,
even the division into components. Reuse sufficient arguments.

**What can change independently?** Try a permitted change on either side
of an operation. Compare the two paths. Which observations must agree?
Where do order, failure or choice matter? Use the actual direction of the
promise. A guarantee can require refinement, an available choice or progress
where equality of final values would miss the point.

**Solve for what's missing.** Leave the operation, representation or
boundary open in that relationship. What does the rest of the computation
force it to do? If the existing interface makes that impossible, derive
the [operation a caller would need](references/mechanics/residuated-composition.md#what-operation-would-let-the-caller-stop-coordinating)
and who could implement it. Can that remove the need for clients to coordinate?

For example, two services lay out a row with fixed input and output
positions. One converts field values before layout, the other afterward.
They must agree for **every** pure total conversion applied uniformly to
the fields, across arbitrary payload types. What can a pure total layout do?

Feed it a row of source positions. Call the result `route`. Every row `x`
is that input with position `i` converted to `x[i]`. Moving that conversion
past layout determines every output field.

```text
layout(x)[j] = x[route[j]]
```

One source index per output suffices. Compose layouts by indexing one
route with the other. No client callbacks or intermediate row are needed
to compose them. The argument uses conversions that can merge values. With
only [bijective renamings](references/mechanics/yoneda-coyoneda.md#when-can-a-layout-be-data),
a layout may choose fields based on which values are equal.

**Generalize in the reasoning. Specialize in the realization. Prove the connection.**

## Where does the design still have freedom?

Follow the question that changes the design or its proof. One can suffice.

- **What can this component forget?** Hold its view fixed. Could a permitted
  [continuation](references/effects-and-coalgebras.md#derive-state-from-continuations)
  require different answers? For one acceptable action, find a [choice valid
  across the whole group](references/mechanics/residuated-composition.md#finite-relational-witness-and-native-lowering).
  Preserve every promised option. Distinguish [a smaller encoding](references/mechanics/residuated-composition.md#how-many-keys-must-survive)
  from one recoverable from every adequate implementation.
- **Who can make the decision?** Work back from the [required composite](references/mechanics/residuated-composition.md).
  A possible outcome may be beyond the caller's control. Show how each
  [participant](references/effects-and-coalgebras.md#separate-decision-makers)
  can act with the facts, authority and resources available then, across
  covered replies. Keep their strategies compatible and [earlier commitments](references/claim-appropriate-proof.md#which-matches-must-survive)
  consistent across futures.
- **What determines the whole computation?** Derive the [primitive operations
  and equations](references/domain-algebra/algebra-driven-design.md) from use.
  Can you interpret any program by interpreting its parts? Check that
  equivalent descriptions still agree, including [mixed cases](references/domain-algebra/algebra-driven-design.md#when-rules-meet).
  Do consumers need inspectable data or only [what they can compute from it](references/syntax-semantics-pivot.md)?
  Can they [replace a stage](references/domain-algebra/algebra-driven-design.md#what-can-the-caller-replace)
  after specialization?
- **What must every adequate alternative provide?** Try to construct
  the map that relates an arbitrary implementation to the proposed one.
  For a [universal property](references/claim-appropriate-proof.md#universal-witness-contract),
  establish the competitors, direction, factorization and uniqueness.
  A [setter](references/mechanics/tambara-modules.md#which-edits-must-agree)
  can force hidden state even when a reader needs one bit. Use a weaker
  claim when it suffices.

<a id="evidence-indexed-disclosure"></a>

## Establish the consequence

Let code suggest [structure](references/latent-structure-recognition.md)
and mathematics suggest possibilities (`UNI-RECOGNIZE`). Use [focused
theory](advanced-mechanics.md) as soon as a question warrants it. Any
construction is investigable, including implicit, distributed and unlisted
ones. Reference prerequisites govern acceptance. Establish the actual
operations, hypotheses, laws, equality and limits of the correspondence.

**Which premise could change the answer?** Vary it. Seek a [deciding
observation or proof](references/claim-appropriate-proof.md#premise-guided-investigation)
against the nearest plausible mistake. Include behavior the model might
have omitted. Establish [why a probe suffices](references/semantic-compression.md)
before generalizing. Check [retained evidence](references/syntax-semantics-pivot.md#mutable-presentations-of-retained-state),
[feedback, recovery and intervention](references/system-dynamics.md) or
[resource-sensitive effects](references/resource-sensitive-effects.md)
when the claim depends on them.

Compare against the incumbent if present and ordinary native solutions.
When plausible candidates differ materially (`UNI-CONSEQUENTIAL`), complete
the [comparison](references/consequential-boundary.md) before recommending
or making a change. Try a real use and a supported change through the
caller's interface. What can another engineer now do without coordination?
Count work moved elsewhere. Keep an adequate incumbent without inventing
a challenger. Leave unranked tradeoffs unresolved.

Connect the argument to actual code. Show where the relationship holds
through permitted compositions, mutation and failure. Account for valid
uses, bypasses, enforcement and residual owners, effects, feasibility and
migration. Show a concrete benefit and, when material, how to transition.
Connect a proof about a description to what its [execution](references/composition-geometry.md)
actually does.

## Scope and decisions

Explicit `$universalist` always activates. Otherwise use it for open semantic
questions (`UNI-BOUNDARY`), even without a defect, incumbent, named boundary
or candidate. Mechanical work needs no renewed inquiry.

For construction decisions, distinguish `UNI-PRESERVE` (adequate incumbent),
`UNI-ORDINARY` (native solution, however derived), `UNI-CANONICAL` (retained
advanced construction with a demonstrated advantage and effective witness)
and `UNI-OBSTRUCT` (established obstruction). Attribute the mechanism as
`ordinary`, `card:<id>` or `derived:<name>`. Route names imply no theorem.

<a id="architectonic-composition"></a>
<a id="execution-time-reclassification-uni-reclassify"></a>

The requesting workflow owns selection, effects, form and completion.
Contribute a `candidate`, `preserve-incumbent`, `unresolved` or `obstructed`
result inline as useful. Follow [Architectonic's read-only contract](architectonic-composition.md)
when applicable. Supporting work cannot independently reopen the target,
experiment, mutate, dispatch a team or claim closure. Follow current
delegation authority. When independent questions warrant a team, use
[routing](references/workflow/team-routing.md), [bounded assignments](references/workflow/subagent-packet-contract.md)
and [root synthesis](references/workflow/subagent-orchestration.md).
Use the plan and root receipt only for [standalone decisions needing
independent addressing](references/durable-decision.md) (`UNI-DURABLE`).

When evidence may materially change a decision, [reclassify](reclassification.md)
before the next affected mutation, even within a route (`UNI-RECLASSIFY`).
Reuse unaffected proofs. Preserve historical receipts and bind new
decisions to the current [contract](references/decision-contract.json).

## Evidence and obstruction

Inspect available sources or use an authorized observation. Distinguish
absence from uncertainty. For missing evidence or authority, identify what
would resolve it and block only the dependent decision. An obstruction
requires attributed, reproducible counterevidence stable under the relevant
comparisons, an effectivity account, closure of constructive alternatives
for that claim, a falsifier and a reopening condition. A failed attempt
alone leaves the question open.

## Output contract

Use the caller's domain language. Explain the deciding relationship, evidence
and consequence once. Say what would refute it or change its premises.
Recognition can finish with a supported correspondence and its limits,
without selecting a route or changing code.
For construction, authorized implementation includes required
verification, callers and migration across the full requested scope. Stop
when the requested question is settled. No extra report is needed.
