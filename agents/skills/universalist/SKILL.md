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

**Derive the laws from the use. Let the laws tell you what to construct.**

## Generative common path

**Which computations must work together?** Follow a required use to its
consequences. Keep promises, prohibitions, fixed choices, authority and
resource limits. Can the use work without the steps or divisions the
design introduced? Reuse sufficient arguments.

**What can change independently?** Vary one side of an interaction.
Compare the paths. What must agree, remain possible or happen in order?
Respect the direction of each guarantee and progress owed after failure.

**Derive the next question.** Leave part of the use arbitrary. Supply
a permitted input, caller or reply. What does the whole now require of
that part? Make each demand you cannot yet express the next unknown.
Repeat on it. If demands keep growing, look for a
[rule generating them](references/domain-algebra/algebra-driven-design.md#generate-the-questions-a-part-must-answer).

Can every part obey the proposed laws while the whole fails? Can the
laws exclude a required use? Try to build either witness. Use it to
revise the operations, their relationship or the division of work.
Show how the operations meet each other's demands and deliver the promise.

**Who decides when?** Vary the owner or timing of an open decision.
What must now cross the boundary? Can the decision disappear? Seek one
strategy for the whole group of cases that actor cannot distinguish.
Branch only on information available then. Can freedoms that work
separately be offered together? Keep every promised choice with its owner.

Count occurrences of `ABA` as a subsequence, gaps allowed. Join arbitrary
chunks in order using only their summaries. Append one A. The increase
in the answer gives the `AB` count. Prepending A reveals `BA`. Repeat on
`AB` with a trailing B or leading A to recover the counts of A and B.
Every exact summary must determine all five answers. Do they suffice?

```text
count(w, xy) = sum over splits w = uv of count(u, x) * count(v, y)
```

Each match splits once at the cut. The empty pattern counts once.
All other terms use those five counts. Four counters suffice because
each A/B pair has one order, so `#BA = #A * #B - #AB`. For a stream
that only appends single events, just the prefixes A, AB and ABA suffice.

**Generalize in the reasoning. Specialize in the realization. Prove the connection.**

## Where does the design still have freedom?

Follow the question that changes the design or its proof. One can suffice.

- **What can this component forget?** Hold its view fixed. Could a permitted
  [continuation](references/effects-and-coalgebras.md#derive-state-from-continuations)
  require different answers? For one acceptable action, find a
  [choice valid across the whole group](references/mechanics/residuated-composition.md#finite-relational-witness-and-native-lowering).
  Could a [later question](references/semantic-compression.md#what-could-the-reader-ask-instead)
  replace stored information? Distinguish
  [a smaller encoding](references/mechanics/residuated-composition.md#how-many-keys-must-survive)
  from one recoverable from every adequate implementation.
- **Who can make the decision?** Can an
  [operation remove caller coordination](references/mechanics/residuated-composition.md#what-operation-would-let-the-caller-stop-coordinating)?
  Show how each
  [participant](references/effects-and-coalgebras.md#separate-decision-makers)
  can act with the facts, authority and resources available then, across
  covered replies. Keep their strategies compatible and
  [earlier commitments](references/claim-appropriate-proof.md#which-matches-must-survive)
  consistent across futures.
- **What determines the whole computation?** Could [one input reveal
  the operation](references/mechanics/yoneda-coyoneda.md#when-can-a-layout-be-data)?
  Derive the
  [primitive operations and equations](references/domain-algebra/algebra-driven-design.md)
  from use. Can you interpret a program through its parts? Check
  equivalent descriptions still agree, including
  [mixed cases](references/domain-algebra/algebra-driven-design.md#when-rules-meet).
  Do consumers need inspectable data or only
  [what they can compute from it](references/syntax-semantics-pivot.md)?
  Can they [replace a stage](references/domain-algebra/algebra-driven-design.md#what-can-the-caller-replace)
  after specialization? Which stages can they
  [combine freely](references/claim-appropriate-proof.md#which-stages-can-callers-combine)?
- **What must every adequate alternative provide?** Try to construct
  the map that relates an arbitrary implementation to the proposed one.
  For a [universal property](references/claim-appropriate-proof.md#universal-witness-contract),
  establish the competitors, direction, factorization and uniqueness.
  A [setter](references/mechanics/tambara-modules.md#which-edits-must-agree)
  can force hidden state even when a reader needs one bit. Use a weaker
  structure claim when it suffices.

## Establish the consequence

Let code suggest [structure](references/latent-structure-recognition.md).
Consult the [derivation atlas](references/derivation-atlas.md) as soon as
theory helps. Explore implicit, distributed or unlisted constructions.
Prove the operations, laws and interpretation the claim needs.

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

Compare against the incumbent when present and ordinary native solutions.
When plausible candidates differ materially, complete the
[consequential comparison](references/consequential-boundary.md) before
recommending or making a change. Try a real use and a supported change
through the caller's interface. What can another engineer now do without
coordination? Count work moved elsewhere. Keep an adequate incumbent
without inventing a challenger. Leave unranked tradeoffs unresolved.

Connect the argument to actual code. Show where the relationship holds
through permitted compositions, mutation, aliasing and failure. Account
for valid uses, bypasses, enforcement and residual owners, effects,
feasibility and migration. Intermediate mathematical structure may
disappear during native lowering; prefer the least burdensome adequate
realization, not the least sophisticated derivation.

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
