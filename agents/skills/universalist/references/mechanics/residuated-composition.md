# Residuated Composition and Kan Lifts

Use when a required composite, surrounding context, or fixed projection leaves
an unknown component, contract, or minimal key to solve for. Derive what is
admissible before searching for a realization.

## What operation would let the caller stop coordinating?

A client checks whether a new record belongs in a log while other clients may
append or import concurrently. Holding a client lock works only if every writer
participates. What single store operation removes client coordination?

For the same bound slot, let `s` be the revision the client judged and `t` the
revision protected at publication (including absence as an observable state).
Leaving the request type open, require for all pairs `(s, t)`:

```text
passes(expect(s), t) = (s == t)
```

Exact factorization of equality forces `expect` to be injective: if two distinct
observations yielded the same request, taking the first as `t` would require
the store to both pass and fail. Conversely, the observation itself suffices:

```text
appendIf(slot, Absent | Revision(token), record)
```

Token equality must match revision equality—if any intervening write
invalidates a decision, restoring prior bytes must still change the token, and
returning to absence needs `Absent(generation)`. An unconditional append cannot
express expected absence (two clients seeing absence race). The store must
compare after recovery and protect the binding through publication against
**every** competing writer; on conflict, reconsider against fresh evidence, and
resolve uncertain outcomes before retrying.

**Vary the promise:** If only the chosen record's key must remain free, an
atomic insert-by-key suffices and avoids rejecting lawful concurrent writes on
unrelated keys. Derive the guard strictly from what the decision actually uses.

## Composition in both directions

In an ordered category with monotone composition, for `f : A → B`, `g : B → C`,
`h : A → C`, right residuals satisfy (when they exist):

```text
g ∘ f ≤ h   ⇔   g ≤ h/f   ⇔   f ≤ g\h
```

Check the actual direction of `≤` (e.g. relation inclusion = permitted
behaviors). In a quantaloid (complete join-semilattice homs, composition
preserving arbitrary joins in each variable), both exist:

```text
h/f = ⋁ { g | g ∘ f ≤ h }       g\h = ⋁ { f | g ∘ f ≤ h }
```

In a bicategory, replace inequalities with natural bijections of 2-cells:

```text
B(A, C)(g ∘ f, h) ≅ B(B, C)(g, h/f) ≅ B(A, B)(f, g\h)
```

These are right Kan extension and right Kan lifting. For `Set`-valued
profunctors `F : A^op × B → Set`, `G : B^op × C → Set`, `H : A^op × C → Set`,
composition is a coend and right residuals are ends:

```text
(G ∘ F)(a, c) = ∫^b F(a, b) × G(b, c)
(H / F)(b, c) = Nat(F(-, b), H(-, c))
(G \ H)(a, b) = Nat(G(b, -), H(a, -))
```

## Derive the contract of a contextual hole

For known `f : A → B`, `g : C → D`, required `s : A → D`, and unknown
`x : B → C`:

```text
g ∘ x ∘ f ≤ s   ⇔   x ≤ r,   where r = g\(s/f) = (g\s)/f
```

For an exact composite under the declared ordered semantics:

```text
∃ x. g ∘ x ∘ f = s   ⇔   g ∘ r ∘ f = s
```

Proof: any exact `x` satisfies `x ≤ r`, so monotonicity gives
`s ≤ g ∘ r ∘ f ≤ s`; conversely `r` itself witnesses equality. Note that `r`
ranges over the ambient hom (e.g. relations)—equality there does not guarantee
an executable deterministic solution, and a failed check refutes exactness only
when `r` is genuinely greatest and equality is decided accurately.

## Finite relational witness and native lowering

For finite sets and relations ordered by inclusion:

```text
(h / f)(b, c)  ⇔  ∀ a. f(a, b) ⇒ h(a, c)
(g \ h)(a, b)  ⇔  ∀ c. g(b, c) ⇒ h(a, c)
```

Lower to an intersection, anti-join, predicate, or bitset. If a normalizer maps
several inputs to one key, permitted outputs at that key are the **intersection**
of their allowed output sets.

