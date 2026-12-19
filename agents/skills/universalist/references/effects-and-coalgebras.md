# Effects, Coalgebras, and Context-Stable Morphisms

These artifact families cover systems that are not just static syntax or migration. Distinguish static description composition, context framing, effect interpretation, behavioral unfolding, and comonadic situatedness.

## Effect signatures and handlers

Use when operation syntax is mixed with execution, logging, retries, validation, explanation, simulation, or runtime policy.

Code shape:

```text
data Operation = ...
data Program = Pure(value) | Perform(Operation, continuation)
handleTest : Program -> TestResult
handleProd : Program -> RuntimeResult
handleAudit : Program -> AuditTrace
```

Universal reading:

```text
free effect syntax + handlers as interpreters
```

Proof signals:

```text
testHandler(program) == expectedFixture
observe(prodHandler(program)) == expectedObservation
handler omits operation case -> compile/test failure
```

First seam examples:

- one workflow command;
- one retryable operation;
- one audit/emission operation;
- one plugin/rule operation;
- one test handler for an existing service call.

When the question is which resource assertions an effect establishes or preserves,
use [resource-sensitive effects](resource-sensitive-effects.md). Effect syntax,
ordinary monad strength, and Tambara context coherence alone do not establish
assertion-level framing or independence of the required observations.

## Applicative / Day static descriptions

Use when an effectful computation's full operation/dependency shape is known before intermediate results are available.

Description shape:

```text
StaticPlan a
pure    : a -> StaticPlan a
combine : Day StaticPlan StaticPlan a -> StaticPlan a
```

or an equivalent free-applicative/indexed representation.

Day reading:

```text
indexed/static descriptions compose by Day convolution;
a monoid multiplication supplies applicative combination;
interpreters execute, analyze, price, document, or audit the same description.
```

Use for:

- build task graphs with statically known dependencies;
- request batches;
- configuration/form/CLI descriptions;
- independent validation plans;
- static tool-operation plans;
- cost, capability, or input analysis before execution.

Proof signals:

```text
represent(a) star represent(b) ~= represent(a tensor b)
analysisInterpreter(plan) agrees with executionInterpreter(plan) on declared structure
unit and associativity hold under normalization
all legal supported decompositions contribute
```

Guardrails:

- select a free monad/monadic syntax when later operation structure depends on earlier results;
- static/applicative structure does not prove runtime effect commutativity;
- parallelization still requires Freyd centrality, observational commutativity, or resource-disjointness;
- decomposition enumeration and normalization require an effective resource model.

### Worked lowering: component-local plans, globally ordered phases

Suppose components independently declare registration and readiness actions,
while the requirement is that every registration succeeds before any readiness
announcement. A finite ordinary lowering is:

```text
Plan = { register: List<Action>, announce: List<Action> }
empty = { [], [] }
combine(p,q) = { p.register ++ q.register, p.announce ++ q.announce }
run(p) = runSequential(p.register); only on success runSequential(p.announce)
```

Unit and associativity follow from list concatenation, but composition is not
commutative within a phase. Moving a phase-2-only description past a phase-1-only
description preserves the interpreted order: registration still runs first.
Reversing two registrations need not preserve observations. The runner, not
construction order, owns phase order. Compare against the required phased
semantics; do not preserve an incumbent trace that violates the accepted rule.

