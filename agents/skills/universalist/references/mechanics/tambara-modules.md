# Optics, Constant Complements, and Tambara Modules

Use when an editor/setter must preserve hidden state across views, or when a
generalized capability (`P(a, b)`) must remain coherent under surrounding
context actions. This concerns Pastro–Street/profunctor Tambara modules, not
equivariant Tambara functors or Tambara–Yamagami categories.

## Which edits must agree?

A mute switch reads `off` as off and both `quiet` and `loud` as on. Setting the
current value does nothing (**Get-Put**); every write displays the requested
value (**Put-Get**). If muting deliberately resets the level so unmuting always
starts `quiet`, a single Boolean suffices.

Now require pure, total writes to also satisfy **Put-Put** with exact state
equality (`p(p(s, u), v) = p(s, v)`). Taking `v = get(s)` gives
`p(p(s, u), get(s)) = p(s, get(s)) = s` by Get-Put. Therefore `quiet` and
`loud` cannot both map through a single `off` state—regardless of default. The
editor must retain the preferred level while muted (and across any promised
restart). Every first write from an imported legacy state matches legacy
behavior, yet `loud → off → on` now ends `loud` (no memory can simultaneously
restore `loud` and keep legacy `quiet` after muting).

For any finite legacy table satisfying Get-Put and Put-Get, group legacy states
by identical response rows `r_s(v) = p(s, v)`. Import `s` as `(get(s), r_s)`,
update only the first coordinate on write, and project `(v, r)` to `r(v)`.
Every `(view, row)` pair is reachable in one write; reads separate views;
Put-Put forces the next projected write to answer from the original row, so
some write separates any two distinct rows. For the mute switch, `off` and
`quiet` share `(off, quiet)` while `loud` has `(off, loud)`—forcing at least
`2 × 2 = 4` reachable states.

With three views, also check `a → b → c` vs. `a → c` (reversible steps alone
can disagree around a triangle; see [backward lift laws](directed-containers.md#backward-lift-laws)).

## What must any compatible editor remember?

Let `V` be the views and `R` the distinct legacy response rows. Consider all
pure total editors satisfying Get-Put, Put-Get, and Put-Put with exact state
equality, where import preserves reads, projecting the first write after import
matches the legacy table, and every state is reachable by import and writes.
Editor maps preserve import, read, write, and projection.

The product editor `V × R` is **terminal** among all such editors. For any
compatible editor, the unique map into `V × R` is:

```text
h(x) = (read(x), v ↦ project(write(x, v)))
```

At import the second coordinate is the legacy row by the first-write promise;
Put-Put keeps that row constant across writes; Put-Get sets the first
coordinate; evaluating the row at `read(x)` recovers `project(x)` by Get-Put.
Because import and writes generate all reachable states, `h` is uniquely
determined. As a migration test: stored data must determine which level a later
unmute restores (a legacy projection alone cannot), though the product need not
be stored literally.

## Mixed Tambara modules (context-stable profunctors)

A **Tambara module** is a `structure` claim (not a universal property): a
profunctor `P : C^op × D → V` equipped with coherent framing under a monoidal
context category `(M, ⊗, I)` acting via `L : M × C → C` and `R : M × D → D`:

```text
frame_m : P(a, b) -> P(L(m, a), R(m, b))
```

Required laws:

- **Unit:** `frame_I(p) ≃ p`.
- **Associativity:** `frame_{m ⊗ n}(p) ≃ frame_m(frame_n(p))` (up to action associators).
- **Endpoint naturality:** `dimap(L(id_m, f), R(id_m, g), frame_m(p)) ≃ frame_m(dimap(f, g, p))`.
- **Context reindexing (dinaturality):** coherent maps of residual context preserve observations.
- **Interpretation:** `interpret(frame_m(p)) = frameSemantics(m, interpret(p))`.

A wrapper, `Context<T>`, reader parameter, or DI container is **not** a Tambara
module without these laws. Framing never implies effect commutativity,
duplication, discard, or safe parallelism.

## Mixed optics and Pastro–Street double

A **mixed optic** (residual-context syntax) from `(a, b)` to `(s, t)` has
coend shape:

```text
Optic((a, b), (s, t)) = ∫^m C(s, L(m, a)) × D(R(m, b), t)
```

A representative `(m, decompose : s → L(m, a), rebuild : R(m, b) → t)` acts on
any compatible Tambara module `p ∈ P(a, b)` via
`dimap(decompose, rebuild, frame_m(p)) ∈ P(s, t)`:

- **Cartesian action (`m × a`):** lenses (product residual).
- **Cocartesian action (`m + a`):** prisms (coproduct residual).
- **Traversals:** induced container-shape action (never an arbitrary action).

Under suitable enrichment/parametricity hypotheses, existential residual syntax
corresponds to the polymorphic representation
`∀ p. Tambara p ⇒ p a b → p s t` (verify host restrictions against reflection,
casts, and mutable capture before claiming representation independence).

**One-sided vs. two-sided Pastro–Street distinction:**

- *One-sided (left) Tambara modules* for an actegory action `L, R` are
  classified by copresheaves on the optic category above with hom
  `∫^m C(s, L(m, a)) × D(R(m, b), t)`.
- *Two-sided Pastro–Street Tambara modules* on a general (not necessarily
  symmetric) monoidal category `A` carry **both** left (`a ⊗ x`) and right
  (`x ⊗ b`) coherent actions with left/right compatibility. They are classified
  by copresheaves `[D(A), V] ≅ Tamb(A)` on Pastro–Street's promonoidal double
  `D(A)`, whose hom is the **two-sided** coend
  `∫^{m, n} A(s, m ⊗ a ⊗ n) × A(m ⊗ b ⊗ n, t)`. (Only when `A` is symmetric can
  the two residuals fold into one.)

Optic composition and Tambara framing do **not** automatically imply Get-Put,
Put-Get, Put-Put, or domain validation laws—discharge those separately as in
the mute-switch derivation above.

## Free, cofree, dependent, and representability checks

- **Free Tambara closure** (`∫^{m,a,b} C(f, L(m,a)) × Σ(a,b) × D(R(m,b), g)`):
  generates a canonical context-closed capability IR when manual wrappers
  proliferate; requires a finite/bounded context vocabulary and effective
  reindexing normalization.
- **Cofree / all-context observation** (`∫_m P(L(m,a), R(m,b))`): coalgebraic
  view for capabilities that must answer across all supported contexts; requires
  an effective symbolic or basis representation.
- **Dependent Tambara:** when context shifts type indices, model the action via
  a [double category](double-categories.md) rather than erasing indices.
- **Representability:** a Tambara module is a generalized relation/profunctor,
  not automatically a concrete function—never synthesize a function from a
  lawful relation without a concrete realizer witness.
- **Day center correspondence:** strong Tambara modules correspond to central
  objects of `[A, V]` under [Day convolution](day-convolution.md) only under
  explicit closedness/rigidity hypotheses on `A`.