**Pairwise compatibility ≠ group compatibility:** Suppose three cases mapped to
one key allow `{red, blue}`, `{blue, green}`, and `{green, red}`. Every pair
shares a reply, yet the group intersection is empty—no downstream rule seeing
only that key can always return a valid reply. Recover a distinguishing fact or
move the decision upstream. Isolating any single case yields three incomparable
partitions whose only common coarsening fails (no unique coarsest adequate
partition). If every permitted option must remain available, intersecting away
options violates the contract; for multi-step obligations, also check
[continuation state](../effects-and-coalgebras.md#derive-state-from-continuations).

Watch totals and deterministic restrictions: relational partial correctness
admits the empty relation (verify a permitted output exists at every reachable
key for progress). Restricting to total deterministic functions does not
preserve residuals: if `f` reaches only key 1 and key 2 permits two outputs,
two incomparable total functions satisfy `g ∘ f ≤ h` with no greatest total
function containing both.

### How many keys must survive?

Suppose an encoder sees the full finite case and chooses any partition, while a
deterministic handler sees only the key and owes one permitted reply (every
case allows at least one reply). Two questions yield different constructions:

- **Fewest keys:** Find a minimum hitting set of the allowed-reply sets; assign
  each case to a chosen reply it accepts. Conversely, the replies used by any
  adequate handler form a hitting set of size ≤ key count—proving optimality in
  key count (not polynomial-time search).
- **A key recoverable from every adequate key (coarsest adequate partition):**
  Put an edge between cases sharing a permitted reply. Each edge can be merged
  in some adequate partition, so any coarsest adequate partition must merge
  every connected component. It exists **iff** each connected component has a
  single reply permitted by every case in that component.

**Separating example:** For `A:{p}, B:{p,q}, C:{q,r}, D:{r}`, `A` and `D` force
two keys, with unique minimum partition `AB | CD`. Yet `A | BC | D` is adequate
and its middle key `BC` cannot determine whether `B` joined `A` or `C` joined
`D`. Even a unique smallest encoding can be impossible to derive from another
adequate design.

### Common actions under uncertainty

For a one-step guarantee over finite sets, let `K(v)` be the nonempty set of
cases consistent with the actor's view `v` and known goal `g`, `A(s)` the
enabled authorized actions within budget, `R(s, a)` permitted responses
(including effects, refusal, failure, noncompletion), and `G(s, g)` acceptable
responses:

```text
Good(s, g) = { a ∈ A(s) | R(s, a) ≠ ∅  ∧  R(s, a) ⊆ G(s, g) }
Safe(v, g) = ⋂_{s ∈ K(v)} Good(s, g)
```

Any member of `Safe(v, g)` works across every case consistent with `v`. If two
slots hold `A, B` in unknown order, `Good` is `{0}` in one world and `{1}` in
the other, giving empty intersection: blind slot selection is impossible. A
timely layout bit or an owner operation `select(A)` resolved against the live
binding resolves it; a query before commitment changes the
[strategy](../effects-and-coalgebras.md#who-can-choose-an-outcome).

## Mutually determined components and multi-input obligations

Fixing `h` and intermediate `B`, `f ↦ h/f` and `g ↦ g\h` form an antitone Galois
connection with closures `C(f) = (h/f)\h` and `D(g) = h/(g\h)` (Isbell polarity).
Mutual saturation does not guarantee exactness, uniqueness, or global
optimality: under Boolean conjunction with target `false`, maximal pairs
`(true, false)` and `(false, true)` are incomparable and their join violates
the target.

### Can the freedoms coexist?

Suppose two parts are independently replaceable and compatibility depends
only on the installed pair, including any adaptation the installer may
make after seeing both. For a proposed nonempty left menu, take every
right option compatible with all of it. If none survives, the menu fails.
Otherwise take every left option compatible with all surviving right
options. Neither menu can now grow alone, so the pair is maximal. Every
maximal pair arises this way by starting with its left menu (extending an
existing non-maximal pair can favor different sides left-first vs.
right-first). A failing cross pair between two sound designs rules out a
greatest pair; expose the tradeoff instead of hiding it. If one
adaptation must work before both choices are known, keep that commitment
shared across installations.

For a multi-argument functor `M(a₁, …, aₙ)`, investigate right adjoints in each
argument (`D(M(a₁, …, aₙ), b) ≅ Aᵢ(aᵢ, Rᵢ(…))`), or a
[virtual double category](double-categories.md#virtual-cells) when multi-input
cells exist without a representing horizontal composite.

## Kan lifts and Freyd's Adjoint Functor Theorem

Given a fixed projection or interpreter `P : B → C₀` and `F : A → C₀`, Kan
lifts solve for `A → B` behind `P`:

```text
Nat(Lft_P F, H) ≅ Nat(F, P ∘ H)        -- left lift (free realization)
Nat(H, Rft_P F) ≅ Nat(P ∘ H, F)        -- right lift (greatest sound obligation)
```

Keep four outcomes separate: exact factorization (`P ∘ H ≃ F`), universal
lifting (existence/mediation/uniqueness over competitors), effective
realization within budget, and unresolved evidence.

**When does `P : B → C₀` admit a canonical free builder `Free ⊣ P`?** Freyd's
General Adjoint Functor Theorem (GAFT) gives **sufficient** conditions:
1. `B` and `C₀` are locally small, and `B` is small-complete (combines constraints);
2. `P` is continuous (preserves small limits / constraints);
3. Solution-set condition: for each `x ∈ C₀`, a small family of templates
   `(bᵢ, fᵢ : x → P(bᵢ))` factors every `x → P(b)`.

GAFT is **sufficient, not necessary**: `Id : FinSet → FinSet` has a left
adjoint even though `FinSet` lacks infinite products. Failure of a GAFT
hypothesis calls for a direct construction or an actual obstruction (such as
proving `P` fails to preserve a required limit).
