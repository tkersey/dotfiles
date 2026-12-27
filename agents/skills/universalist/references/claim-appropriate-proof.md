# Claim-appropriate proof

Match every proof obligation to the exact claim made. Inquiry needs no finished
proof; retention requires evidence proportional to the claim's strength and domain.

## Structure claims and representation independence

For a **structure** claim (monoid, coalgebra, Freyd category, operad, Tambara
module, double category, checked abstraction), establish its defining data,
hypotheses, equality or observational equivalence, laws, preservation under
permitted operations, effectivity, and falsifier. An `F`-coalgebra does not
imply finality; an observation API does not imply Yoneda; a lawful
transformation does not imply a speedup.

To claim **representation independence**, exhibit a relation preserved by public
construction and every permitted operation, agreeing on required observations
and future continuations (accounting for aliasing, lifetime, effects, and
bypasses). For a functional abstraction `α : R → A` and matched unary
operations, prove `α ∘ op_R = op_A ∘ α` and observation agreement through `α`.
Use a simulation or relational argument when a functional map does not exist.
Opacity and lower caller burden are engineering properties—neither proves
representation independence, parametricity, initiality, or uniqueness.

## Laws in admitted contexts

Prove a compositional law over the values, environments, and operations the
claim actually admits. For higher-order syntax, induction must include
application: evaluation must preserve the relation for every admitted function
and argument. Lawful primitives or results over closed source-definable terms
do not automatically cover a larger semantic function space.

When an observation retains shared input, state, or another result, preserve
the **joint** observation with that context. For independent fair bits `U` and
`V`, returning `U` and returning `V` share the same marginal law, yet `(U,U)`
produces only diagonal pairs while `(U,V)` produces all four. Likewise, matching
pairwise marginals does not determine a three-way joint law.

For effectful continuations, keep three behaviors distinct: retaining an
already acquired value, executing a fresh operation, and replaying a recorded
occurrence. Identical requests are not interchangeable when the contract
observes occurrence count, ordering, failure, cost, or replay.

## Which matches must survive?

Suppose two identical requests occur in a history and a consumer compares
outcomes across views or replays. If only the aggregate total is observed,
swapping the two replies still agrees. If each call's own reply is observed,
holding the requests fixed and swapping the replies refutes a total-only check
(while accepting the reversed transcript paired with its own reversed answers).

When matching occurrences across overlapping views or growing histories:

- Follow each bound occurrence to its recipient and restrict any later match
  to the prefix that must persist—verify it agrees with the earlier match there.
- Across multiple views, require **one** consistent assignment on their overlap
  (do not pick a different witness per view or ending to fit the result).
- Check a composed route against an independently known association rather than
  deriving the expected recipient from the maps under test.
- Allow private/unbound names to rename consistently together, and leave an
  undecided choice open until the contract binds it; any action due before a
  binding reply must work across all continuations still indistinguishable then.

## Premise-guided investigation

When resolving uncertainty can change the design or proof, ask: **which premise
supports the conclusion, and what available evidence separates it from the
nearest plausible mistake?** Inspect source directly when it settles the
question; run an authorized targeted experiment only when needed.

Inspect relevant source-permitted behavior that the model omits: ingress,
recovery, aliases, effects, and observations can cross the boundary outside the
model's transitions. A candidate-authored transition list cannot certify its
own completeness.

For example, `check receipt; perform external effect; persist receipt` cannot
earn an at-most-once guarantee from a two-state model collapsing effect and
receipt into one transition. The deciding premise is atomicity across their
actual owners. Inspect that boundary—or, when authorized, interrupt between
effect commit and durable receipt write, then recover and observe the **external
effect count**, not only the final receipt. Keep two distinct logical operations
with identical payloads as a required-valid control. Only an actual shared
transaction or evidenced durable external idempotency discharges the premise;
otherwise expose the residual failure behavior.

## Claim-directed correspondence

Keep structural lawfulness, a model theorem, and implementation transfer
separate. Select the weakest adequate bridge for the actual claim. For a map
`α` from relevant real traces to model traces, sound **safety transfer** needs:

```text
α(T_real) ⊆ T_model
Bad_real(t) ⇒ Bad_model(α(t))
no trace in T_model is Bad_model
⇒ no trace in T_real is Bad_real
```

An overapproximating model can prove safety (it must cover all admitted real
initial states and transitions, including ingress, recovery, and external paths)
but can admit **spurious successes**—so a successful model plan still requires
concrete realization of that witness. Conversely, safety transfer alone proves
neither behavioral equivalence nor liveness/progress (which needs fairness or a
well-founded measure).

Often the implementation admits a direct inductive certificate without a
separate model:

```text
Init(s) ⇒ I(s)
I(s) ∧ R(s, a, s') ⇒ I(s')
I(s) ⇒ P(s)
```

