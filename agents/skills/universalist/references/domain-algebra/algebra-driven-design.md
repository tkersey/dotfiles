# Domain Algebra Discovery

Use to formulate and derive task-relevant operations, equations, carriers,
observations, algorithms, and proofs, including before a boundary problem or
candidate abstraction is named. A grounded required use is enough to begin.
Let mathematical knowledge suggest hypotheses and concrete evidence discriminate
them. Reuse the existing inquiry and adequate derivations; this is not another
stage, report, trigger identifier, or prerequisite for mechanical realization.

The techniques below adapt Sandy Maguire's *Algebra-Driven Design*, especially
"What Makes a Good Algebra?", "Tiles", "Scavenger Hunt", and "Deriving
Implementations". The authority, effect, migration, and proof qualifications are
Universalist's engineering application, not additional claims made by the book.

## Grow the algebra from required uses

```text
required uses -> useful operations -> interacting equations and observations
             -> revised vocabulary or carrier -> native realization
```

Start with the human-facing purpose and representative required uses, including
an awkward composition or boundary case when one is relevant. Do not begin by
assuming the incumbent container or a preferred categorical construction. For a
first-use boundary, use attributed requirements rather than invented historical
implementations. Examples expose missing behavior; they do not define the whole
admitted domain.

Propose the smallest useful constructors, combinators, and eliminators. Relate
each proposed operation to existing operations and required observations. An
identity, distributive law, or factoring may reveal missing functionality or
remove a special case. Awkward interactions can instead expose a conflated
operation, accidental constraint, or false law. Investigate the interactions
that decide this seam, not an exhaustive operation-pair matrix.

Keep the vocabulary compositional, task-relevant, parsimonious, and orthogonal.
Investigate task-grounded generalizations; retain them only where the equations
and a material dividend support their actual realization. A
convenient derived operation can stay when its relation to the smaller basis is
clear and it reduces caller knowledge; parsimony does not require forcing callers
to reconstruct every useful operation. Compare complete caller contracts and
source-supported changes under the existing law-preserving dominance rule.

Attribute equations to accepted requirements, justified derivations, or candidate
regularities. Names, existing code, and generated laws do not grant requirement
authority. Resolve a contradiction against that authority: either the proposed
law, the observation, or the representation may be wrong. Do not weaken an
accepted obligation merely to obtain a familiar algebra.

## Discharge derived obligations under their actual hypotheses

A required law may follow from a smaller law family instead of needing an
independent proof. When using that implication to remove repeated obligations,
keep the derivation and the hypotheses actually used with the existing proof
and invalidators. Generalizing a carrier, operation, or admissible map can break
the implication while the derived law remains required. Reprove the affected
implication or supply independent justification; reuse unaffected derivations.
Seek weaker sufficient hypotheses when they simplify the artifact without
weakening its contract.

For a multiplication-preserving map `f` from a monoid `A` to a monoid `B`:

```text
u = f(e_A)
u = f(e_A * e_A) = u * u
```

This proves that `u` is idempotent. If `u` is invertible, cancel it to obtain
`u = e_B`; a group target suffices but is stronger than that proof needs.
Another sufficient hypothesis is that `e_B` is the target's only idempotent.
For an arbitrary monoid target, multiplication preservation alone does not
establish identity preservation. Take Boolean conjunction, with identity `true`,
and `f(x) = false` for every source value:

```text
f(x * y) = false = false AND false = f(x) AND f(y)
f(e_A) = false != true
```

Thus a translation from reversible pipelines to a broader family admitting
projections cannot retain unit preservation merely because binary composition
still agrees. Mapping every pipeline to a fixed nonidentity idempotent normalizer
preserves binary composition while changing the empty pipeline's behavior.
Keep the required unit law and establish it under the new assumptions.

