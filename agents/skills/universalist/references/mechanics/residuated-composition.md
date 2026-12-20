# Residuated Composition

Consult when the task fixes a desired composite, known surrounding
behavior, or a family of mutually constraining components. The unknown
may be discovered during inquiry. Derive what is admissible before
searching for a realization, where the actual composition supports
such a derivation. This is an available constructive move, not a
mandatory pass, new route, card, or implementation substrate.

## What operation would let the caller stop coordinating?

A client checks whether a new record belongs in a log. Other clients can
append or import while it decides. Holding a client lock across the check
and the append works only if every writer participates. What would have
to be true of a single operation at the store?

For the same bound slot, let `s` be the revision the client judged and `t`
the revision the store protects at publication. Include a missing slot as
an observable state. Suppose the following rule must hold for all pairs
of observations. Leave the request type open.

```text
passes(expect(s), t) = (s == t)
```

If two distinct observations yield the same request, use the first as
`t`. One check must pass and the other fail. The store cannot do both.
The client must therefore convey every revision distinction, including
absence. Conversely the observation itself suffices for this check.

```text
appendIf(slot, Absent | Revision(token), record)
```

Token equality must match the required revision equality. If any intervening
publication invalidates a decision, restoring the original bytes must still
change the token. Even a return to absence then needs `Absent(generation)`.

An unconditional append cannot express expected absence. Two clients can
both see absence, then one can publish before the other. Require the
store to compare after recovery and protect the binding and checked state
through publication against **every** competing writer. On conflict,
reconsider the record against fresh evidence. Resolve an uncertain outcome
before retrying. Admission and authorization remain separate.

Change the promise. If only the chosen record's key must still be free,
unrelated appends needn't invalidate a decision. An atomic insert by key
can suffice when the key captures the actual identity rule and no other
fact can change admission. The stronger revision guard could reject
required concurrent writes. Derive the check from what the decision uses.

## Composition in both directions

Name the typed composition, comparison, admitted competitors, and
required observations. For `f:A->B`, `g:B->C`, `h:A->C`, in an
ordered category with monotone composition, right residuals satisfy:

```text
g o f <= h  iff  g <= h/f  iff  f <= g\h
```

Each equivalence holds when its corresponding residual exists.
The order is the actual semantic comparison, not an assumed refinement
orientation. For relation inclusion, it denotes permitted behaviors.
A comparison in the reverse direction has different obligations.
Composition alone guarantees neither residual. In a quantaloid
(complete join-semilattice homs, composition preserving arbitrary
joins separately), both exist as joins of all admissible solutions:

```text
h/f = join { g | g o f <= h }
g\h = join { f | g o f <= h }
```

In a bicategory with the appropriate right adjoints to composition,
replace inequalities with natural bijections of 2-cells:

```text
B(A,C)(g o f,h) ~= B(B,C)(g,h/f) ~= B(A,B)(f,g\h)
```

These are right Kan extension and right Kan lifting, respectively.
They preserve witnesses of comparison, not necessarily equality.
Left Kan extension and left Kan lifting have their own dual universal
properties and need separate existence arguments. In a closed monoidal
category, internal homs similarly solve for an argument of the tensor;
Heyting implication is the residual of meet. Distinguish tensor
composition from sequential composition and effects; do not equate
different operations because all admit adjoints.

For small categories and Set-valued profunctors F:A^op x B -> Set,
G:B^op x C -> Set, H:A^op x C -> Set, composition is a coend and
the two right residuals are ends:

```text
(G o F)(a,c) = coend_b F(a,b) x G(b,c)
(H/F)(b,c)   = Nat(F(-,b), H(-,c))
(G\H)(a,b)  = Nat(G(b,-), H(a,-))
```

Use a richer enrichment only when the corresponding tensor, hom,
ends/coends and coherence exist and the required distinctions justify it.

## Derive the contract of a contextual hole

For known `f:A->B`, `g:C->D`, required `s:A->D`, and unknown
`x:B->C`, associativity and the two residuals give:

```text
g o x o f <= s  iff  x <= r
r = g\(s/f) = (g\s)/f
```

Derive this from the accepted end-to-end obligation and actual context;
do not derive it from a candidate's own behavior. The calculation is
the greatest admissible behavior for that comparison, not necessarily
a valid implementation. If only a sufficient bound or a restricted
competitor universe is available, name that weaker conclusion rather
than claim a greatest solution. Reuse a smaller direct native argument
whenever it establishes the required relationship.

