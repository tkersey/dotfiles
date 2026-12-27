# Pullbacks, Pushouts, and Double-Pushout Rewriting

Pullbacks and pushouts are universal constructions for **agreement** and
**gluing**:

- **Pullback (`A ×_C B`):** compatibility by shared observation (pull back
  requirements from a common target `C`).
- **Pushout (`A +_O B`):** integration by shared presentation (push out two
  sources through an explicit overlap `O`).

An owned compatibility object or named merge often suffices as a `structure`
claim without proving universality. Add the
[universal witness contract](../claim-appropriate-proof.md#universal-witness-contract)
only when claiming the universal property.

## Pullbacks (`f : A → C ← B : g`)

```text
P = A ×_C B    with projections pA : P → A, pB : P → B
Agreement:     f ∘ pA = g ∘ pB
Universal:     ∀ (xA : X → A, xB : X → B) with f ∘ xA = g ∘ xB,
               ∃! u : X → P  s.t.  pA ∘ u = xA  ∧  pB ∘ u = xB
```

In `Set`, `P = {(a, b) ∈ A × B | f(a) = g(b)}`, with unique mediator
`u(x) = (xA(x), xB(x))`.

### Derive away duplicate coordinates

For immutable value-like sources `A = T × X` and `B = T × Y` projecting to `T`,
the set-theoretic pullback has a transparent realization:

```text
P = T × X × Y,   left(t, x, y) = (t, x),   right(t, x, y) = (t, y)
```

Agreement holds by construction, mismatches are unrepresentable, and both
projections determine all three coordinates, proving unique mediation. An
adapter accepting two independent values still checks equality on ingress.
(When original object identity, independent mutation, authorization, or
provenance must survive separately, retain a checked pair instead.)

**Common software pullbacks:** equijoins (`Orders.customer_id = Customers.id`),
tenant-matched request/principal pairs (note: tenant agreement does **not**
establish operation permission or fresh revocation!), wire/domain parity
witnesses, and evidence matched to exact required claims.

### Can we join the summaries?

Two tools report sets of compatible versions `S,F` from one snapshot.
A single version must work for both. Group versions into families by
`q : V → K`. Compare joining first with summarizing first.

`q[S ∩ F] ⊆ q[S] ∩ q[F]`. The reverse can fail. Two different patches
in one family, each accepted by just one tool, give a false match.
Keep the intersection of summaries as a candidate filter. Confirm a
common version before promising compatibility.

When can we skip confirmation? With fixed `F` and arbitrary `S`, equality
holds exactly when `F` is a union of whole families.
Then any witness in `S` for a matching family also lies in `F`. Otherwise
take `S` to be a single excluded member of a partly included family.
With restricted inputs test only reachable pairs for a common member
in each shared family.

For a collection of possible filters, refine the family key by each
version's membership pattern across them. This is the coarsest refinement
allowing this join for arbitrary `S`. All filters respect the new classes,
and the singleton argument forces every adequate refinement to separate
every split pair. Only the classes split by a new filter need refinement.

If both tools admit every subset of `n` versions and send independent,
deterministic, fixed-width messages once, each needs `n` bits even to
decide whether a match exists. A singleton partner in the symmetric
difference separates any two subsets. A bit mask meets the bound.

**Who installs?** For the joint set `T = S ∩ F`, a resolver that can
choose and bind a witness may offer families with *some* member in `T`.
An installer free to pick any member needs a **nonempty** family with
*every* member in `T`. If the caller may choose any compatible patch later,
preserve those options or a timely way to exercise them. Check snapshot
lifetime, authority and failure before relying on a later lookup.

The two promises also test interchange. Let `L` expand a set to all
families touched and `R` keep only whole families contained in it, both
returning version sets. Both fix every union of families. Yet `LR = R`
and `RL = L` disagree on a lone compatible patch in a two-patch family.

## Pushouts (`i : O → A`, `j : O → B`)

```text
Q = A +_O B    with injections qA : A → Q, qB : B → Q
Overlap:       qA ∘ i = qB ∘ j
Universal:     ∀ (xA : A → X, xB : B → X) with xA ∘ i = xB ∘ j,
               ∃! u : Q → X  s.t.  u ∘ qA = xA  ∧  u ∘ qB = xB
```

In `Set`, `Q` is the disjoint union `A + B` quotiented by the least equivalence
relation identifying `i(o) ~ j(o)`. For structured objects (schemas, algebras,
graphs), use the category's actual congruence closure, not bare union-find;
preserve non-overlap structure and source provenance, and surface semantic
conflicts explicitly rather than silently collapsing them.

**Common software pushouts:** schema/data integration along a declared shared
schema, modular API/DSL extensions sharing a base syntax/contract, and
overlap-based reconciliation. Note: a pushout never *discovers* the overlap—
vocabulary alignment and identity policy remain domain work.

## Double-pushout rewriting and adhesiveness

For delete–preserve–add transformations of graphs, ASTs, or models:

```text
Rule:    L ← K → R     (K is the preserved interface)
Match:   L → G         (host object)
Step 1:  compute pushout complement D removing L - K while keeping K (G ← D ← K)
Step 2:  compute pushout H gluing R - K onto D along K (D → H ← R)
```

A pushout complement can **fail** due to:
- **Dangling condition:** deleting a node in `L - K` that still has incident
  edges in `G - L`.
- **Identification condition:** matching two distinct elements of `L` to the
  same element in `G` while deleting one and preserving the other.

Surface gluing failures as scoped obstructions rather than guessed rewrites.
Prefer **adhesive** (or quasi-adhesive) categories—such as typed graphs and
presheaf categories—with monic interface maps `K ↪ L, K ↪ R` so pushouts along
monos behave predictably under pullback and local rewrites compose cleanly.

## Selection and common misconceptions

| Situation | Actual structure | Misconception to avoid |
| --- | --- | --- |
| Two independent values | Product `A × B` | "Pullback means fetch both" (needs shared target `C`) |
| Disjoint cases | Coproduct `A + B` | "Pushout means any merge" (needs explicit overlap `O` + maps) |
| Two maps `A ⇉ B` forced equal | Equalizer | "Any checked constructor is an equalizer" |
| Quotient identifying parallel maps | Coequalizer | "Normal forms alone prove universality" |
| Git merge / business conflict | Richer model / policy | "Universal property chooses conflict resolution" |

Neither pullbacks nor pushouts automatically preserve operational properties
(latency, security, ordering, transactions, or resource ownership).