Likewise, comparability for every pair in a total order implies reflexivity by
taking both endpoints equal. Removing comparability removes that derivation;
reflexivity still needs justification. These are applications of Cheng,
[*The Joy of Abstraction*](https://doi.org/10.1017/9781108769389), sections 10.1–10.2
(printed pp. 118, 121–122) and 13.2 (pp. 150–152); the pipeline example is an
engineering application of the nonidentity-idempotent counterexample.

When a coherence theorem reduces a family of equations to generating laws,
retain its hypotheses and exact generated family. Samples satisfying the
generators do not themselves prove that entire family. Cheng's section 24.7
(printed pp. 383–384) explains the distinction between local axioms and their
global consequences. Judge removal of implementation checks separately: a
mathematically derived property may still supply distinct implementation
evidence.

## Scope laws to the actual composition

Before reassociation, fusion, or flattening, identify the actual operation,
required observations, and evaluation boundaries. Distinguish a global law,
a law on a closed fragment, and a sufficient condition for this rewrite. When
a candidate law fails globally, seek the smallest relevant condition under which
it holds; do not force the law or discard every lawful fragment. An accepted
requirement remains binding. Reuse established function-composition or lawful
monad laws when they cover the operation; effects alone do not invalidate them.

Grouping can determine the extent of suspension even when component order is
unchanged. A small pure model with Boolean state illustrates two connection
operations, one passing a value and one passing a suspended producer:

```text
strict(f,g)(s) = g(f(s))
delayed(f,g)(s) = g((t -> f(t)), s)
f(s) = not s
g(s) = unit
h(producer,s) = s                         -- ignores the suspended producer

delayed(strict(f,g),h)(false) = false
strict(f,delayed(g,h))(false) = true
```

The first groups the state change inside the ignored producer; the second passes
the changed state to the consumer first. This is not a counterexample to ordinary
function composition. It refutes an unrestricted regrouping of these mixed
connections. Keep a composition tree or an explicit boundary when needed rather
than flattening into a sequence that permits arbitrary regrouping. A narrower
native operation or a lawful fragment may suffice; no generic non-associative
framework or runtime law registry follows.

Read-only is not sufficient to move an observation across suspension. In ordinary
state-monad notation, compare computations that each return another computation:

```haskell
snapshot, deferred :: State Bool (State Bool Bool)
snapshot = do { x <- get; pure (pure x) }
deferred = pure get
```

Run the outer computation at `False`, then the returned computation at `True`:
`snapshot` returns `False`; `deferred` returns `True`. Neither writes state.
When the state is unchanged they agree, so that control alone misses the defect.
Use the actual demand, observation time, scope, and required trace, not a proxy
such as no mutation or unchanged ordering. Local associativity properties in a
mathematical model are not automatically ownership, purity, or closure-allocation
properties in its implementation.

Reuse the existing law and invalidators. A sufficient safe-rewrite criterion need
not recognize every safe case; require completeness only when the claim needs it.
Failure to establish a sufficient condition is unresolved evidence, not proof of
inequality. Keep resource claims separate from semantic agreement. For adapter
cancellation or representation erasure, use the corresponding sections of
[claim-appropriate proof](../claim-appropriate-proof.md#contextual-cancellation).
These examples apply Szilvasy's non-associative perspective; see its
[source boundary](../claim-appropriate-proof.md#source-and-application-boundary).

## Let contradictions select the carrier

In the book's scavenger hunt, `both(a,b)` should combine rewards commutatively.
Returning a list exposes order that the intended reward observation does not
need. Replacing the list with a set removes order but also erases multiplicity:
two distinct awards of one point must still count twice.

For this observation, derive a bag (multiset) with additive counts:

```text
count(r, combine(a,b)) = count(r,a) + count(r,b)
combine(a,b) ~= combine(b,a)
combine(a,empty) ~= a
combine(combine(a,b),c) ~= combine(a,combine(b,c))
combine(singleton(r),singleton(r)) !~= singleton(r)
```

Here `~=` compares every reward count. Associativity, identity, and commutativity
follow pointwise from count addition; idempotence is a non-law. A native count map
or an equivalent representation can realize this without a public algebra
framework. A list behind an adequate observation boundary is not automatically
wrong; choose by the actual preserved observations and consumer obligations.

Ask both questions: **which distinctions does the representation introduce that
the domain does not require, and which would the simplification erase that the
domain does require?** Preserve the answer through public construction, permitted
operations, and future observations, not only current examples. An ordered audit
trace cannot be quotiented to a bag. Bounds, overflow, identity, provenance, and
failure behavior retain their actual contracts. Commutative reward accounting
neither permits reordering external effects nor proves effect-safe retries.

## When rules meet

A binary operation on two extensions needs an answer for an input from
each. Reading a combined operation back on each side is easy when the
sides are closed. Going the other way can leave gaps even if the old
answers agree wherever both apply. Find a required mixed input. What
do the old answers and laws force there, including on the next use of
its result?

- If the answer is forced up to the required observations, derive it
  and check that it works with the other cases. A forced entry alone
  need not complete the operation.
- If several distinguishable completions work, use the discretion the
  contract grants. Leave a reserved choice to its owner. Prove uniqueness
  only if the claim needs it.
- If none works in the proposed representation, ask what result it
  cannot express. Try a native expression or changed carrier while
  preserving old distinctions and behavior. A fixed format may rule
  that out. Scope any impossibility accordingly.

**Do the parts implement the required whole?** Derive the joint behavior
independently and check the proposed order against it. Suppose only the
final bit matters and the joint request must set it. Two operations that
each leave the bit unchanged commute, yet both orders fail on `0`.
Clearing then setting works on either input. Reversing the order fails.

What if the caller can [replace the second operation](#what-can-the-caller-replace)
later? Clearing then setting and setting twice both finish at `1`.
Replace the second step with the identity and the results are `0` and
`1`, respectively. For one run of two pure bit functions, the intermediate
bit suffices to evaluate any new second function. Neither original
function needs to be recovered.

For example, two filters each retain all regions and all service levels.
One excludes west/slow, the other east/fast. Starting with all four
combinations, applying both leaves east/slow and west/fast. Neither
filter alone expresses that answer. Keep both predicates if conjunction
suffices. Rebuilding the product invents two options. Always returning
the two survivors loses options when either filter is absent. A service
owing one valid region for each requested level can use the same two
choices in all four configurations. An exact listing cannot.
Derive conjunction here from the requirement to satisfy both filters.

For an algebraic example, keep bottom, top and four distinct atoms
`p,q,r,s` with pairwise meet bottom. One extension adds `A` above exactly
`p,q,r` among the atoms, another adds `B` above `p,q,s`. In each table
the remaining atom meets the new element at bottom. Preserve all old
products and distinctions. Their mixed meet must lie above `p,q` and
below both `A,B`. Neither extension element qualifies, as witnessed by
`r,s`. No old element qualifies either. Intersection of subsets of the
four atoms realizes both tables with just one further result `{p,q}`.
This proves a tight bound on distinguishable results, with no commitment
to a new stored tag. With just bottom and top shared and one interior
element on each side, either chain order or incomparability works.

For recursive cases, a rule extending a whole smaller structure by one
layer already has to handle mixed inputs at that layer. Agreement across
sizes cannot supply a missing rule. For proof reuse after an extension,
check [the actual recursive step](../claim-appropriate-proof.md#restricting-a-recursive-solution).

## Derive the operation carrier from a required law

Required observations can constrain admissible operations before an implementation
or familiar structure has been selected. Here is a derivation, not a recipe for
every domain. Let `P` be finite and admit every binary labeling `w : P -> {0,1}`.
For a fixed parameter choice, hypothesize a total reindexing `f : P -> P`, independent
of the labels, with `T_f(w)(p) = w(f(p))`. Require preservation of the number of
ones for every admitted labeling. For the singleton labeling `w_q` at each `q`:

```text
count1(w_q) = 1
count1(T_f(w_q)) = |{p in P : f(p) = q}|
conservation => every fiber of f has size one => f is a permutation
```

Conversely, a permutation preserves the count by bijective reindexing. Thus the
law selects the carrier under these hypotheses; a native index permutation may
replace independent movement implementations. One generic conservation argument
can serve them all, but each concrete operation still needs its actual mapping
and correspondence to required behavior. Establish bijectivity for imported maps
at their admission owner; the word `permutation` does not validate an arbitrary
index list. No generic group interface or new construction card is required.

Keep the hypotheses visible. A restricted reachable-state domain may not contain
the singleton labelings; count preservation there does not prove global bijectivity.
A nonbijective map preserves counts on every constant board. Label-dependent
selection or recoloring also falls outside this fixed-reindexing derivation.
Revisit the argument rather than silently extending its conclusion.

The law chooses a carrier, not the required member. Opposite rotations both
preserve counts; an asymmetric required observation distinguishes them. Mathematical
invertibility neither authorizes an inverse operation nor proves reversibility of
external effects or affordability under a budget. Preserve those separate contracts.

A histogram can be a sufficient **proof view** for showing that an absent color
cannot appear, while being insufficient to decide a positional goal or implement
the next required transition. Use that view for the property without quotienting
production state unless its full observation/continuation obligation also holds.
Use [claim-directed correspondence](../claim-appropriate-proof.md#claim-directed-correspondence)
when moving the property to the implementation; a complete second simulator is
not required. The dividend is obligations genuinely removed, net of the remaining
per-instance correspondence, admission, and migration work.

The permutation example is motivated by *Algebraic World Model: From Exploration
to Proofs*, [section 2.5](https://arxiv.org/html/2610.40503v1#S2.SS5). The fiber-counting
derivation and software guidance here are Universalist's application, not a
reported theorem or coding-agent efficacy result from that paper.

## Derive a unifying observation

When observations independently traverse or simulate the same structure, ask
whether a smaller observation with sufficient residual state can derive them.
The book replaces separately maintained reward and completion traversals with:

```text
step : Maybe Input -> Challenge -> (Multiset Reward, Challenge)
```

The result contains emitted rewards and the residual challenge. `Nothing` allows
immediate progress without another external event: after a gate consumes its
matching input, its reward can be emitted now, but the same input must not also
satisfy a second sequential gate. Derive reward accumulation and completion from
this semantics rather than coordinating two implementations of event dispatch.

For a pure, deterministic transition core, a native
`transition(state,event) -> (outputs,nextState)` is an analogous candidate, not
a mandated architecture. Show how each required observation is recovered and
how related residual states remain related under permitted continuations.
Today's equal status is insufficient when the next event distinguishes states.
Effectful, nondeterministic, partial, or resource-sensitive behavior needs its
actual observation and simulation argument; do not silently replace it with the
pure model. Output descriptions are not permission to execute effects.

Unify production meaning, not independent verification. Preserve an independent
oracle when it supplies distinct proof; do not consolidate it onto the very
transition being checked. Keep an adequate existing owner instead of adding a
second transition abstraction.

## Use a simple model to free the implementation

When useful for a consequential replacement, a compact initial encoding can
represent the algebra's operations as data and interpret them through the
accepted observations. It can be a reference model, not the required production
representation. Establish its connection to the accepted semantics before using
it to judge a successor; an incumbent implementation is not automatically an
oracle.

For a translation `T` between representations, the comparison is:

```text
Obs(optimized(T(program), inputs)) = Obs(reference(program, inputs))
```

Include required traces, failures, and residual behavior in `Obs`. A
structure-preserving or simulation argument may discharge more than samples;
keep its hypotheses and evidence strength explicit. The model is optional:
retain a sufficient initial implementation, direct proof, or existing oracle.
Do not require a second implementation, an IR, or an interpreter framework.
Performance claims need the actual host workload, not semantic agreement alone.

For law-adequacy countermodels, generator/observer coverage, and discovered-law
admission, use [property-test derivation](property-test-derivation.md) only when
that proof is live. Reuse the existing discriminator and required-valid control.

### Preserve access structure when it enables a realization

For a pure fixed-width filter, fixed offsets, coefficients, and their combination
can remain visible until a target chooses a direct loop, fused traversal, or
reusable window. An opaque callback can compute the same values while hiding
dependencies useful to that target. A shift/scale/add vocabulary exposes neighbor
reuse; width and coefficients may be known at construction while each run supplies
fresh input values. Preserve boundary behavior and required numerical order;
equal real-number formulas do not establish floating-point equivalence.

A restricted vocabulary helps only if it expresses the required computations.
Specializing one width cannot reject other required-valid widths: generate an
adequate specialization or retain a general path. Keep an inspectable description
when a consumer needs analysis or rewriting; a direct native implementation may
suffice otherwise. A pure intermediate used only by the next operator may disappear
when no required observation, identity, sharing, or resource behavior depends on it.
Neither a graph nor materialization is compulsory.

This engineering example applies the construction/execution distinction and
explicit access structure in Singh's
[*Computing Without Processors*](https://doi.org/10.1145/1978542.1978558),
printed pp. 49–52. It supplies candidate representations, not a measured speedup.

## Derive a compositional summary, not a framework

Consider an ordered integer trace of resource acquisitions and releases. Required
observations are final usage and whether any prefix violates the bounds `0..C`,
given initial usage `u`. Chunks must be summarized and recombined without rescanning
their elements. This is an engineering derivation, not an example from the book.

A chunk's net change alone loses intermediate violations. Derive the information
needed by concatenation: `S = (delta, low, high)`, where `low` and `high` are the
minimum and maximum prefix sums, including the empty prefix. Every prefix of
`a ++ b` is in `a`, or in `b` after adding `a.delta`; therefore derive:

```text
combine(a,b) = (
  a.delta + b.delta,
  min(a.low,  a.delta + b.low),
  max(a.high, a.delta + b.high)
)
empty = (0,0,0)
summarize(a ++ b) = combine(summarize(a), summarize(b))
valid(u,C,s) = (u + s.low >= 0) and (u + s.high <= C)
```

The carrier is summaries of finite traces, not arbitrary unchecked triples.
Concatenation supplies closure, identity, and associativity on that carrier;
the prefix decomposition proves the homomorphism. Native constructors should
produce valid summaries or validate imported summaries before trusting them.
For `[+3,-2]` and `[+4,-1]`, the summaries are `(1,0,3)` and `(3,0,4)`;
their combination is `(4,0,5)`. At `u=0, C=4`, the final usage is acceptable
but the trace is not. Prefix minima likewise preserve underflow detection.

Three fields and one native operation may suffice. Ordered chunk summaries can
be recombined or maintained incrementally; associativity does not license
permuting chunks. Use exact arithmetic or account for the host's overflow behavior.
The summary proves the supplied trace's accounting property, not that concurrent
external effects follow that trace. Keep per-event identity, audit, and failure
observations separately when required. Compare workload and storage costs before
claiming a speedup; a direct loop can remain better for a single scan.

The mathematical structure derives what must be retained and how to compose it.
No generic algebra interface, new public boundary, or construction card is required.

### What must a chunk retain?

Vary the consumer of the preceding example. Assume exact integers, legal starts
`0 <= u <= C`, no external lookup, and a scan that still reports final usage
after a violation. For fixed capacity `C`, the starts that admit a chunk form
an interval `I = [-low, C - high]`, empty when `high - low > C`. A chunk
translates its start by `delta`. The first chunk must accept the starting
usage and leave a usage the second accepts. This derives a native alternative.

```text
summary = (delta, I)
combine(a,b) = (a.delta + b.delta, a.I intersect (b.I - a.delta))
empty = (0, [0,C])
```

Shifting the second interval back by the first change gives the valid starts
for the concatenation. This proves closure and composition on trace summaries.
Different deltas change the final usage. Different intervals disagree on some
legal start. Equal summaries agree in every surrounding concatenation by the
combination law. Two always-invalid chunks with equal delta may therefore
forget their extrema. At `C=2`, `[+3,-3]` and `[-3,+3]` are such a pair.

Change one premise at a time.

- **Validity alone.** For a finished trace the interval suffices. With later
  concatenation, retain the delta whenever the interval is nonempty. For two
  distinct exits at a shared valid start, append enough unit increases to fill
  the smaller exit to capacity. The larger overflows. An empty interval instead
  gives a single absorbing failure, since no suffix undoes an earlier violation.
- **Capacity chosen after summarizing.** The pair above separates at `C=3, u=0`.
  With arbitrary capacities and final usage, every distinct realizable triple
  is distinguishable. A different delta changes the result. For different lows,
  choose a start just large enough for the less negative low and ample capacity.
  For different highs, cover both lows and set capacity just high enough for
  the smaller peak. This establishes necessary information under these premises,
  independent of encoding, memory layout or speed.
- **First violation index.** At `C=1, u=0`, `[2,-1,0]` and `[1,1,-1]` both
  summarize to `(1,0,2)` yet fail at events one and two. One repair retains
  length and the positions and values of new prefix minima and maxima. Offset
  the second chunk's positions and sums by the first length and delta, keeping
  only new records. A first crossing must set a record. In the worst case the
  required information grows with length. Even on length-`n` traces of `+1`
  and `+2` starting at zero, the smallest capacity allowing the first `i` events
  recovers their sum from first-overflow queries. Differences recover the trace.
  An exact self-contained summary for arbitrary capacities therefore needs at
  least `2^n` distinguishable values, or at least `n` bits in the worst case.

Reuse the simpler triple when it meets the real contract and cost constraints.
A distinguishing witness can settle a design without solving a minimization problem.

### What can the caller replace?

A finished value can still be an input to further work. Distinguish composing
*around* it from replacing a computation *inside* it. Compare the same two
candidates under each change the caller can actually make.

Consider a pipeline with a replaceable stage `G`. Let `e` send 0 to 1 and fix
all other inputs. Running `e` before or after the identity stage gives the same
answer on **every** input. Install a stage that sends 1 to 2 and fixes the rest.
At input 0, `G(e(0)) = 2` while `e(G(0)) = 1`. A cache of the finished table
alone loses the order of the stages. If the stage is fixed and only answers under
further pure composition matter, equal tables remain equal under every such
composition. One table suffices. Reconsider that conclusion if callers can
observe intermediate steps, effects, costs, provenance or authority.

For fixed pure total maps on one nonempty set, write the surrounding work as
`A(G) = S ∘ G ∘ P` and `B(G) = T ∘ G ∘ Q`. At each observed input `z`, consider
only pairs `(G(P(z)), G(Q(z)))` attainable under the **same** allowed stage.
Equivalence for exact answers means `S(a) = T(b)` on every such pair. Mixing
answers from independently chosen stages can reject a valid simplification.
A common implementation can still call the selected stage. Freezing its
current answer would lose that choice. A direct proof can avoid enumeration
and justify a smaller representation than storing both factors.

A useful shortcut follows if identity and every single-input replacement
are allowed and every input is observed. Agreement on those stages alone
implies agreement on *all* total stages. If `P(z)` and `Q(z)` differ, redirect
only `P(z)` to each possible value. The right answer stays fixed, forcing
`S` to be constant. Reversing sides forces `T` to be the same constant.
Otherwise `P = Q`, and redirecting one common value to every target proves
`S = T`. Either conclusion suffices. A program that can inspect the stage
or query two rows can escape this argument. For [bounded adaptive reads](../semantic-compression.md#bounded-adaptive-reads),
derive the probe family from what each execution can inspect.

This derivation uses the two directions of composition in
[Zhixuan Yang’s singleton renamings](https://gist.github.com/yangzhixuan/7f6c852ff97177c6a0b53cc229bde45c/a93f7e9534449a1bb4723cc233b6ddbf740cf229).
For a live policy switch, also check [independent changes after fusion](../syntax-semantics-pivot.md#independent-changes-after-fusion).

## Return to the existing decision

Algebra discovery supplies carriers, operations, observations, laws, non-laws,
interpreters, and falsifiers to the current nomination. It does not select a
route by itself. Keep `UNI-ORDINARY` available for a count map, local fold, or
transition function; preserve an adequate incumbent that resolves the question.
Use `UNI-CONSEQUENTIAL` before accepting materially different live candidates.
Focused theory may help discover the formulation; actual card prerequisites and
claim-appropriate evidence govern retention, not permission to inquire. Unlisted
constructions need the same proof, not registry expansion. Unknown evidence is
not `UNI-OBSTRUCT`.

A lawful structure requires its laws and interpretation. A claimed universal
construction additionally requires the relevant diagram, admissible maps and
competitors, factorization, and uniqueness argument. One interpreter, opacity,
or finite tests do not establish those claims. In supporting analysis, return the
decision-changing derivation without independently selecting a target.

The tile algebra's closure does not promise infallible external operations.
Admitted compositions need defined semantics, including required failures,
authority checks, partial effects, progress, and resource limits. None may be
removed merely to make the equations simpler.
