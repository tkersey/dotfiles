# Latent Structure Recognition

Use algebraic and categorical knowledge to derive and recognize law-bearing
structure directly from code or requirements. Let theory suggest hypotheses and
concrete evidence discriminate them—never infer structure from naming or
syntactic resemblance alone.

## When recognition helps

- A required use needs its carrier, operations, observations, or composition
  derived from scratch (including an open algorithm behind a fixed interface).
- Repeated validators, branches, joins, folds, wrappers, interpreters, or
  transitions look structurally related.
- A temporary data structure is built only to be eliminated through a stable fold.
- Multiple projections duplicate one observation vocabulary, or compatibility
  checks repeat across boundaries.
- A concrete implementation plus an imminent variant appear constrained by one law.

Recognition can finish with a supported correspondence, its consequences, and
its limits without changing code. Adopting new abstraction machinery additionally
requires an evidenced engineering dividend and [consequential comparison](consequential-boundary.md).

## Excavation and discrimination

1. **Inspect actual code or attributed requirements.** Identify carriers,
   constructors, combinators, eliminators, sanctioned observations, effects,
   authority, failure modes, and resources. Do not erase effects, ordering,
   provenance, or resource bounds while generalizing.
2. **Recover the candidate structure's real definition.** Check the exact
   defining data, variance, laws, hypotheses, and equality in the
   [derivation atlas](derivation-atlas.md) or relevant mechanics guide—including
   unlisted structures. Distinguish mathematical premises from adoption
   prerequisites (a lawful monad can serve a static workflow; a schema and
   instance form a category and functor without a second schema).
3. **Separate requirements, candidate laws, and non-laws.** Test the candidate
   against its **nearest false friend**—the closest weaker or different structure
   that agrees on easy examples:
   - Pair vs. [pullback](mechanics/pullbacks-and-pushouts.md) (shared target + agreement equation).
   - Arbitrary merge vs. [pushout](mechanics/pullbacks-and-pushouts.md) (explicit overlap maps).
   - Multiplicity (bag) vs. set vs. ordered list ([algebra-driven design](domain-algebra/algebra-driven-design.md)).
   - Present-status quotient vs. continuation-distinguished states ([effects & coalgebras](effects-and-coalgebras.md#derive-state-from-continuations)).
   - Same-index pairing vs. [Day convolution](mechanics/day-convolution.md#when-a-pair-suffices).
   - Wrapper / DI container vs. [Tambara framing](mechanics/tambara-modules.md) or comonad.
   - Commuting square / PROP / DPO vs. [double category](mechanics/double-categories.md).
   - Observation API vs. [Yoneda](mechanics/yoneda-coyoneda.md); pure fold vs. effectful callback ([property-test derivation](domain-algebra/property-test-derivation.md)).
4. **Characterize the encoding relation precisely.** State four independent
   qualifiers together when describing existing code:
   - *Correspondence:* literal vs. observational (up to declared equivalence).
   - *Scope:* full claimed domain vs. named restricted/degenerate fragment.
   - *Law strength:* strict equations vs. lax comparison vs. pseudo/invertible
     coherence (never call violated strict equations "lax" without establishing
     the lax structure and its coherence laws).
   - *Placement:* concentrated in one module vs. distributed across owners.
   - Reserve **analogy only** for resemblance without an established
     correspondence. A lawful structure with no refactoring dividend stays lawful.
5. **Check the generalization dividend and transition.** If proposing a change,
   verify that unification genuinely removes duplicated semantic authority,
   eliminates caller choreography, derives a better algorithm, or strengthens a
   reusable proof—net of migration and correspondence costs. Preserve required
   observations through an explicit transition witness (adapter-first, legacy
   projection, or IR migration) and retire displaced checks only once their
   obligations are actually discharged.
