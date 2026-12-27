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

**Derive the construction from the relationships and laws required uses force.**

## Generative common path

**Which computations must work together?** Follow a required use to its
consequences within accepted promises, fixed choices, authority and
resource limits. Can the use work without design-invented steps or
splits? Reuse sufficient arguments.

**What can change independently?** Vary one side of an interaction and
compare paths. What must agree, refine, stay possible or happen in
order, including progress after failure?

**Derive the next question.** Leave part of the use arbitrary; supply a
permitted input, caller or reply and compute what the whole now forces
of that part. Make each unexpressed demand the next unknown and repeat,
or find a
[rule generating them](references/domain-algebra/algebra-driven-design.md#generate-the-questions-a-part-must-answer).
Test proposed laws for a wrong model that passes every law yet breaks
the use, or a required use the laws exclude; revise operations or
boundaries until demands close.

**Who decides when?** Shift an open decision's owner or timing: what
must cross the boundary, or can the choice disappear? Require one
strategy across indistinguishable cases, and check whether separate
[freedoms can coexist](references/mechanics/residuated-composition.md#can-the-freedoms-coexist)
without dropping a caller's choice.

Count `ABA` subsequences (gaps allowed), joining arbitrary chunks from
their summaries. Appending `A` exposes `#AB`; prepending `A` exposes
`#BA`. Repeating on `AB` with trailing `B` or leading `A` exposes `#A`
and `#B`. Every exact summary must determine all five. Do they suffice?

```text
count(w, xy) = sum over splits w = uv of count(u, x) * count(v, y)
```

Each match splits once at the cut (`count("", _) = 1`), using only those
five counts. Four counters suffice because `#BA = #A * #B - #AB`. With
only single-event appends, just `#A`, `#AB` and `#ABA` suffice.

**Generalize in the reasoning. Specialize in the realization. Prove the connection.**

## Where does the design still have freedom?

Follow the question that changes the design or its proof. One can suffice.

- **What can this component forget?** Hold its view fixed. Could a permitted
  [continuation](references/effects-and-coalgebras.md#derive-state-from-continuations)
  need different answers? For one acceptable action, find a
  [choice valid across the whole group](references/mechanics/residuated-composition.md#finite-relational-witness-and-native-lowering).
  Could a [later question](references/semantic-compression.md#what-could-the-reader-ask-instead)
  replace stored state? Distinguish
  [a smaller encoding](references/mechanics/residuated-composition.md#how-many-keys-must-survive)
  from one recoverable from every adequate implementation.
- **Who can make the decision?** Can an
  [operation remove caller coordination](references/mechanics/residuated-composition.md#what-operation-would-let-the-caller-stop-coordinating)?
  Separate caller choice from outcomes beyond a caller's control. Show
  each [participant](references/effects-and-coalgebras.md#separate-decision-makers)
  can act with the facts, authority and resources then available across
  covered replies, keeping strategies compatible and
  [earlier commitments](references/claim-appropriate-proof.md#which-matches-must-survive)
  consistent.
- **What determines the whole computation?** Could
  [one input reveal the operation](references/mechanics/yoneda-coyoneda.md#when-can-a-layout-be-data)?
  Derive [primitives and equations](references/domain-algebra/algebra-driven-design.md)
  from use. Interpret a program through its parts and check equivalent
  descriptions agree, including
  [mixed cases](references/domain-algebra/algebra-driven-design.md#when-rules-meet).
  Do consumers need inspectable data or only
  [what they can compute](references/syntax-semantics-pivot.md)? Can they
  [replace a stage](references/domain-algebra/algebra-driven-design.md#what-can-the-caller-replace)
  after specialization, or
  [combine stages freely](references/claim-appropriate-proof.md#which-stages-can-callers-combine)?
- **What must every adequate alternative provide?** Try to construct
  the map that relates an arbitrary implementation to the proposed one.
  For a [universal property](references/claim-appropriate-proof.md#universal-witness-contract),
  prove competitors, direction, factorization and uniqueness. A
  [setter](references/mechanics/tambara-modules.md#which-edits-must-agree)
  can force hidden state even when a reader needs one bit. Use a weaker
  structure claim when it suffices.

## Establish the consequence

Let code suggest [structure](references/latent-structure-recognition.md)
and mathematics suggest possibilities. Consult the
[derivation atlas](references/derivation-atlas.md) as soon as theory
helps, including implicit, distributed or unlisted constructions. Prove
the operations, laws and interpretation the claim needs—never an
invented universal property.

**Which premise could change the answer?** Vary it. Seek a
[deciding observation or proof](references/claim-appropriate-proof.md#premise-guided-investigation)
against the nearest plausible mistake, including behavior the model might
have omitted. Establish [why a probe suffices](references/semantic-compression.md)
before generalizing, and test whether
[candidate laws specify the intended behavior](references/domain-algebra/property-test-derivation.md#test-whether-the-laws-specify-the-intended-behavior).
Check [retained evidence](references/syntax-semantics-pivot.md#mutable-presentations-of-retained-state),
[feedback, recovery and intervention](references/system-dynamics.md) or
[resource-sensitive effects](references/resource-sensitive-effects.md)
when the claim depends on them.

Compare against any incumbent and ordinary native baseline; when
candidates differ materially, complete the
[consequential comparison](references/consequential-boundary.md) before
recommending or making a change. Test a real use and supported change
through the caller's interface, counting work moved elsewhere. Keep an
adequate incumbent without inventing a challenger; leave unranked
tradeoffs unresolved.

Connect the argument to actual code through permitted compositions,
mutation, aliasing and failure, accounting for valid uses, bypasses,
enforcement, residual owners, effects, feasibility and migration.
Intermediate structure may disappear on lowering; prefer the least
burdensome adequate realization.

## Scope, authority and reclassification

Explicit `$universalist` always activates. Otherwise use it for open
semantic questions, even without a defect, incumbent, named boundary or
candidate. Mechanical work needs no renewed inquiry.

The requesting workflow owns selection, effects, presentation and
completion. Contribute inline (`candidate`, `preserve-incumbent`,
`unresolved` or `obstructed` when useful) without adding a separate
report, plan or receipt. Supporting work cannot independently reopen the
target, run experiments, mutate or claim closure. When new evidence may
materially change a decision before the next affected mutation,
[reclassify](references/consequential-boundary.md#execution-time-reclassification)
and reuse unaffected proofs.

## Evidence and obstruction

Inspect available sources or use an authorized observation. Distinguish
absence from uncertainty. For missing evidence or authority, identify
what would resolve it and block only the dependent decision. An
obstruction requires attributed, reproducible counterevidence stable
under the relevant comparisons, an effectivity account, closure of
constructive alternatives for that claim, a falsifier and a reopening
condition. A failed attempt alone leaves the question open.

## Output contract

Use the caller's domain language. Explain the deciding relationship,
evidence and consequence once. Say what would refute it or change its
premises. Recognition can finish with a supported correspondence and its
limits, without selecting a route or changing code. For construction,
authorized implementation includes required verification, callers and
migration across the full requested scope. Stop when the requested
question is settled. No extra report is needed.