A property-specific proof view (e.g. a histogram for color-absence) need not
replace production state; do not leak its discarded distinctions into the
production contract. For machine-checked proofs, bind the actual theorem,
trusted axioms, admitted initial states, and implementation correspondence;
kernel acceptance validates the formal statement, not its parser or host bridge.

## Universal witness contract

A **universal construction** claim (including recognizing one in existing code)
requires all six elements over the declared category, diagram, and equivalence:

- **Existence:** the native artifact (or explicitly bounded approximation) can be built.
- **Preservation:** required observations, invariants, compatibility, and effects commute.
- **Mediation:** every admissible competitor has the required comparison path.
- **Canonicality:** fix the competitor and all required legs. In ordinary
  hom-sets require a unique structure-preserving mediator. For a universal
  property in an ∞-category require a contractible space of mediators,
  including the witnesses that the legs agree. Isomorphic carriers alone
  settle neither claim.
- **Effectivity:** construction, comparison, validation, interpretation, and
  invalidation fit the resource budget.
- **Falsifier:** what breaks commutation, coverage, or uniqueness.

Opacity, a single factory or public interpreter, canonical IDs, and removed
bypasses enforce policy—they never prove mediation or uniqueness. Sampled tests
falsify or exhaust a finite universe; they do not prove universality on an open
domain. Look for a missing object, a competitor that cannot factor, or
distinct solutions. With mapping spaces even one equivalence class can
hide a nontrivial automorphism (`BC₂` is connected with a nontrivial loop).
Keep an adequate `structure` implementation when only the universal claim
lacks proof.

