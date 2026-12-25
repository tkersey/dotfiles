# Resource-sensitive effects

Use when a live question concerns effects on separately owned resources, what a
specification actually guarantees, or whether a guarantee survives framing into
a larger context. Lower the useful argument into native ownership and operations.

## Separate computation from its specifications

A computation monad `T` describes effects; an assertion lifting `W` describes
specifications over them. In a posetal fibration `p : E → B`, a fibered monad
lifting satisfies `p W = T p`, lifts unit and multiplication over `T`, and
preserves cartesian morphisms (substitution compatibility). One effect monad
can admit multiple specification liftings.

Ordinary monad strength `T A × B → T(A × B)` threads a passive value. Resource
framing requires compatible lifted strength under the assertion tensor for `Q`
over `A` and `F` over `B`:

```text
W Q ⊗ F  ≤  strength* W(Q ⊗ F)
```

where `strength*` is predicate reindexing. Base strength alone does not establish
this law.

## Preserve resources and check information dependencies

In a heap model, `P * F` splits state into disjoint resources satisfying `P` and
`F`. A frame rule carries `{P} c {Q}` to `{P * F} c {Q * F}`. **Resource
preservation does not imply result independence:**

Consider `inspect(h) = (contains_key(h, k), h)`. Every heap cell survives
unchanged, so postconditions ignoring the Boolean survive extension by other
cells—yet adding `k` changes the returned Boolean.

For a transaction rollback, derive owned entries, permitted deletions, and
success/failure outcomes. A scoped handle deleting only its own entries can
preserve a disjoint complement—verify aliases, captured handles, callbacks, and
recovery paths cannot bypass that boundary. Test both:

1. Another transaction's entry survives rollback while valid rollbacks still
   succeed (rejecting every rollback in a populated context preserves the frame
   vacuously while breaking required-valid behavior).
2. If rollback's output must also ignore that entry, vary the entry's contents
   while holding deciding inputs fixed.

## A core refines specifications

In a higher-order bunched fibration with fixed `T`, chosen strength, and lifting
`W`, order liftings by pointwise entailment. Schematically:

```text
wp_frame(c, Q) = ∀ F. F -* wp(c, Q * F)
```

where `-*` is separating implication and `F` ranges over all relevant base
types. The **frame core** forms a coreflection (`Inclusion ⊣ Core`):

```text
Core(W) ≤ W
W strong ⇒ Core(W) = W
Core(Core(W)) = Core(W)
V strong ⇒ (V ≤ W  ⇔  V ≤ Core(W))
```

`Core(W)` is the greatest strong lifting below `W`: it strengthens preconditions
to admit only frame-safe specifications without altering `T`. In engineering,
keep four distinct actions separate: repair execution, restrict admission,
narrow an overclaimed specification, or change the resource boundary. Removing
an accepted valid case leaves that requirement unmet.

## Keep assertions attached to their contexts

For `u : A → B`, pulling back assertion `Q` gives `u* Q` over `A`. A
specification-preserving map `(A, P) → (B, Q)` requires `P ≤ u* Q`, and fibered
liftings satisfy `W(u* Q) = (T u)* W(Q)` in the entailment order (`p W = T p`
alone does not establish substitution compatibility). Evidence about one
immutable revision stays attached to that revision until transported by a
justified preservation map ([transport](claim-appropriate-proof.md#transport-across-interpretations)).

## Small countermodels distinguish stronger claims

- **Rule satisfaction ≠ adequacy:** `wp_bad(c, Q) = true` satisfies one-way
  Return, Bind, Frame, and Monotonicity—even for `Q = false`. Challenge partial
  correctness claims with a terminating computation and an impossible
  postcondition ([claim-directed correspondence](claim-appropriate-proof.md#claim-directed-correspondence)).
- **Mediator direction matters:** In an arrow category, let `J(x) = id_x` and
  `cod` return codomain. Then `Hom(f, J(x)) = Hom(cod(f), x)`, so `cod ⊣ J`.
  The reverse fails: on `0 < 1`, take `f : 0 → 1` and `x = 1`; a square
  `J(1) → f` requires the nonexistent arrow `1 → 0` even though `Hom(1, cod(f))`
  has an identity. Check comparison direction on a tiny instance before claiming
  an adjunction.

Source: Li, Doenges, and Azevedo de Amorim,
[*Fibered Separation Logic*](https://arxiv.org/html/2611.08685v1), §§5.2–5.3, §6.1.