For an exact composite under the declared ordered semantics:

```text
exists x. g o x o f = s   iff   g o r o f = s
```

Proof: every exact x is bounded by r; monotonicity gives
`s <= g o r o f <= s`. Conversely r itself witnesses equality.
In a preorder use mutual comparison as equality at that level.
The conclusion ranges over the declared ambient hom; equality does
not guarantee an exact solution in a narrower executable class.
A failed exactness check refutes exact solutions in that ambient
model only if the residual is genuinely greatest and equality is
adequately decided. An approximation cannot certify nonexistence
merely by failing to cover the target. Nonrepresentability, missing
evidence, and lack of effective realization are different claims.

## Finite relational witness and native lowering

For finite sets and relations ordered by inclusion, ordinary relational
composition is monotone and preserves unions. The greatest subsequent
relation is:

```text
(h/f)(b,c) iff forall a. f(a,b) implies h(a,c)
(g\h)(a,b) iff forall c. g(b,c) implies h(a,c)
```

Check both directions of residuation: each admitted pair must be safe
for every relevant predecessor/successor, and every pair satisfying
that condition belongs to the greatest relation. Lower to an ordinary
intersection, anti-join, predicate or bitset when useful. If a
normalizer maps several input cases to the same key, the permitted
outputs at that key are the intersection of their output sets. An
unreachable key is unconstrained by this obligation, not necessarily
authorized by the public API. When exactness is required, a key that
collapses inputs with different required singleton outputs gives an
empty intersection and refutes exact factorization through that key.

