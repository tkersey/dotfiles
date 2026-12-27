# Domain Algebra Discovery

Derive operations, equations, carriers, observations, algorithms, and proofs
directly from required uses—including behind an unchanged public interface.
Adapts Sandy Maguire's *Algebra-Driven Design* alongside engineering laws for
effects, authority, and native realization.

## Grow the algebra from required uses

Start with a use someone must finish. Remove a step the implementation
introduced. Can the caller still finish? If the answer depends on what
happens next, leave that continuation open. Look for the first point
where a later promise depends on an earlier choice. Try drawing the
boundary there, then try discharging the promise on one side.

Propose the smallest useful constructors, combinators, and eliminators
rather than mirroring the incumbent container. An identity, distributive
law, or factoring often reveals missing operations or collapses special
cases; an awkward interaction exposes a conflated operation or false law.

Attribute every equation to accepted requirements, a justified derivation, or a
candidate regularity (observed behavior is never requirement authority). Never
weaken an accepted obligation merely to obtain a cleaner algebra.

### Generate the questions a part must answer

Suppose pure total operations take finitely many arguments and compose
freely wherever types match. Each input can vary independently. Exact
observations must be available on every value (input or result) of the
appropriate type; if bare inputs cannot be observed before applying an
operation, keep raw inputs and results as separate sorts. Start with
just these observations. Given a question `q` on the output
of an operation, fix all but one argument in every permitted way. Each
expression

```text
x ↦ q(op(a, ..., x, ..., b))
```

is a question about that input. Repeat on the new questions, in every
position. A demand can involve an arbitrarily long surrounding use.
Look for a family closed under this calculation, or a rule computing
the new answers from ones already available.

Two inputs agree when every generated question gives the same answer.
Substitute agreeing inputs one at a time. Each substitution preserves
every answer about the result by construction. Hence the operations
on these classes are well defined and the original observations survive.
Conversely each generated question comes from a legal use, so any
exact compositional summary working alone must determine its answer.
This gives the coarsest such distinction. Extra questions introduced
to simplify the calculation need their own necessity argument.

For finite tables, group inputs by the original answers. When
substituting members in one argument sends results to different current
groups, split the group by the result's current group. Keep the exposing
caller as a witness. Repeat to stability. With
unbounded inputs prove closure symbolically or leave it open. Even an
exact characterization may have no compact or effective representation.

