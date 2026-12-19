# Claim-appropriate proof

Use the applicable section when a decision-critical premise needs investigation,
a model result needs implementation correspondence, or a representation-independence,
universal-construction, lawful-transformation, or bounded-approximation claim is
live. Inquiry needs no finished proof. Reuse the existing argument; this module
adds neither a packet nor a route. Ordinary boundary contracts already carry
their construction and preservation laws.

Use [universal witnesses](#universal-witness-contract) for universal claims,
[transport](#transport-across-interpretations) when moving an argument between
worlds, [determination](#determination-before-cancellation) before inferring a
stronger equality, and [endpoint correspondence](#endpoint-specific-correspondence)
only for lifting or distinguishability claims. When a recursive definition
changes, ask whether [restriction](#restricting-a-recursive-solution)
preserves its old answer. Keep each check inside the existing argument.

Keep claim kind separate from realization strength. A lawful categorical model
(`structure`) is not automatically a universal construction (`universal`).
Use the existing proof-profile surface; do not add a workflow or route.

For a **structure** claim, establish its defining data, hypotheses, equality, and
applicable laws, with the correspondence and preservation required by the claimed
implementation domain. Use a direct argument, deciding observation, law check, or
counterexample as appropriate; effectivity is an obligation of an effective
realization claim. An `F`-coalgebra needs a functor and a well-typed structure map;
additional behavioral guarantees and finality need their own evidence.
An observation vocabulary needs preservation and, before quotienting,
adequacy under required future continuations, not a fabricated Yoneda argument.
A lawful transformation needs its hypotheses and observation-preserving equation;
performance or resource improvements need their own evidence.

Information hiding can realize an abstract interface of operations, laws, and
sanctioned observations without exposing its representation. To claim representation
independence, establish a relation preserved by public construction and every
permitted operation, with agreement on required observations and future continuations;
account for aliasing, lifetime, effects, and bypasses where relevant. For a functional
abstraction `alpha: R -> A` and matched unary operations, the commuting obligation is
`alpha o op_R = op_A o alpha`; observations must agree through `alpha` as well.
Use the appropriate simulation or relational argument when a functional abstraction
is not justified. Do not force this model onto every interface or infer the claim
from opacity. If distinctions are quotiented, the equivalence must respect permitted
operations and required future observations, not merely today's examples.

Lower caller burden is a context-relative design benefit, not an initiality,
finality, parametricity, equivalence, or uniqueness proof. Preserve the selected
claim's existing proof profile; an ordinary encapsulation needs no invented
universal construction, and a genuine universal claim still needs its witness.

## Laws in admitted contexts

Establish a compositional law over the values, environments, and operations its
claim actually admits. For higher-order syntax, an induction includes application:
evaluation must preserve the proposed relation for every function and argument
admitted by that case. Lawful primitives, well-typed maps, or naturality alone do not establish
this closure. A result for closed source-definable functions does not cover a
larger semantic function space. If a smaller lawful domain suffices, justify its
admission and closure under the required constructors, substitution, application,
and handlers; retain every source-required valid use. An unsupported theorem may
require correcting its domain or interpretation rather than changing sound code.

When an observation retains shared input, state, evidence, or another result,
preserve the required joint observation with that context. Equality under an
isolated observation or marginal law need not support substitution there. For
independent fair bits `U` and `V`, returning `U` and returning `V` have the same
marginal law, but `(U,U)` has only diagonal outcomes while `(U,V)` has four.
Derive which relationships the accepted observer can distinguish; do not impose
joint equality on an intentionally marginal contract. Matching pairwise marginal
laws also does not establish the full joint law for three or more values. Use a
small exact contextual witness when it decides a live uncertainty, not a universal
test quota.

For effectful continuations, distinguish retaining an already acquired value,
executing a future operation again, and replaying a recorded occurrence. Equal
requests do not make distinct occurrences interchangeable when the contract
observes them. Independence of fresh responses needs the declared host or effect
model; new allocation or a copied random seed does not establish it. Preserve
required effect counts, ordering, failure, cost, and replay behavior separately
from a result-distribution claim. Reuse native operations and evidence; these
distinctions require no general probability framework or new effect protocol.

## Which matches must survive?

A replay can answer two identical requests in reverse order and still
pass a check of their sum. If order matters, hold the requests fixed,
exchange the replies and inspect what each call received. Accept the
reversed transcript against its own ordered answers. If the consumer
only needs the total, the sum can suffice.

When comparing histories, start from what the contract binds. Follow a
known occurrence to its recipient. Restrict the later match to the part
that must persist. Does it agree with the earlier match there? Across
several views, use one assignment on their overlaps. Check a composed
route against an independently known association. Deriving the expected
recipient from the very maps under test would guarantee agreement.

An unresolved match can become clear later. A choice due before a reply
must work across the permitted continuations that still look alike then.
Hold what was known fixed and vary the later reply. Do the comparisons
quietly change an earlier commitment to fit each ending?

Allow private names to move together. Where a transfer changes the owner,
check the authorized change and any promised history. Stop if the existing
binding already establishes the relationship.

[Blanchi et al.](https://arxiv.org/html/2612.28457v1#A2) use restriction
of symmetries in a proof about games. The software contract determines
which matches matter here.

## Premise-guided investigation

When resolving uncertainty can change the construction or deciding proof, ask:
**which premise supports the conclusion, and what available evidence would
separate it from a plausible alternative?** Inspect source when it can decide the
question; use an already-authorized safe experiment only when needed. Reuse a
sufficient argument without manufacturing doubt, a dependency graph, a competing
model, or a probe quota. The argument may still be developing.

Follow dependencies, but also inspect the relevant source-permitted behavior that
the model omits: ingress, recovery, aliases, effects, or observations may cross its
boundary without appearing in its proof. Reuse the receiving workflow's independent
coverage evidence; a candidate-authored list of transitions cannot certify its own
completeness. Focus on behavior material to the claim, not a speculative whole-system
inventory. Missing access stays evidence debt, not proof of impossibility.

For example, `check receipt; perform external effect; persist receipt` cannot get
an at-most-once guarantee merely from a two-state model that combines the effect
and receipt into one transition. The deciding premise is atomicity across their
actual owners. Inspect that boundary or, when authorized, interrupt after effect
commit but before durable receipt and then recover. Observe the external effect
count, not just the final receipt. Two distinct logical operations with identical
payloads remain a required-valid control when the contract distinguishes them.

A transaction covering both operations or evidenced durable external idempotency
may support a construction; their mere names do not. Otherwise keep the affected
guarantee unresolved or expose its residual failure behavior. A local enum cannot
supply missing external atomicity. A contradiction may require changing the model's
states, operations, observation, or interpretation rather than patching the code to
conform to a false model. Accepted requirements remain binding.

Return the deciding discriminator through the existing argument. Its execution
must already be authorized by the current task. In read-only analysis, propose
rather than execute an experiment. A new premise does not authorize a
production fault injection, nested workflow, or separate evidence store.

## Claim-directed correspondence

Keep structural lawfulness, a theorem about a model, and its application to the
implementation separate. Select the weakest adequate connection for the actual
claim, not a complete simulator or equivalence proof by default. For a function
`alpha` from relevant real traces to model traces, one sufficient safety transfer is:

```text
alpha(T_real) subseteq T_model
Bad_real(t) => Bad_model(alpha(t))
no trace in T_model is Bad_model
therefore no trace in T_real is Bad_real
```

The abstraction must cover the claimed real initial states and transitions and
preserve the violation being excluded. A model may overapproximate behavior; it
must not silently omit a real counterexample. Successful recorded traces alone
establish neither that coverage nor impossibility. Use a relation/simulation or
direct argument when a functional abstraction is inappropriate; this equation is
one sufficient form, not a new required representation.

A successful model plan needs realization of that particular witness, including
its preconditions, observations, authority, effects, failures, and resources. An
overapproximation can contain spurious successes. A behavioral replacement needs
the promised equivalence or refinement under required continuations; do not infer
it from one-way safety transfer. Eventual completion needs its own progress and,
when relevant, scheduling/fairness assumptions, not just an invariant.

Often the actual implementation admits a smaller direct certificate:

```text
Init(s) => I(s)
I(s) and R(s,a,s_next) => I(s_next)
I(s) => P(s)
```

For all admitted initial states and relevant implementation transitions `R`,
induction establishes `P` on reachable states. Cover ingress, recovery, and external
behavior relevant to the claim at their actual owners; do not call a restricted
surrogate `R` complete. Reuse an adequate native proof or existing model rather than
requiring a second implementation. A property-specific proof view need not replace
production state or preserve observations outside that property; its limitations
must not be inherited by the production contract.

When a machine-checked proof supplies evidence, bind the actual theorem statement,
definitions, assumptions, admitted initial states, goal, source version, and
implementation interpretation. Check trusted assumptions and unfinished proof
placeholders using the proof system's facilities. Kernel acceptance validates the
formal statement, not its intended meaning or its parser/implementation connection.
A short definitional proof can be exactly the benefit of a sound construction;
proof length is not evidence strength. Keep runtime-cost claims separately grounded.

## Universal witness contract

A claim of a **universal construction**, including recognition of an existing
implementation, additionally requires
an explicit diagram, admissible competitors and maps, factorization equations,
and a uniqueness argument. Apply the implementation and budget obligations to the
realization actually claimed; abstract existence does not establish an effective
algorithm. The full profile is:

```text
Existence:
  the repository-native artifact or bounded approximation can be built.

Preservation:
  required observations, invariants, compatibility, and effects commute.

Mediation:
  every admissible competitor has the required comparison path.

Canonicality:
  the structure-respecting comparison is unique under the declared equivalence;
  any normalization used to decide it has a justified correspondence to that equality.

Effectivity:
  construction, comparison, validation, interpretation, and invalidation fit
  the budget.

Falsifier:
  identify what would violate a required equation, coverage or uniqueness.
  A lawful equivalent realization may satisfy the same universal property.
```

Opacity, a single public interpreter, canonical IDs, and removal of bypasses
may enforce a representation. They do not by themselves prove mediation or
uniqueness. Show why every admissible competitor factors and why two mediators
with the required equations are equal under the declared equivalence. Tests can
falsify a claim or exhaust a finite universe; sampled success is not a universal
proof. Any restriction of the competitor universe must come from requirements
or an explicitly bounded claim, not from excluding an inconvenient alternative.

The universal object includes its legs, projections, injections, or other named
structure. Uniqueness compares mediators that respect that entire structure; an
isomorphism of the underlying carrier alone does not establish it. Multiple
factories may realize the same universal construction, while a single factory
may expose a non-universal one.

When a universal claim fails, locate the missing obligation before choosing the
next discriminator: no admissible artifact has been constructed; an admissible
competitor has no mediator satisfying the equations; or two inequivalent mediators
satisfy them. The first needs a construction or a scoped impossibility argument,
the second a factorization witness or counterexample, and the third a uniqueness
argument or a distinguishing observation. A failed candidate or unavailable proof
does not establish that every construction is obstructed.

A missing universal proof is evidence debt about that stronger claim, not an
obstruction to an adequate structure-only implementation. Nominate the weaker
honest artifact when it suffices, without silently retaining universal wording.

For a claimed universal lawful refinement, distinguish extracting justified
specifications from repairing executable behavior; use
[resource-sensitive effects](resource-sensitive-effects.md#a-core-refines-specifications)
when frame preservation is the live law. Check the comparison direction and
required-valid behavior under the actual order and morphisms.

## Transport across interpretations

Before moving a result through an interpreter, name the source and target maps
and distinguish **preservation** (source evidence implies target evidence) from
**reflection** (target evidence implies source evidence). Carry an explicit
witness when its equations supply the needed transport and eliminate repeated
construction or search.

For example, let `p: E -> B` and `s: B -> E` satisfy `p o s = id_B`. The map `s`
is a section of `p`: it builds a representative of every admitted `B`. A covariant
functor `F` carries that witness because it preserves composition and identities:

```text
F(p) o F(s) = F(p o s) = F(id_B) = id_F(B)
```

An ordinary builder plus projection and this round-trip law may therefore remove
repeated realization logic across interpreters. The opposite round trip is not
required. Check that the builder is an actual admissible map and the interpreter
satisfies the relevant functor laws; partial, effectful, or context-dependent code
needs its corresponding model and preservation argument. A bare epic or another
property quantified over all maps in the ambient category is not automatically
preserved by an arbitrary functor. Do not transport an unproved universal claim
merely because an artifact has been translated, or reflect equality through a
lossy interpretation without a determination argument. Resource savings still
need the existing workload evidence.

When a translated resource can be split, duplicated, or independently consumed,
ask whether those permitted uses have source realizations. Preserving composition
alone does not establish that a valid target decomposition lifts to a compatible
source decomposition. Require that correspondence for the claimed uses, not
invertibility of every abstraction or linear ownership of every resource.

For example, copying `review_complete = true` cannot turn one native invocation
into two independent reviews or transfer its credit to another subject. A shared
report can support several conclusions when its evidence actually supports each;
sharing evidence does not manufacture independent events or authority. A lossy
status may suffice for display while a credit decision still needs the original
subject, invocation, scope, and limitations. Preserve the contract's actual rules
for sharing, division, and consumption; do not prohibit duplicable permissions or
divisible budgets. Reuse an adequate native argument without adding a resource
registry, proof framework, or separate pass.

## Restricting a recursive solution

Suppose the old result is uniquely determined by `x = T(x)`. The new
result satisfies `y = U(y)`. To reuse the old answer, show that the
actual restriction `R` gives an admissible old result and that

`R(U(y)) = T(R(y))`.

Then `R(y)` solves the old equation, so uniqueness identifies it with
`x`. Equality at this solution suffices. A law for every admissible input
can cover future changes. A different ranking or recursion scheme may
therefore need no rank comparison. Match both the decomposition into
children and the rule on those children, or prove the composite directly.
Check the map execution actually uses. An available isomorphism between
the same types need not expose the same children.

If the old equation has several solutions, solving it proves membership
only. For `T` the identity on bits, both bits solve the equation.
Preserving a particular answer needs a selection argument or direct
comparison. Use uniqueness up to the promised observation when that
suffices. Effects, cost and progress transfer only to the extent the
argument covers them.

## Contextual cancellation

Distinguish round-trip conversion, operation preservation, and replacement inside
admissible contexts. Writing `f # g` for first `f`, then `g`, the inverse
laws `p # q = id` and `q # p = id` do not alone justify
`(f # p) # (q # g) = f # g` when reassociation is not established. Identify the
laws used by that cancellation at the actual interfaces. In an established
category, reuse the ordinary isomorphism argument; do not manufacture extra
obligations. For boundary-sensitive composition, use the
[scoped-law discriminator](domain-algebra/algebra-driven-design.md#scope-laws-to-the-actual-composition).

Place the adapter between a relevant producer and consumer when distinguishing
claims. An encode/decode pair that preserves a returned value but forces suspended
work has not established identity under required demand or effect observations.
Conversely, an adapter already proved transparent under the governing composition
needs no new framework. Check permitted contexts and operations material to the
claim, including scope, lifetime, sharing, authority, and required traces. Use an
adequate direct argument or simulation rather than demanding all-purpose
contextual equivalence. A standalone round trip supplies only its stated equation.

## Choice independence before erasure

Before removing a representation choice from the semantic contract, establish
that permitted operations and required future observations cannot distinguish
admissible choices. For construction witnesses `w1,w2`, an equation such as
`op(x,w1) ~= op(x,w2)` must use the required observation relation, preserved
under subsequent permitted operations, not merely equality of today's result.
Prove independence before erasure; opacity alone does not establish it. A private
witness may remain useful for execution without becoming part of semantic identity.

Distinguish independence from canonicalization. Multiple lawful constructors need
no preferred representative when the contract depends only on their common
meaning. Do not add a normalizer, registry, or unique factory unless an actual
consumer requires that choice. Canonical serialization or externally stable keys
can supply such a requirement; interchangeable internal representations alone do
not. Costs remain part of the engineering comparison, even when semantic
observations agree.

Ask whether apparent modes are disjoint cases or overlapping capabilities. An
object can satisfy multiple properties without needing an exclusive tag. Retain
distinctions that govern authorization, provenance, revocation, replay, identity,
or lifetime; an already-public tag is an observation and removing it needs the
applicable compatibility authority. Pair an erasable construction-choice example
with a permitted continuation that distinguishes a consequential choice. Neither
hiding a tag nor establishing ordinary representation independence proves
mathematical univalence. Reuse the existing correspondence argument; no additional
proof system, workflow, or mandatory packet is required.

## Determination before cancellation

From `h o a = h o b`, infer `a = b` only if the evidence determines those maps.
A monic `h` permits this cancellation for every admissible pair; separation on
the relevant range or a direct argument may suffice for the particular pair.
Dually, from `a o e = b o e`, an epic `e` permits cancellation uniformly; a
generating input family can suffice for the actual claim. Do not demand global
monicity or epicity when the narrower determination argument already closes it.

For example, equal absolute values do not determine signed values. A status
normalizer can hide duplicate effects. Agreement on generated inputs can miss
required imported or legacy states. Before a test or interpreter's equality is
used to prove a stronger internal law, establish adequate observers or generators
for that inference. If the requirement is intentionally only the sanctioned,
lossy observation, preserve that observation and its required continuations;
there is no obligation to expose the representation or prove literal equality.

## Endpoint-specific correspondence

Use this discriminator only when a transformation claims to lift target
operations or distinguish source operations. A functor preserves identities and
composition of already composable source maps. For each relevant endpoint pair,
the correspondence is `C(x,y) -> D(Fx,Fy)`: **faithful** means injective on this
hom-set, and **full** means surjective. The required property may be proved for a
relevant family of pairs without a manual exhaustive matrix. A global mapping
of operation names does not establish either property.

Include empty source hom-sets when lifting is claimed. If distinct endpoints
`x,y` collapse to one target object, its identity lies in `D(Fx,Fy)` even when
`C(x,y)` is empty. An adapter that erases a tenant, owner, capability, or state
index can consequently admit a transition with no permitted source realization.
Retain the relevant index or provide an explicit admissible adapter when the
requirement demands it.

Do not impose full faithfulness on an intentionally forgetting interpretation
or on composition preservation alone. Even a fully faithful functor can identify
isomorphic objects: strict endpoint identity, authority, and literal source
composability need their own argument when required. Full faithfulness by itself
does not supply those stronger guarantees.

## Recovery across layers

Start at the actual suspended state. Can the lower layer realize the recovery
the next layer needs from there? Suppose lower states `0,1` expose matching
middle states. Only `0` is visible at the top. The middle layer can return
from `1` to `0`, but the bottom allows only identities and `0 -> 1`. Each
layer can reach an observation of its own. Suspended at lower `1`, the
composite cannot reach a top observation.

For endpoint recovery, reaching a suitable representative can suffice. If
a path matters, match its required effects and order too. A second debit
followed by a refund restores a balance while changing the payment history.
For controller guarantees, show the [strategy](effects-and-coalgebras.md#who-can-choose-an-outcome)
available from that state.

Migration also needs a way to construct or obtain a corresponding destination
state and resume under the promised contract. Lifting every required step
from existing representatives says nothing about a state with no representative.
A target that represents only `x` in a system with isolated states `x,y`
can lift every identity from its own states and still fail to import `y`.

## Realization strength

State claim strength:

```text
literal
effective realization
bounded approximation
```

These strengths apply independently to structure and universal claims. A bounded
approximation states its domain, included and excluded behaviors or competitors,
possible losses, evidence strength, and refinement condition. It must not erase
required distinctions or reject required-valid behavior without declaring the
remaining requirement residual or obstructed. Neither disposition discharges it.

## Source and application boundary

Eugenia Cheng, [*The Joy of Abstraction*](https://doi.org/10.1017/9781108769389):
§§16.4, 16.6 and 18.3–18.4 (pp. 211–217, 243–244) for structure-respecting
uniqueness; §§15.5–15.6 and 20.5 (pp. 201–204, 302–305) for split witnesses and
functorial transport; §§15.3–15.4 and 22.6 (pp. 194–200, 336–337) for cancellation
and determination; §21.5 (pp. 322–327) for full and faithful functors. Page numbers
are printed pages. The builder, adapter, observer, and failure-diagnosis guidance
above is an engineering application under the stated hypotheses.

*Algebraic World Model: From Exploration to Proofs*,
[sections 4.3–4.4 and appendix C.6](https://arxiv.org/html/2610.40503v1), motivates
premise-directed investigation and the distinction between model proofs and
implementation transfer. The trace conditions, direct certificate, and receipt
example above are engineering applications, not a mandatory reproduction of its
pipeline or evidence of Universalist efficacy.

Beatrice Szilvasy, [*Univalent Non-Associative Categorical Structures*](https://arxiv.org/abs/2611.00068),
motivates scoped associativity, context-respecting isomorphisms, and establishing
choice-independent envelope composition before erasing the choice. The envelope's
univalence theorem assumes univalent base categories and a fully equalizing
adjunction, not an arbitrary adjunction. The scoped-law, state/suspension,
cancellation, and representation-choice guidance here is an engineering
application, not a proof that an ordinary API is univalent or evidence of improved
agent efficacy. No duploid implementation or formalization is required by these
examples.
