# Yoneda and Coyoneda

Ordinary observation and deferred-map APIs are useful without these theorems.
Use a structure proof unless the stronger categorical representation is needed.

## Observation preservation versus Yoneda

```text
data Observation = ...
runObservation : Observation -> Subject -> Result
runNew(obs, repack(subject)) == runOld(obs, subject)
```

This law preserves chosen observations. It does not show that those observations
characterize every required distinction. Before quotienting, test stability under
permitted operations and future observations; equal current status can conceal
different legal retries. State any bounded observation domain explicitly.

For the actual Yoneda claim, specify a locally small category `C`, an object `c`,
a functor `F : C -> Set`, and the natural correspondence:

```text
Nat(C(c,-), F) ~= F(c)
eta -> eta_c(id_c)
x   -> (f : c -> d |-> F(f)(x))
```

Establish naturality and that these maps are inverse in the declared setting.
A finite probe list, one runner, or a private constructor does not supply this
argument. See Riehl, [Category Theory in Context, chapter 2](https://emilyriehl.github.io/files/context.pdf).
Full faithfulness or representation-independence claims need their corresponding
hypotheses; do not inherit them from a category-shaped API name.

## When can a layout be data?

Two services disagree about where to convert a row's values. One converts
at the source, the other after choosing output columns. Can the layout
library support both without depending on a particular converter?

Fix finite input positions `P` and output positions `Q`. Use sets and total
functions. A row over `X` is `x : P -> X`. A layout supplies `L_X(x) : Q -> X`.
Agreement for every pointwise conversion `f : X -> Y` means

```text
L_Y(f ∘ x) = f ∘ L_X(x)
```

Both row functors act by postcomposition. Give the layout an unusual
payload. Put each input's own index in that column. The output
`r = L_P(id_P)` has type `Q -> P`. Taking the conversion to be the row
`x` itself forces `L_X(x) = x ∘ r`. Conversely any such `r` works by
associativity, and applying its layout to `id_P` recovers `r`. These are
the inverse maps in the Yoneda correspondence above.

Store one checked input index per output. Given a second layout `s : R -> Q`,
the combined index at `k` is `r[s[k]]`. Repetitions and omissions are legal
under this law. [Conservation](../domain-algebra/algebra-driven-design.md#derive-the-operation-carrier-from-a-required-law)
can narrow the choices. Which columns a customer ordered still comes from
the customer. A required audit of each read can rule out skipping the
intermediate work even when values agree.

Now allow only bijections between payload types. On three inputs take the
first value if the first two agree and the third otherwise. This commutes
with every bijective renaming and selects the third on the index row. But
merge `a` and `b` while keeping `c` distinct. Layout on `(a,b,c)` then
conversion returns the image of `c`. Conversion first returns the image
of `a`. A single fixed routing index cannot implement that policy.

## Deferred maps versus Coyoneda

```text
data Generated = { payload, path }
lowerGenerated(payload,path) == directInterpret(path,payload)
```

This is an interpretation law. A Coyoneda claim additionally specifies the
index category, variance, functor, and reindexing/coend equivalence. In the
covariant set-valued case, pairs `(x in F(b), f : b -> a)` lower by `F(f)(x)`;
the reindexing relation identifies `(F(h)(x), f)` with `(x, f composed with h)`.
The implementation must realize the required representation and equations,
not merely carry arbitrary provenance metadata. A bounded path vocabulary may
remain an adequate ordinary artifact without claiming the full correspondence.

### Intensional provenance does not generally descend to the quotient

Consider the small category with one object `B = {0,1}` and all four functions
`B -> B`, with its inclusion functor into `Set`. Let `id` be identity and `flip`
exchange 0 and 1. The reindexing equation with `x = 0`, `h = flip`, and `f = id`
identifies:

```text
(1, id) ~ (0, flip)
lower(1, id) = 1 = lower(0, flip)
```

An observer returning the deferred function distinguishes these representatives,
so it is not well-defined on this Coyoneda quotient. The correspondence preserves
the functor's extensional meaning, not arbitrary representative/path history.

When audit or replay requires that history, retain intensional path syntax or
provenance separately and relate its interpretation to the extensional result.
Alternatively, justify a richer model with its own actions and observations.
Do not silently alter the reindexing relation and claim the original theorem.
A plain deferred-map structure with explicitly retained history remains useful;
neither raw provenance metadata nor finite sample agreement proves Coyoneda.

## With Kan lifts

Use public observations in `C0` and deferred realization paths in `B` when those
are the actual boundaries; defunctionalize an evidenced family when it must be
first-order. Establish any claimed Yoneda, Coyoneda, or Kan property separately.
