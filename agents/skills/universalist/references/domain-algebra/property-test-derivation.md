# Property-Test Derivation

Turn domain laws, non-laws, and representation equivalences into executable
discriminators. Laws are always relative to observations, effects, ordering,
resources, and public contracts—never accept a law from operation names alone.

## Test whether the laws specify the intended behavior

Conformance to equations and **adequacy** of those equations are different
claims. When adequacy is uncertain, build one cheap **wrong model** that
satisfies every candidate equation yet violates a required observation, and
strengthen the law or observer until it rejects that wrong model.

In Maguire's *Tiles*, structural four-turn and inverse rotation equations do not
fix which direction is clockwise, and comparing zero-sized rasterizations makes
all tiles equal. Under row-major observation, rotating `[[1, 2], [3, 4]]`
clockwise must yield `[[3, 1], [4, 2]]`—rejecting both identity-rotation and
swapped clockwise/counterclockwise wrong models. Include non-square/nontrivial
inputs and required-valid controls so a reject-all model cannot pass.

Apply the same wrong-model test to silent interpreters, dropped multiplicity,
or state quotients losing the next transition.

## Discovered equations, model corrections, and generators

- **Observed regularities are candidates, not authority.** QuickSpec-style
  equation mining can capture a bug or narrow generator. Adjudicate surprising
  equations against accepted requirements and independent observers.
- **Preservation vs. correction.** A semantics-preserving simplification must
  preserve required-valid behavior, established counterexamples, and full
  applicability—never shrink the domain, swallow checker errors, or weaken
  observers. For an intentional model correction, explain why the prior wrong
  verdict changes while preserving the independent positive control.
- **Generator, observer, and shrinker adequacy.**
  - Generate valid terms through the supported public algebra, covering
    constructors, depth, boundaries, and interactions; verify generators actually
    exercise every public operation.
  - Separately exercise malformed inputs, aliases, mutation, and deserialization
    at admission owners.
  - Make comparators cover every required observation and continuation
    (identity, multiplicity, order, effects, failures, resources).
  - After shrinking, verify the minimal witness still refutes the same claim
    rather than failing earlier in setup. Disclose timeouts, discards, and
    generator bias.

When inferring a stronger internal law from a lossy observer or restricted
generator, check [determination before cancellation](../claim-appropriate-proof.md#determination-before-cancellation).

### Falsifier: equal keys do not preserve a continuation

`key(x) = round(x)` induces an equivalence relation, yet addition breaks it:

```text
key(0.1) = key(0.4) = 0
key(0.1 + 0.2) = 0  ≠  1 = key(0.4 + 0.2)
```

Key equality is not a congruence for addition. A lossy display may use `round`;
a cache or state quotient promising continuation behavior under addition needs
a congruence or retained residual data.

## Worked transformation: fold–map fusion

For finite lists and pure total `g` and `f`:

```text
foldr f z (map g xs) = foldr (lambda x acc: f(g(x), acc)) z xs
```

Proven directly by structural induction on `xs`—no associativity of `f` is
needed (test with a nonassociative `f` to guard against accidental
reassociation, and check host numeric overflow). Lower to one native loop when
it eliminates a material intermediate allocation.

**Nearest false friend (eager effectful map):** With `xs = [1, 2]`, logging `g`
and `f` runs `g1, g2, f2, f1` before fusion vs. `g2, f2, g1, f1` after fusion.
Exceptions, divergence, evaluation order, and single-use resources break pure
value-only fusion unless separately proved.

## Representation laws: native data and its fold

In the finite, pure, total, parametric setting of
[syntax–semantics pivot](../syntax-semantics-pivot.md), let `D` have
constructor algebra `in`:

```text
encode(d)(α) = fold(α, d)
decode(c)    = c(in)

decode(encode(d)) ≃ d      -- by structural induction on native values
encode(decode(c)) ≃ c      -- requires uniformity/parametricity of c
```

For an algebra morphism `h` (`h ∘ α = β ∘ F(h)`), uniformity gives
`h(c(α)) = c(β)` (e.g. `length` from `(Cons, Nil)` to `(λ _ n. 1 + n, 0)`).
Keep computation rules, representation equivalence, universal uniqueness, and
dependent induction separate—finite tests cannot establish all four.

## Worked transformation: fold/build fusion

For an admitted pure parametric list producer:

```text
Producer<A> = ∀ R. (A -> R -> R) -> R -> R
build(g)    = g(Cons, Nil)
foldr(k, z, build(g)) = g(k, z)
```

Derived from uniformity using `foldr(k, z)` as the algebra morphism from
`(Cons, Nil)` to `(k, z)`. Eliminates the intermediate list without assuming
associativity of `k`.

### Falsifiers in eager or mutable hosts

1. **Discarded algebra call becomes an effect:**
   ```text
   g(k, z):
     k(99, z)          -- discarded result
     return k(1, z)
   ```
   With pure constructors, `build(g) = [1]`. Folding `[1]` with a logging sum
   emits trace `[1]`, while direct `g(k, 0)` emits `[99, 1]` (and throws if `99`
   errors). Value parity does not certify effectful fusion.
2. **Mutable capture:** A builder closing over a mutable list `[1]` diverges
   from its materialized snapshot once the list mutates to `[1, 2]`. Require
   snapshot ownership or replayability; reification must never rerun unapproved
   effects.

## Evidence strength

Distinguish general proof, exhaustive finite-model verification, and sampled
property tests. Sampled passes falsify bugs; they never prove universal
mediation, uniqueness, behavioral equivalence, or resource bounds.