If intermediate substitutions are illegal, work with the actual joint
uses. If a participant can still [obtain information](../semantic-compression.md#what-could-the-reader-ask-instead)
or choose among outcomes, derive what one [strategy](../effects-and-coalgebras.md#who-can-choose-an-outcome)
can achieve before imposing equality of answers.

## Discharge derived obligations under their actual hypotheses

A required law may follow from a smaller law family. Keep the hypotheses used in
that derivation alongside the proof: generalizing a carrier or admissible map
can break the implication while the derived law stays required.

For a multiplication-preserving map `f : A → B` between monoids:

```text
u = f(e_A) = f(e_A * e_A) = u * u
```

So `u` is idempotent. If `u` is invertible (or `e_B` is `B`'s only idempotent),
`u = e_B`. On arbitrary monoids this fails: for Boolean conjunction (identity
`true`), `f(x) = false` preserves multiplication (`false = false ∧ false`) while
violating unit (`false ≠ true`). Generalizing reversible pipelines to a broader
family admitting projections breaks unit preservation even when binary
composition still agrees. Likewise, removing comparability from a total order
removes the derivation of reflexivity—keep reflexivity explicitly justified.

## Scope laws to the actual composition

Identify the actual operation, observations, and evaluation boundaries before
reassociating, fusing, or flattening. Grouping can change suspension even when
component order stays identical. With Boolean state:

```text
strict(f, g)(s)  = g(f(s))
delayed(f, g)(s) = g((t -> f(t)), s)
f(s) = not s;  g(s) = unit;  h(producer, s) = s   -- ignores producer

delayed(strict(f, g), h)(false) = false
strict(f, delayed(g, h))(false) = true
```

This refutes unrestricted regrouping of mixed strict/suspended connections.
Similarly, read-only does not permit moving an observation across suspension:

```haskell
snapshot, deferred :: State Bool (State Bool Bool)
snapshot = do { x <- get; pure (pure x) }
deferred = pure get
```

Run the outer computation at `False`, then the returned computation at `True`:
`snapshot` returns `False`, `deferred` returns `True`, though neither writes
state. Keep a composition tree or explicit boundary when suspension matters.

## Let contradictions select the carrier (and respect non-laws)

Ask both: **which distinctions does the representation introduce that the domain
does not require, and which would simplification erase that the domain does
require?**

- **Multiplicity without order (bag):** Combining rewards commutatively
  (`both(a, b)`) is violated by a list (exposes order) and by a set (erases
  multiplicity: two 1-point awards must count twice). Derive a bag/multiset with
  `count(r, combine(a, b)) = count(r, a) + count(r, b)`—associative,
  commutative, unital, and explicitly **non-idempotent**.
- **Compensation is not an inverse (payment lifecycle):** Under full audit,
  provider, and settlement observation, `refund(capture(p)) ≠ p`. Refund only
  cancels under a narrow net-balance projection, not trace observation.
- **Observation-relative fusion (shopping cart):** `mergeCart(a, b) = mergeCart(b, a)`
  and `addItem(addItem(c, i, q1), i, q2) = addItem(c, i, q1 + q2)` hold only
  when line order, promotions, and audit intermediates are unobserved.

## When rules meet

A binary operation on two extensions needs an answer for an input from each.
Agreement where both sides overlap does not determine mixed inputs. Inspect a
required mixed input and ask what the old answers and laws force on its next use:

- If forced up to required observations, derive it and check interaction with
  every other case.
- If several distinguishable completions work, leave reserved discretion to its
  owner.
- If none works in the proposed carrier, identify what it cannot express and
  extend or change the carrier (or scope the impossibility if the format is fixed).

**Do the parts implement the required whole?** Derive joint behavior
independently and test the proposed order against it. If the joint request must
set a bit to `1`, two identity operations commute yet both orders fail on `0`;
clearing then setting works on every input while reversing fails. If the caller
can [replace the second operation](#what-can-the-caller-replace), clearing then
setting and setting twice both end at `1`, yet replacing the second step with
identity separates them (`0` vs. `1`); for one run of two pure bit functions,
the intermediate bit suffices to evaluate any replacement second function.

**Worked examples of forced mixed results:**

- *Two filters:* One excludes `west/slow`, the other `east/fast` over
  `{east, west} × {fast, slow}`. Together they leave `{east/slow, west/fast}`—a
  subset neither filter expresses alone. Rebuilding the product invents two
  forbidden pairs; hardcoding the two survivors breaks when either filter is
  absent. Keep conjunction of both predicates for exact listing (while a service
  owing only one valid region per level can pick the same two choices in all
  four configurations).
- *Four-atom lattice:* Keep `⊥`, `⊤`, and four atoms `p, q, r, s` with pairwise
  meet `⊥`. One extension adds `A` above `{p, q, r}`; another adds `B` above
  `{p, q, s}`. Their mixed meet must lie above `p, q` and below `A, B`—ruling out
  both `A, B` (witnessed by `r, s`) and every old element. Subset intersection
  realizes both extensions with one additional result `{p, q}`, proving a tight
  lower bound on distinguishable results.

For recursive extensions across sizes, check
[restricting a recursive solution](../claim-appropriate-proof.md#restricting-a-recursive-solution).

## Derive the operation carrier from a required law

Let `P` be finite, admitting every binary labeling `w : P → {0, 1}`. Hypothesize
a label-independent total reindexing `T_f(w)(p) = w(f(p))` for `f : P → P`
requiring `count1(T_f(w)) = count1(w)` for every admitted labeling. Testing the
singleton labeling `w_q` at each `q ∈ P` gives:

```text
count1(w_q) = 1
count1(T_f(w_q)) = |{p ∈ P : f(p) = q}|
conservation ⇒ every fiber of f has size 1 ⇒ f is a permutation
```

Conversely, every permutation preserves counts. Thus the law forces the carrier
(index permutations) under these exact hypotheses—watch the hypotheses: a
restricted domain omitting singleton labelings (e.g. constant boards) does not
prove bijectivity, and label-dependent moves fall outside fixed reindexing.
The law selects the carrier, not the member (opposite rotations both preserve
counts; an asymmetric observation distinguishes them). A histogram is a sound
**proof view** for color absence without replacing positional production state.

## Derive a unifying observation

When multiple traversals independently simulate the same structure, ask whether
a single transition returning outputs plus residual state derives all of them:

```text
step : Maybe Input -> State -> (Multiset Output, State)
```

`Nothing` permits immediate progress after a gate consumes input without letting
one input satisfy two sequential gates. Verify how every required observation
recovers from `step` and that residual states stay equivalent under permitted
continuations. Unify production semantics, never the independent test oracle.

## Use a simple model to free the implementation

A compact initial encoding can serve as a reference model (not necessarily the
production representation) to verify an optimized translation `T`:

```text
Obs(optimized(T(program), inputs)) = Obs(reference(program, inputs))
```

Include required traces, failures, and residual behavior in `Obs`. Where access
structure enables optimization (e.g. a fixed-width shift/scale/add filter
exposing neighbor reuse), keeping structure visible until specialization lets
the target fuse loops without opaque callbacks—while preserving boundary rules,
floating-point evaluation order, and other required widths. For law adequacy and
countermodels, see [property-test derivation](property-test-derivation.md).

## Derive a compositional summary, not a framework

Consider an ordered integer trace of resource acquisitions and releases.
Required observations: final usage and whether any prefix violates `0..C` from
initial usage `u`, recombining chunk summaries without rescanning elements.

Net change alone loses intermediate violations. Every prefix of `a ++ b` lies in
`a`, or in `b` shifted by `a.delta`. Therefore derive `S = (delta, low, high)`:

```text
combine(a, b) = (
  a.delta + b.delta,
  min(a.low,  a.delta + b.low),
  max(a.high, a.delta + b.high)
)
empty = (0, 0, 0)
summarize(a ++ b) = combine(summarize(a), summarize(b))
valid(u, C, s) = (u + s.low >= 0) and (u + s.high <= C)
```

The carrier is summaries of finite traces (validate imported triples before
trusting them). For `[+3, -2]` and `[+4, -1]`, summaries `(1, 0, 3)` and
`(3, 0, 4)` combine to `(4, 0, 5)`—catching violation at `u = 0, C = 4` despite
acceptable final usage. Associativity enables chunking and incremental updates;
it never permits permuting chunks or substituting exact integers for host
overflow semantics.

### What must a chunk retain?

Vary one premise at a time (exact integers, legal starts `0 ≤ u ≤ C`, scan still
reports final usage after violation):

- **Fixed capacity `C`:** Valid starting usages form `I = [-low, C - high]`
  (empty when `high - low > C`). Derive:
  ```text
  summary = (delta, I)
  combine(a, b) = (a.delta + b.delta, a.I ∩ (b.I - a.delta))
  empty = (0, [0, C])
  ```
  Always-invalid chunks with equal delta may forget extrema (`[+3, -3]` and
  `[-3, +3]` agree at `C = 2`).
- **Validity alone:** Retain `delta` whenever `I` is nonempty (two distinct
  exits from a shared valid start separate by appending `+1`s until the larger
  overflows); an empty interval collapses to one absorbing failure.
- **Capacity chosen after summarizing:** `[+3, -3]` and `[-3, +3]` separate at
  `C = 3, u = 0`. For arbitrary `C`, every distinct realizable `(delta, low, high)`
  triple is distinguishable—establishing necessary information independent of
  encoding.
- **First violation index:** At `C = 1, u = 0`, `[2, -1, 0]` and `[1, 1, -1]`
  both summarize to `(1, 0, 2)` yet fail at indices 1 and 2. Keeping length plus
  new-record prefix extrema restores exactness—and in the worst case cannot be
  compressed below `n` bits: on length-`n` traces of `{+1, +2}` from `u = 0`,
  first-overflow queries recover every prefix sum and thus the entire trace
  (`2^n` distinguishable summaries).

### What can the caller replace?

Distinguish composing *around* a finished value from replacing a computation
*inside* it. Let `e` map `0 → 1` and fix all other inputs. With identity stage
`G = id`, `G ∘ e` and `e ∘ G` agree on every input; installing `G(1) = 2`
separates them at `0` (`2` vs. `1`). A cached finished table loses stage order.

For fixed pure total maps on one nonempty set, write `A(G) = S ∘ G ∘ P` and
`B(G) = T ∘ G ∘ Q`. Exact equivalence over allowed stages requires `S(a) = T(b)`
only on pairs `(G(P(z)), G(Q(z)))` attainable under the **same** allowed `G`.

**Singleton-renaming shortcut:** If identity and every single-input replacement
are allowed and every input is observed, agreement on those stages alone implies
agreement on *all* total stages. Proof: if `P(z) ≠ Q(z)`, redirect only `P(z)`
to every target value while `G(Q(z))` stays fixed—forcing `S` to be constant
(and symmetrically `T` to the same constant); otherwise `P = Q`, and redirecting
one common value to every target forces `S = T`. Programs reading two or more
rows escape this argument—use
[bounded adaptive reads](../semantic-compression.md#bounded-adaptive-reads).
For live policy replacement after fusion, see
[independent changes after fusion](../syntax-semantics-pivot.md#independent-changes-after-fusion).