For example, let three cases at one key permit `{red, blue}`, `{blue, green}`
and `{green, red}`. Each pair admits a common response. The whole group
admits none. No downstream rule using only that key can always return one
valid response. Work back to the producer, recover a distinguishing fact
within the permitted budget and authority, or place the choice where that
fact is available. If the key is revisable, isolating any one case suffices
for this one-step choice. These three partitions are incomparable and their
only common coarsening fails. There is no unique coarsest adequate partition.
If every permitted outcome must remain available, intersecting away options
can itself violate the contract. For continuing decisions preserve the required
[successor behavior](../effects-and-coalgebras.md#derive-state-from-continuations) too.

For predicates P,Q treated as relations from a singleton, the same
law relates strongest relational postconditions, weakest liberal
preconditions, and the most permissive safe relation. Total
correctness additionally needs progress/termination; relational
partial correctness alone admits the empty relation. If each reachable
key must produce an output, verify a permissible choice exists at
each such key; if every specified behavior is required, prove coverage
or the appropriate equivalence. Preserve effects, ordering, authority,
resource bounds and relevant observations at their actual owners.
A relation may be nondeterministic, partial or noncomputable even
when it is the exact semantic residual.

Restricting the competitors to total deterministic functions with
inclusion does not in general preserve residuals. For example a
function f reaches only one of two keys, and h prescribes one output
there. If the other key has two possible outputs, two total functions
satisfy the obligation and are incomparable; no greatest total
function contains both. Do not broaden the implementable class
silently to claim a greatest executable solution.

### How many keys must survive?

Suppose the encoder sees the full case and may choose any partition.
A deterministic handler sees only the key and owes one permitted reply.
Cases and replies are finite, each case allows at least one reply, and
there are no other observations or constraints. Two questions lead to
different constructions.

**Fewest keys.** Find the smallest set of replies meeting every case's
allowed set (a minimum hitting set). Assign each case to a selected reply
it accepts. Conversely, the replies used by any adequate handler meet
every set and number at most one per key. This proves the optimum in key
count. It gives no efficiency guarantee for finding it.

**A key derivable from every adequate key.** Join cases that share a
permitted reply by an edge. Each edge can be merged in some adequate
partition, leaving other cases separate. A coarsest adequate partition
must therefore merge every connected component. It exists exactly when
each component has a common reply. Then the components work, and every
adequate block lies inside one component.

For `A:{p}, B:{p,q}, C:{q,r}, D:{r}`, A and D force different replies.
With two keys, B must join A and C must join D. Yet `A | BC | D` is
adequate and its middle key cannot tell those two groups apart. Even a
unique optimum by size can be impossible to recover from another design.
If the consumer needs the exact menu instead, group by equal menus.
Revisit the argument for future operations, restricted encoders or lookup.

### Common actions under uncertainty

For a one-step guarantee over finite sets, let `K(v)` be the nonempty set
of cases consistent with the actor's information `v`, including a known
goal `g`. Suppose the promise must hold for every permitted response.
In case `s` let `A(s)` be the enabled, authorized actions within budget.
Let `R(s,a)` be the set of permitted responses, with effects, refusal,
failure or noncompletion where relevant. Let `G(s,g)` specify acceptable
responses independently of the candidate.

```text
Good(s,g) = {a in A(s) | R(s,a) is nonempty and R(s,a) is a subset of G(s,g)}
Safe(v,g) = intersection of Good(s,g) over s in K(v)
```

Work backwards to find a common action, or forwards to find which goals
a given action guarantees. A command outside the intersection is
inadmissible or fails to establish the promise in some compatible case.
Any member works throughout the group. Show how to select one effectively
from the available information.
Represent successful completion without a reply as an outcome when applicable.
An empty response relation cannot witness delivery.

Suppose two slots hold `A,B` in an unknown order. Either layout admits a
slot for `A`, but the good sets `{0}` and `{1}` have empty intersection.
Learning the layout after committing is too late. A timely, stable layout
bit would suffice. An authorized owner can instead resolve `select(A)`
against the binding at use, keeping the layout private. The empty intersection
rules out only the blind slot choice. An available query before commitment
changes the [strategy](../effects-and-coalgebras.md#who-can-choose-an-outcome).

## Mutually determined components

Fix h and the intermediate object B. In a residuated ordered setting,
f -> h/f and g -> g\h form an antitone Galois connection. Alternating
them gives closure operators:

```text
C(f) = (h/f)\h
D(g) = h/(g\h)
f <= C(f); C(C(f)) = C(f); C is monotone
```

And dually for D. Closed pairs satisfy g=h/f and f=g\h.
This is an Isbell-style polarity (in appropriate quantale-valued
matrix/enriched settings, Isbell hulls). Investigate it when both
producer and consumer contracts remain revisable. Mutual saturation
does not imply exactness, unique preference, executable realizability,
or discovery of B. With Boolean conjunction and target false, the
maximal pairs (true,false) and (false,true) are incomparable; their
componentwise join violates the target. Do not equate alternating
closure with globally optimizing multiple unknowns, or force a choice
without a governing requirement.

## More than two inputs

For a functor M of several variables, investigate a right adjoint in
one argument with the others fixed, or coherent multivariable
adjunctions when all relevant variables admit them:

```text
D(M(a1,...,an),b) ~= Ai(ai,Ri(a1,...,omit ai,...,an,b))
```

Check variance, naturality and compatibility of the claimed family;
a collection of local solvers alone does not prove a multivariable
adjunction. This extends contextual contract calculation to
multi-input constructions without forcing their flattening into
binary sequential execution. A virtual double category can express a
multi-input cell before a composite horizontal arrow is available.
Do not assert an equipment, representable composite or adjoint merely
because a typed obligation is expressible. See
[double-category mechanics](double-categories.md) for the actual laws.

## Correspondence, effectivity and scope

Distinguish semantic admissibility, required exactness/coverage, and
effective realization. Expose the missing premise when one fails.
Compare the native realization and its invalidation costs to an
ordinary alternative. Reuse [claim-appropriate proof](../claim-appropriate-proof.md)
and [resource-sensitive effects](../resource-sensitive-effects.md);
do not create a second certificate or mandatory theorem invocation.
For captured continuations, the residual of the surrounding semantics
may constrain admissible resumptions; a residual obligation is not
itself the continuation and does not establish replay or multi-shot
effect laws.

Mathematical sources: [Fujii, Enriched Categories and Tropical Mathematics](https://arxiv.org/abs/1909.07620)
for matrix composition, extensions, liftings and Isbell hulls;
[Stubbe, Categorical Structures Enriched in a Quantaloid: Categories, Distributors and Functors](https://doi.org/10.70930/tac/3d34lf7w)
for quantaloid enrichment; [Cheng, Gurski and Riehl, Multivariable Adjunctions and Mates](https://arxiv.org/abs/1208.4520);
[Cruttwell and Shulman, A Unified Framework for Generalized Multicategories](https://doi.org/10.70930/tac/mxocppsl)
for virtual double categories. The local-contract, continuation,
and native-realization uses above are engineering applications, not
theorems about a repository or evidence of agent efficacy.
