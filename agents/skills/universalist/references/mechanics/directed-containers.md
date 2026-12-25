# Directed Containers and Backward Lift Laws

Use when a context representation requires **explicit positions** and
**composable changes of viewpoint** (zippers, cursors, typed paths, temporal
interface adapters). A directed container is a `structure` claim—independent
of density comonad or spatial-basis claims.

## Directed-container lowering

Ahman and Uustalu (*Directed Containers as Categories*, §§2–3) identify
directed-container data on `Set` with small-category data:

```text
W<A>           = (s : Shape, labels : Position(s) -> A)
root(s)        : Position(s)                           -- identity arrow at s
subshape(s, p) : Shape                                 -- target of arrow p
compose_s(p,q) : Position(s)                           -- first p, then q (q at subshape(s, p))
```

Require all **five laws** (writing `t = subshape(s, p)`):

```text
1. subshape(s, root(s))          = s
2. subshape(s, compose_s(p, q))  = subshape(subshape(s, p), q)    -- target compatibility
3. compose_s(root(s), p)         = p
4. compose_s(p, root(t))         = p
5. compose_s(compose_s(p, q), r) = compose_s(p, compose_t(q, r))
```

**Counterexample (target compatibility is not optional):** With
`Shape = Position(s) = {0, 1}`, `root(s) = 0`, and `subshape(s, p) = s XOR p`,
defining `compose(p, q) = p OR q` satisfies identity and associativity (laws 1,
3, 4, 5) yet **violates law 2** at `p = q = 1`:
`subshape(s, 1 OR 1) = s XOR 1 ≠ s = subshape(s XOR 1, 1)`. The lawful
composition is `p XOR q`.

These five laws derive the comonad operations directly:

```text
extract(s, labels)        = labels(root(s))
refocus((s, labels), p)   = (subshape(s, p), q ↦ labels(compose_s(p, q)))
duplicate(s, labels)      = (s, p ↦ refocus((s, labels), p))
extend(f, (s, labels))    = (s, p ↦ f(refocus((s, labels), p)))
```

For a finite focused vector of length `n > 0`, `s = (n, i)`,
`Position(s) = [0, n)`, `root(s) = i`, `subshape((n, i), j) = (n, j)`, and
`compose_(n, i)(j, k) = k` (a disjoint family of codiscrete categories) lowers
to the record and loop in
[co-Kleisli extension](../effects-and-coalgebras.md#co-kleisli-extension--context-consuming-rules).

**Watch three distinct categories:** (a) the encoded small category of shapes
and positions; (b) the co-Kleisli category of context-consuming rules
`W<A> → B`; (c) the Eilenberg–Moore category of coalgebras `A → W<A>`. A
directed graph alone lacks identities and composition (its free path category
is a separate choice, and cycles make positions infinite—bound any lazy/symbolic
truncation explicitly).

## Backward lift laws

A directed-container morphism (a **retrofunctor** between encoded categories,
Niu & Spivak Def. 7.55) pairs a forward shape map `t : S → S'` with backward
position lifts `lift_s : Position'(t(s)) → Position(s)`. For
`a : Position'(t(s))`, `b : Position'(subshape'(t(s), a))`, and
`u = subshape(s, lift_s(a))`, require:

```text
1. t(subshape(s, lift_s(a)))       = subshape'(t(s), a)
2. lift_s(root'(t(s)))             = root(s)
3. lift_s(compose'_{t(s)}(a, b))   = compose_s(lift_s(a), lift_u(b))
```

**Counterexample (one-step adapter ≠ retrofunctor):** Take one-object
categories with arrows `ℤ/4` (source) and `ℤ/2` (target) under modular
addition. The backward map `lift(0) = 0, lift(1) = 1` satisfies typing (1) and
identity (2), yet violates composition (3):
`lift(1 + 1 mod 2) = lift(0) = 0 ≠ 2 = (lift(1) + lift(1)) mod 4`. It is a
plain container map, not a directed-container morphism. (Parity-only
observations may still justify a weaker quotient claim if effects and costs
respect parity, without asserting strict arrow preservation.)

## Note on density comonads (research boundary)

When local patch types `P : B → S` generate situated objects via the density
comonad `<P> = Lan_P P`, distinguish a **subbasis** (generates a candidate
comonad) from a **basis** (supports canonical reconstruction of every situated
object from basic patches). Coverage on examples alone never proves density, and
ordinary dependency graphs or `Context<T>` wrappers are not automatically
comonadic spaces. Treat software mappings of *Comonads as Spaces*
(`arXiv:2607.15091v1`, July 2026 preprint) as architecture inference unless the
code actually realizes the counit, comultiplication, restriction, and
reconstruction laws within budget.
