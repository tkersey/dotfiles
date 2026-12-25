# Yoneda, Coyoneda, and Defunctionalization

Ordinary observation and deferred-map APIs are useful without universal claims.
Use a `structure` proof unless the stronger categorical correspondence is needed.

## Observation preservation versus Yoneda

```text
runObservation : Observation -> Subject -> Result
runNew(obs, repack(subject)) == runOld(obs, subject)
```

This law preserves chosen observations; it does not prove those observations
characterize every required distinction. Test stability under permitted
operations and future continuations before quotienting.

For an actual **Yoneda** claim, specify a locally small category `C`, an object
`c`, a functor `F : C → Set`, and the natural bijection:

```text
Nat(C(c, -), F) ≅ F(c)
η ↦ η_c(id_c)
x ↦ (f : c → d ↦ F(f)(x))
```

Establish naturality and inverse maps in the declared setting—a finite probe
list, single runner, or private constructor never supplies this proof.

## When can a layout be data?

Two services disagree about where to convert a row's values: one converts at
the source, the other after choosing output columns. Fix finite input positions
`P` and output positions `Q`, over sets and total functions. A row over `X` is
`x : P → X`; a layout supplies `L_X(x) : Q → X`. Agreement for **every**
pointwise conversion `f : X → Y` means:

```text
L_Y(f ∘ x) = f ∘ L_X(x)
```

Feed the layout the index row `id_P : P → P`, obtaining `r = L_P(id_P) : Q → P`.
Taking the conversion to be the row `x` itself forces `L_X(x) = x ∘ r`.
Conversely, any `r : Q → P` satisfies naturality by associativity, and applying
it to `id_P` recovers `r`—precisely the Yoneda bijection above.

Store one checked input index per output. Given a second layout `s : R → Q`,
compose layouts by indexing (`r[s[k]]`) with no intermediate row or callback.
Repetitions and omissions are permitted unless narrowed by a further law (such
as [conservation](../domain-algebra/algebra-driven-design.md#derive-the-operation-carrier-from-a-required-law)),
and an audit requirement on each read can still forbid skipping intermediate
work.

**Sharpness counterexample (bijections only):** Allow only bijective renamings
between payload types. On three inputs, return the first value if the first two
are equal and the third otherwise. This commutes with every bijection and
returns the third position on `id_P`. Yet merging `a` and `b` while keeping `c`
distinct gives `f(c)` for convert-after-layout vs. `f(a)` for convert-first.
Without value-merging conversions, a single routing index is not forced.

## Deferred maps versus Coyoneda

```text
data Generated = { payload, path }
lowerGenerated(payload, path) == directInterpret(path, payload)
```

That is an interpretation law. A **Coyoneda** claim additionally specifies the
index category, variance, functor, and coend reindexing quotient: in the
covariant `Set`-valued case, pairs `(x ∈ F(b), f : b → a)` lower via `F(f)(x)`
and identify `(F(h)(x), f) ~ (x, f ∘ h)`.

### Intensional provenance does not descend to the quotient

Take the one-object category `B = {0, 1}` with all four functions `B → B` and
inclusion into `Set`. With `x = 0`, `h = flip`, and `f = id`, reindexing
identifies:

```text
(1, id) ~ (0, flip)
lower(1, id) = 1 = lower(0, flip)
```

An observer returning the deferred function distinguishes these representatives
and is not well-defined on the Coyoneda quotient. Coyoneda preserves extensional
meaning, not representative history. When audit or replay requires path history,
keep intensional provenance separately and relate its lowering to the
extensional result.

## Defunctionalization

When callbacks, closures, handlers, or predicates must cross a serialization,
inspection, authorization, or ownership boundary, replace them with a
first-order tagged representation of the evidenced cases plus an `apply`
interpreter satisfying `apply(encode(cb), x) == cb(x)`. Account for captured
mutable state, effect order, and resource lifetimes explicitly.
