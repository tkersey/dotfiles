# Day Convolution and Promonoidal Composition

Use when indexed descriptions combine across all legal decompositions of their
index world—not for plain pairing, merging, sequencing, or operadic substitution.

## Formal definition and universal property

Let `(C, ⊗, I)` be a small monoidal category, `(V, ⊙, 1)` a cocomplete monoidal
semantic category whose tensor `⊙` preserves colimits separately in each
variable, and `F, G : C → V` covariant indexed descriptions. Write `S * X` for
the `Set`-copower (one copy of `X` per element of `S`).

```text
F ★ G = Lan_⊗(F ⊠ G)
(F ★ G)(c) ≅ ∫^{a, b} C(a ⊗ b, c) * (F(a) ⊙ G(b))
J(c)       = C(I, c) * 1
```

For presheaves `C^op → V`, reverse the hom variance: `C(c, a ⊗ b)` and
`J(c) = C(c, I) * 1`. Always state the variance explicitly.

In `Set` with cartesian product, a representative at `c` is `(a, b, x ∈ F(a), y ∈ G(b), k : a ⊗ b → c)` modulo the coend quotient identifying coherent changes of `a` and `b`:

```haskell
data Day f g a where
  Day :: f x -> g y -> (x -> y -> a) -> Day f g a
```

**Why the coend quotient is universal:** Given `H : C → V` and maps
`m(a, b) : F(a) ⊙ G(b) → H(a ⊗ b)` natural in `a, b`, send the `k`-indexed copy
to `H(k) ∘ m(a, b)`. Naturality respects the coend identifications, inducing
`F ★ G → H`. Restricting to identity decompositions `k = id` recovers `m`, and
naturality along `k` forces uniqueness.

## Representables and the `Set × Set` non-generation boundary

Putting `y(a)(c) = C(a, c) * 1`, distributing `⊙` over copowers and applying
co-Yoneda gives:

```text
y(a) ★ y(b) ≅ y(a ⊗ b)
```

In `Set`, ordinary conical colimits of representables generate all descriptions.
In general `V`, keep the `V`-coefficients in `F(c) ≅ ∫^a C(a, c) * F(a)`: for
the terminal index category and `V = Set × Set` with componentwise product, the
sole unit-valued atom `(1, 1)` has isomorphic coordinates in every conical
colimit and cannot generate `(1, ∅)`. (The convolution formula still holds;
only the conical-generation argument requires `V`-copowers.)

## Monoids, lax monoidal interpreters, and residuals

A monoid under Day convolution (`multiply : F ★ F → F`, `unit : J → F`) is
equivalent by the Kan-extension universal property to a **lax monoidal functor**
`F(a) ⊙ F(b) → F(a ⊗ b)` and `1 → F(I)` (e.g. `Applicative` static plans,
graded languages, resource predicates). When `★` is closed/biclosed, its
residuals satisfy `F ★ G ≤ H ⇔ G ≤ F \ H`—asking what missing fragment `G`
completes `F` to `H` when effectively computable.

## Promonoidal convolution

When index composition is partial, relation-valued, nondeterministic, or
multi-witnessed, replace `C(a ⊗ b, c)` with a promonoidal kernel `P(a, b; c)`:

- For a **`Set`-valued kernel** `P(a, b; c) ∈ Set`:
  `(F ★ G)(c) ≅ ∫^{a, b} P(a, b; c) * (F(a) ⊙ G(b))` (copower `*`).
- For a **`V`-enriched kernel** `P(a, b; c) ∈ V`:
  `(F ★ G)(c) ≅ ∫^{a, b} P(a, b; c) ⊙ F(a) ⊙ G(b)` (`V`-tensor `⊙`).

Examples: disjoint heap splitting, compatible effect footprints, and witnessed
interface matches. Invalid pairs must fail closed—never totalize them with
sentinels—and preserve witness provenance whenever observable.

## When a pair suffices

For covariant `Set`-valued descriptions with cartesian target product, suppose
the base tensor is the **coproduct** `a + b`. Every map `a + b → c` is a pair
`(f : a → c, g : b → c)`. Sending `[x, y, f, g]` to `(F(f)(x), G(g)(y))` is
coend-invariant and natural in `c`. Conversely, sending `(u, v) ∈ F(c) × G(c)`
to `[u, v, id_c, id_c]` is its exact two-sided inverse (one round trip uses
identities; the other is the two coend identifications). Hence:

```text
(F ★ G)(c) ≅ F(c) × G(c)
```

Use the plain pair directly when only this quotient is observed. **Contrast:**
on discrete natural numbers with addition (`a + b = n`), two singletons at
grade 1 convolve to a value at grade 2 (`(F ★ G)(2) ≠ ∅`) while the pointwise
product `F(2) × G(2)` is empty.

## Established software forms and guardrails

| Form | Index tensor / kernel | Native lowering |
| --- | --- | --- |
| Graded / Cauchy families | `(ℕ, +, 0)` | sum over `i + j = n` |
| Static / `Applicative` plans | product / independent stages | free applicative or [phased plan](../effects-and-coalgebras.md#worked-lowering-component-local-plans-globally-ordered-phases) |
| Resource / separation predicates | partial disjoint-heap kernel | admissibility check + witness |
| Pointwise / Hadamard | same index only | `F(c) × G(c)` (not Day) |

Guardrails: static Day structure **never** proves runtime effect commutativity
or safe parallelism (check [Freyd centrality](effects-and-wiring.md)), and
value-dependent next steps require monadic composition, not static Day.