For universal specification refinement under framing, see
[resource-sensitive effects](resource-sensitive-effects.md#a-core-refines-specifications).

## Transport across interpretations

Name the source and target maps and separate **preservation** (source ⇒ target)
from **reflection** (target ⇒ source). Carry an explicit witness when its
equations eliminate repeated search or realization.

If `p : E → B` and `s : B → E` satisfy `p ∘ s = id_B` (`s` is a section of `p`),
any covariant functor `F` automatically transports the witness:

```text
F(p) ∘ F(s) = F(p ∘ s) = F(id_B) = id_{F(B)}
```

Check that `s` is admissible and `F` satisfies functor laws (partial, effectful,
or context-dependent code needs its corresponding model). Arbitrary functors do
not preserve universal properties or reflect equality through lossy targets.

When a translated value can be split, duplicated, or independently consumed,
verify those uses lift to compatible source realizations. Copying
`review_complete = true` cannot turn one invocation into two independent
reviews; a lossy summary may serve display while credit still requires original
subject, invocation, scope, and limitations.

### Which stages can callers combine?

Which surrounding uses does the promise admit? If only a final result
is visible, try extending a run until a difference matters. A caller
may stop extending a run without being able to store or insert an empty
stage. Justify any test input or pass-through you use. Requiring it as
a public operation can change the problem.

Write down what the producer delivers and what the consumer needs.
Knowing how to summarize an input leaves open how to use that summary
as an input again. Even two universal constructions can give a comparison
pointing the wrong way. To justify interchanging them, try showing that
applying one to the other's universal map still solves the defining
problem on the transformed input. Agreement on already valid objects
alone leaves this open.

Let `q : A → B` assign public labels to usable realizations. Suppose
any realization of a label may be supplied, getting stuck is observable,
and pure total stages owe exact answers. For a fixed consumer `k`, form
`{k(a) | q(a) = y}` for each label `y` the producer can emit. Empty means
no usable input. Several answers expose a lost distinction. A singleton
suffices even with many realizations. A [pending label](effects-and-coalgebras.md#current-equality-is-not-behavioral-equality)
can support display yet leave retry undecided. Include labels that a
permitted replacement can introduce.

Now require free composition. Every usable input can occur. At each
boundary `X` the pass-through `q_X` returns its input's label. Insert
it on either side of an arbitrary stage `h : A_X → B_Y`.

- **After `h`**, passing the result through `q_Y` must succeed. Every
  output must belong to `J_Y = image(q_Y)`.
- **Before `h`**, passing the input through `q_X` must leave the result
  unchanged. Inputs with the same label must give the same output.

Hence `h` induces exactly one map `J_X → J_Y` sending `q_X(a)` to `h(a)`.
Conversely every such map gives a stage by labeling the input and
including the output. These maps compose and include identities, so this
is the largest family satisfying both laws under these assumptions.

If that excludes a required use, revisit the boundary. A producer may
bind a witness, a consumer may work directly on the label, or an owner
may [choose a common solution](mechanics/residuated-composition.md#finite-relational-witness-and-native-lowering)
when one acceptable answer suffices. Check what can be done in time with
the available authority, including [effects](#contextual-cancellation)
and failure. Never discard a promised choice to make the proof work.

**Can the freedoms coexist?** Suppose two parts are independently
replaceable and compatibility depends only on the installed pair.
Include any adaptation the installer may make after seeing both.
For a proposed nonempty left menu, take every right option compatible
with all of it. If none survives, the menu fails. Otherwise take every
left option compatible with all surviving right options. Neither menu
can now grow alone, so the pair is maximal. Every maximal pair arises
this way by starting with its left menu. A failing cross pair between
two sound designs rules out a greatest pair. Expose the
[tradeoff](mechanics/residuated-composition.md#mutually-determined-components-and-multi-input-obligations).
If one adaptation must work before both choices are known, keep that
commitment shared across installations.

**When is an inverse forced?** Suppose a single rule combines *all*
`h : U → B` and `k : A → V` into `U → V`, naturally under arbitrary
pre- and postcomposition at `U,V`. Applying the rule to `id_B,id_A`
gives `b : B → A`. Naturality forces every composite to be `k ∘ b ∘ h`.
If `q` acts as identity, following `id_B` with `q` forces `q ∘ b = id_B`.
Following `q` with `id_A` forces `b ∘ q = id_A`. Conversely the inverse
supplies the rule. Restricted callers may need only a
[specific comparison](mechanics/pullbacks-and-pushouts.md#can-we-join-the-summaries).

## Restricting a recursive solution

Suppose the old answer is uniquely determined by `x = T(x)` and the new answer
satisfies `y = U(y)`. To prove the restriction `R(y)` recovers `x`, show that
`R(y)` is admissible and:

```text
R(U(y)) = T(R(y))
```

Then `R(y)` solves the old equation, so uniqueness forces `R(y) = x`. Match the
actual decomposition and step execution uses (an unrelated type isomorphism need
not expose the same children). If `x = T(x)` has multiple solutions (e.g. `T = id`
on bits), solving the equation proves membership only—preserving a chosen answer
needs a selection argument or direct comparison.

## Contextual cancellation

Writing `f ; g` for `f` then `g`, inverse laws `p ; q = id` and `q ; p = id` do
not justify `(f ; p) ; (q ; g) = f ; g` unless reassociation holds in that
composition (see [scoped laws](domain-algebra/algebra-driven-design.md#scope-laws-to-the-actual-composition)).
Test the adapter between a real producer and consumer: an encode/decode pair
that preserves return values while forcing suspended work is not transparent
under demand or effect observations.

## Choice independence before erasure

Before erasing a construction witness from the semantic contract, show that
permitted operations and required future observations cannot distinguish
admissible witnesses (`op(x, w₁) ≃ op(x, w₂)` under subsequent permitted uses,
not merely today's output). Distinguish choice independence from
canonicalization: multiple lawful constructors need no normalizer or unique
factory unless a consumer requires canonical serialization or external keys.
Retain distinctions governing authorization, provenance, revocation, replay,
identity, or lifetime.

## Determination before cancellation

From `h ∘ a = h ∘ b`, infer `a = b` only when `h` determines the maps on the
relevant range (monic `h` suffices globally; pairwise separation on the actual
range can suffice locally). Dually, from `a ∘ e = b ∘ e`, infer `a = b` when
`e` is epic or generates the required domain. Equal absolute values do not
determine signed values; a status normalizer can hide duplicate effects;
agreement on generated fixtures can miss imported legacy states.

## Endpoint-specific correspondence

When claiming a functor `F : C → D` lifts target operations or distinguishes
source operations, check `C(x, y) → D(Fx, Fy)` per relevant endpoint pair:
**faithful** = injective on hom-sets, **full** = surjective. Include empty
source hom-sets: if distinct `x, y` collapse to `Fx = Fy`, `id_{Fx} ∈ D(Fx, Fy)`
can introduce a target transition with no source realization (e.g. an adapter
erasing a tenant or capability index). Even full faithfulness can still identify
isomorphic objects; strict endpoint identity and authority remain separate.

## Recovery across layers

Start from the actual suspended state and verify the lower layer can realize the
recovery path the upper layer needs. Suppose lower states `{0, 1}` expose
matching middle states, only `0` is visible at the top, the middle layer can
return `1 → 0`, yet the bottom allows only identities and `0 → 1`. Each layer
can reach an observation locally, but suspended at lower `1` the composite
cannot reach a top observation.

If path effects matter, match them too (a second debit plus refund restores the
balance while altering payment history). For migration, lifting transitions from
already-represented states says nothing about importing an unrepresented state
`y`; verify both destination construction and resumption under the contract.

## Realization strength

Keep realization strength independent of `structure` vs. `universal`:

- **literal:** exact mathematical realization on the declared domain.
- **effective realization:** native implementation honoring laws within budget.
- **bounded approximation:** states domain, included/excluded cases, losses,
  evidence strength, and refinement trigger; never silently drops required-valid
  behavior.