This is a specialized engineering example of separating definition structure
from execution structure. Gibbons, Kidney, Schrijvers, and Wu develop the richer
applicative/Day construction in [Phases in Software Architecture, sections 3–4](https://www.cs.ox.ac.uk/jeremy.gibbons/publications/phases.pdf).
A two-list implementation need not claim to realize that entire construction.

The operation shape must be available before results; value-dependent later
actions require an explicit dependency or monadic sequence, not captured stale
values. Test exact within-phase order, cross-phase barriers, empty phases, and
an early registration failure with no later announcements. Cancellation,
partial external effects, and recovery retain explicit runtime owners. This
removes duplicated phase orchestration, not effect-order or failure obligations.

## Context-stable profunctors / Tambara modules

Use when the problem is not how descriptions combine or how effects execute, but how one generalized transformation remains valid when an admissible context is added around both endpoints.

Shape:

```text
(M, tensor, I)       context world
L : M x C -> C       source action
R : M x D -> D       target action
P : C^op x D -> V    generalized capability
frame_m : P(a,b) -> P(L(m,a), R(m,b))
```

Universal reading:

```text
context acts on endpoint worlds;
Tambara structure frames a profunctorial capability through that context.
```

Use for:

- one validator or observation reused under tenant, evidence, policy, or capability context;
- repeated product/coproduct residual handling behind lenses, prisms, or mixed optics;
- a domain/wire or read/write boundary whose endpoint contexts differ;
- a bare local capability that should be closed under every legal context;
- a capability that must expose coherent behavior for all supported contexts;
- typed context changes requiring a dependent/double-categorical action.

Proof signals:

```text
frame_I(p) ~= p
frame_(m tensor n)(p) ~= frame_m(frame_n(p))
dimap(f,g,frame_m(p)) ~= frame_m(dimap(f,g,p))
interpret(frame_m(p)) == frameSemantics(m, interpret(p))
```

If an optic/residual representation is used:

```text
interpretOptic(m,decompose,rebuild,p)
  == dimap(decompose,rebuild,frame_m(p))
```

Guardrails:

- a `Context<T>` wrapper, Reader parameter, middleware stack, or dependency-injection container is not automatically a Tambara module;
- Tambara framing does not prove effect commutativity, parallelism, duplication, discard, or resource independence;
- optic interpretation/composition does not prove Get-Put, Put-Get, Put-Put, validation, provenance, or business laws;
- a generalized Tambara module may not be representable by a concrete function/module functor;
- free/cofree context closure requires a finite, bounded, symbolic, queryable, or otherwise effective presentation;
- this Tambara terminology is distinct from equivariant Tambara functors.

## Behavioral coalgebras

Use when behavior unfolds over time and is best specified by transitions plus observations.

Code shape:

```text
data State = ...
data Input = ...
data Observation = ...
step : State × Input -> State
observe : State -> ObservationResult
```

Universal reading:

```text
stateful behavior as coalgebra; no finality claim follows from having step/observe
```

Proof signals:

```text
trace(step, observe, initial, inputs) == expectedTrace
invalid transition is rejected
claimed-equivalent states remain equivalent under permitted future continuations
```

First seam examples:

- one protocol state transition;
- one scheduler transition;
- one actor mailbox step;
- one stream processor state update;
- one domain lifecycle with external observations.

### State-dependent replies

When the exposed interface determines the meaningful replies, retain that
dependency instead of assuming one undifferentiated input set:

```text
expose : State -> InterfacePosition
advance : (s : State, reply : Reply(expose(s))) -> State
```

For `p(y) = sum_i y^E_i`, this is the data of `State -> p(State)`: choose the
position exposed by each state and a successor for each reply at that position.
A terminal position can have no replies. Keep the fixed-input model above when
it already expresses the contract; indexed notation alone proves no ownership.

Two pending requests can expose the same phase and reply shape yet require
different continuations. Preserve the operation identity or other deciding
relation through the actual reply owner. Exercise reversed delivery, replacement,
and cancellation alongside valid current delivery. A phase tag alone cannot reject
a stale invocation; a blanket consume-once rule cannot preserve required multi-shot
delivery. Native handles, callbacks, or owner-managed transitions may suffice.
Parsing, freshness, authority, and aliasing still need their actual enforcement.

For a claimed temporal adapter between directed containers, also check the
[backward lift laws](mechanics/comonads-as-spaces.md#backward-lift-laws).
Source: Niu and Spivak, *Polynomial Functors*, July 17, 2024 draft, Definition 4.18
and Example 6.67; the software cases are engineering applications.

### Who can choose an outcome?

Separate actions the participant can issue from replies the environment may
supply. Two commands that reliably select `A` and `B` let the caller choose
either. If each command can return either value at the server's discretion,
the same values are possible but neither is guaranteed. This may be exactly
right when the server owns the choice. Preserve the actual allocation of
authority, including restrictions on what the caller may force.

For a promised goal, exhibit one implementable strategy. Histories the actor
cannot distinguish from authorized observations and remembered actions must
lead to the same decision rule. Branch on a reply only after it arrives.
For example, if the goal itself arrives after preparation, the same preparation
must still support every promised selection. Separate strategies that commit
early to different goals fail. Once the choice binds, preserve the commitment
and any remaining rights, including cancellation only where promised.

Use [common actions](mechanics/residuated-composition.md#common-actions-under-uncertainty)
for a single decision. Over several rounds, follow each covered response to
the next decision with the information actually retained. Establish progress
under the stated scheduling and failure assumptions. Safe steps alone can
loop forever. Use the stated probability or fairness criterion where relevant.

### Separate decision makers

Can a plan that works with all the facts be implemented where decisions
are made? In a finite deterministic one-step problem, give each actor one
action variable per local view. Reuse it wherever that view recurs. Impose
the required joint outcome for every allowed combination of views. A
satisfying assignment gives local tables if those actions and tables are
realizable. A conflict can identify which missing observation matters.

Two devices see private bits `x` and `y`. All pairs occur. They cannot
communicate and must emit bits with `a(x) XOR b(y) = x AND y`. Every input
pair permits an answer. XOR the four equations together. Each local action
appears twice and cancels, but the right side is one. No such local tables
exist. If the required result is instead `x XOR y`, each can emit its own
bit. For the original goal, an authorized timely message carrying `x`
would let the first device emit zero and the second emit `x AND y`.

Only the specified information boundary has been ruled out. Account for
actual communication rights and timing. In continuing interactions use
the [history and strategy](#who-can-choose-an-outcome) available at each
decision, including progress and permitted refusals.

### Worked discriminator: current equality is not behavioral equality

Suppose `NotSent` and `SentConfirmationUnknown` both display `pending`, but the
required response to retry is `Send` in the first state and `Reconcile` in the
second. A quotient to the display string loses information needed by a permitted
operation. A single deterministic `retry(pending)` cannot satisfy both cases.
Keep the states distinct and preserve the required reconciliation path; rejecting
all retries is not an adequate repair when fresh sends must remain available.

For a deterministic totalized transition model, include outputs, effects, and
failures in the trace observation and test a candidate relation against:

```text
s ~ t implies Obs(run(s, inputs)) = Obs(run(t, inputs))
for every finite permitted input sequence, including the empty sequence
```

A relation preserved by each step, with equal required step observations, gives
an induction over these traces. Infinite behavior, divergence, fairness,
probability, and nondeterminism need their own stated semantics; finite trace
agreement is not automatically bisimulation or a liveness proof. Bounded tests
are falsifiers unless they exhaust the declared finite model.

This is ordinary coalgebraic reasoning, not a claim that the implementation is
a final coalgebra. See Rutten, [Universal coalgebra: a theory of systems](https://ir.cwi.nl/pub/4802).
Before a state quotient or representation change, connect this continuation test
to the observation vocabulary; a list of present projections is insufficient.

### Derive state from continuations

Work backwards from a distinguishing observation. Suppose a crash restores two
jobs as `pending`. Neither exposes its dispatch history until `resume` followed by
`retry`. If those retries require different actions, recovery must make the
distinction available by the time `retry` decides. A tag introduced only after both histories
have been restored identically cannot recover it. An authoritative delivery
record may already determine it within budget. Preserve its identity, lifetime
and lookup failures if relying on it.

For finite deterministic systems with exact finite-trace observations, this
reasoning can derive the state space. Start by grouping reachable states with
equal required current observations. Split a group when an input differs in
required availability, observable output, failure or effect, or leads to
different groups. Repeat until stable, using only admitted inputs and the
specified refusal semantics. Each split has a witness, either that input or
that input followed by an earlier distinguishing suffix. Each strict split
increases the number of groups, bounded by the number of states. At stability
the step argument above proves sufficiency. Thus no exact implementation
using only the retained state can merge different groups in this model.

Use that result as a proof or design aid. A native representation may keep
extra distinctions. For [a permitted choice](mechanics/residuated-composition.md#finite-relational-witness-and-native-lowering)
or a stronger observation model, derive the relevant refinement or preservation
relation before identifying states.

### Interacting state and effect laws

When an operation changes admissible state, model the transition rather than
certifying a checked value and an unrelated mutation API separately:

```text
T<I,J,A>                         success changes I to J and returns A
then : T<I,J,A> x (A -> T<J,K,B>) -> T<I,K,B>
```

The middle indices must match. Represent failure states and recovery explicitly;
success indices cannot silently describe a failed or cancelled operation. Lower
to an existing tagged transition result, opaque capability, or indexed API only
where the host can enforce it. Aliasing, stale external authority, and bypasses
remain separate obligations; phantom indices alone do not enforce ownership.
Atkey's [Parameterised Notions of Computation](https://bentnib.org/paramnotions-jfp.pdf)
develops the underlying start/end-state parameterization. Use it when the
interaction changes legal composition, not merely to rename a state machine.

## Comonad coalgebras / situated objects

Use when the problem is not primarily how a state evolves, but how an object is coherently situated inside a local neighborhood, scope, dependency region, evidence context, capability region, or other spatial world.

Code/mechanics shape:

```text
C : S -> S
epsilon : C => Id
delta : C => C . C
h : E -> C(E)
```

Reading:

```text
C(E)       E-valued local views
h(e)       the local context assigned to e
epsilon    e is the center of its context
delta      local contexts of nearby points agree coherently
```

Proof signals:

```text
epsilon(h(e)) == e
C(h)(h(e)) == delta(h(e))
restrict(germ, smallerValidHalo) preserves center meaning
continuousBoundary preserves required halos and labels
```

First seam examples:

- a symbol plus scope/call/test/ownership neighborhood;
- an endpoint plus tenant/principal/policy/persistence neighborhood;
- a task plus evidence/provenance/capability neighborhood;
- a schema object plus mappings/constraints/report neighborhood;
- a component plus provider/dependency/configuration neighborhood.

## Co-Kleisli extension / context-consuming rules

Use when local rules consume structured context and callers repeatedly rebuild
that context at other positions or between passes. Distinguish consuming context
`f : W<A> -> B` from assigning a coalgebra structure `h : A -> W<A>`.
A comonad supplies extension without requiring each value type to have an `h`:

```text
extract : W<A> -> A
extend  : (W<A> -> B) x W<A> -> W<B>
then(f,g)(w) = g(extend(f,w))        f : W<A> -> B; g : W<B> -> C
```

For pure total rules, require these equations under the declared observations:

```text
extend(extract,w) = w
extract(extend(f,w)) = f(w)
extend(g,extend(f,w)) = extend(v => g(extend(f,v)),w)
map(k,w) = extend(v => k(extract(v)),w)
duplicate(w) = extend(v => v,w)
extend(f,w) = map(f,duplicate(w))
```

An independently supplied `map` must be a lawful functor and agree with these
definitions. The first three equations make `extract` the identity and `then`
associative; they do not assert a universal property. See the standard
[Comonad interface and laws](https://hackage.haskell.org/package/comonad-5.0.10/docs/Control-Comonad.html).
Uustalu and Vene's [Comonadic Notions of Computation](https://doi.org/10.1016/j.entcs.2008.05.029)
develops context-dependent semantics; the following lowering is an engineering example.

### Worked lowering: immutable focused views

Let `View<A>` contain a finite nonempty immutable vector `xs` and a valid focus
`i`. All elements are already authorized for this view. Empty input and invalid
indices stay outside this carrier and receive explicit boundary handling; do not
invent a default element to manufacture total extraction.

```text
extract({xs,i}) = xs[i]
refocus({xs,i},j) = {xs,i:j}                           0 <= j < length(xs)
map(k,{xs,i}) = {xs: [k(x) for x in xs], i}
extend(f,w) = {xs: [f(refocus(w,j)) for j in indices(w.xs)], i: w.i}
```

Refocusing shares the same immutable input snapshot. Extension preserves shape
and focus while replacing every label with its rule result. This derives the
laws by pointwise equality: extraction selects the original focus, and nested
extension applies the same rules to the same refocused views.

Suppose normalization doubles the focused number and validation requires every
number in the view to be even. At focus zero of `[1,3]`:

```text
normalizeHere(w) = 2 * extract(w)
validateHere(w) = all(x % 2 == 0 for x in w.xs)
then(normalizeHere,validateHere)({xs:[1,3],i:0}) = true   derived view [2,6]
```

Replacing only the center yields `[2,3]` and false: the second rule sees stale
neighbors. A second negative witness is refocusing by re-fetching a mutable
source: after it changes to `[2,4]`, `extend(extract,w)` no longer equals the
original `[1,3]` view. Test both against the stable-snapshot implementation,
including singleton views, every valid focus, and the boundary rejection cases.
Bounded examples falsify mistakes; the pointwise argument supplies the general
law under the stated pure, total, immutable assumptions.

Lower to an existing record/cursor and loop or a staged immutable traversal, not
a generic comonad runtime. Translate one caller, compare its complete derived
view with the required semantics, then retire its bespoke reconstruction. Keep
a simple environment argument when no reconstruction/composition obligation is
removed: `W<A> = E x A` with `extend(f,(e,a)) = (e,f(e,a))` is already lawful.

Snapshot acquisition, authorization, failure, cancellation, and external writes
retain their owners. These laws do not permit extra reads, capability widening,
effect duplication, parallelism, or reassociation of effectful rules. A closure
capturing mutable data is not a stable snapshot. No performance gain follows:
nested extension can repeat whole traversals; compare complete staged, memoized,
or fused workloads before claiming improvement. When inspectable positions or
composable refocusing witnesses matter, use only the
[directed-container recipe](mechanics/comonads-as-spaces.md#directed-container-lowering)
rather than loading density, basis, or sheaf machinery.

## Density comonads, bases, Day products, and spatial framing

Use density when local patch types generate the situated world:

```text
P : B -> S
<P> = Lan_P P
```

A subbasis generates a candidate spatial structure. A basis additionally permits canonical reconstruction of every situated object from basic patches. Example coverage alone is not density.

When two such spatial description worlds have a meaningful product of patches, first construct the external-product vocabulary on `B1 x B2`. Call the result a Day convolution only after naming one shared/product index world, its tensor/unit or promonoidal kernel, both reindexings, a density-Day comparison map, and an isomorphism, observational-equivalence, or bounded-approximation witness.

This is a description-level composition of locality descriptions, not a replacement for center/coherence, halo, continuity, or resource laws. External-product patches alone do not prove a Day equivalence.

When a local generalized transformation must remain valid while its halo/context expands, a Tambara action may frame it:

```text
frame_m : Capability(a,b)
       -> Capability(m act a, m act b)
```

The context/halo family must form an honest ordinary, promonoidal, or dependent action. The framing law must preserve center, restriction, labels/provenance, and continuity where those observations matter.

## Selection rule

- Choose **free monadic syntax/effects** when later operation structure may depend on earlier results or the main smell is dynamic sequencing with many interpreters.
- Choose **free applicative / Day static descriptions** when the whole operation/dependency shape is known before results and static analysis matters.
- Choose **Tambara/contextual-morphism structure** when one profunctorial capability must survive several context extensions.
- Choose **behavioral coalgebra** when the main smell is ongoing behavior with duplicated transition/observation logic.
- Choose **co-Kleisli extension** when one coherent refocusing/extension operation can replace repeated context reconstruction between local rules; an ordinary view and loop can suffice.
- Choose **comonadic spatiality** when locality, neighborhoods, restriction, local/global identity, or continuity are semantic.
- Combine static/applicative descriptions with a Freyd runtime when plans are inspectable but execution order remains effectful.
- Combine Tambara framing with a Freyd runtime when an effectful capability must retain residual/context semantics but order remains observable.
- Combine Tambara framing with comonadic spatiality when a transformation must remain valid under lawful halo/context extension.
- Combine free effects with behavioral coalgebra when a workflow program drives a stateful runtime.
- Combine behavioral and comonad coalgebras when a situated process both evolves over time and must preserve its local context.

Guardrail: a type named `Context<T>` is not evidence of a comonad or Tambara module, and a binary static-plan combinator is not evidence of Day convolution. Require the relevant laws, effective representation, and a code/test delta.
