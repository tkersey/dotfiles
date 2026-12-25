# Freyd Categories and Operadic Wiring

Use when pure transformations and order-sensitive effects share types, or when
typed hierarchical assembly is itself domain syntax with multiple semantic
interpretations. Both are `structure` claims.

## Freyd / premonoidal categories for ordered effects

Use when call-by-value evaluation order matters, an effect wrapper (`Promise`,
`IO`, state, DB, network, audit) hides sequencing semantics, or reordering /
parallelization is proposed without a commutativity proof.

Data:
- **`C`:** pure category (cartesian/monoidal)—validation, normalization,
  planning, static policy.
- **`K`:** effectful premonoidal category—DB writes, network calls, clocks,
  RNG, filesystem, exceptions, mutation, audit emission.
- **`J : C → K`:** identity-on-objects pure embedding preserving identities and
  composition (`J(id) = id`, `J(g ∘ f) = J(g) ∘ J(f)`).

**Centrality law:** Pure morphisms (`J(f)`) are **central**—they commute with
surrounding effects. General effectful morphisms in `K` do **not** satisfy
interchange; evaluation order stays observable. Reordering or parallelizing two
effectful operations requires an explicit observational commutativity or
resource-disjointness witness, never a static-plan or framing abstraction alone.

A strong monad gives a Freyd category via its Kleisli category, while a Freyd
presentation is more primitive for first-order architecture (higher-order
closure / representability is a separate hypothesis).

**Falsifiers:** reordering two accepted computations changes observable trace,
result, or state; an operation embedded in `C` performs hidden effects or
reads mutable state; parallelization duplicates or discards a single-use
resource without a law.

*(Do not confuse Freyd categories with Freyd's General Adjoint Functor Theorem
in [residuated composition](residuated-composition.md#kan-lifts-and-freyds-adjoint-functor-theorem).)*

## Colored operads, PROPs, and traced wiring

Use when components have typed input/output ports, hierarchical assembly is
domain meaning (a composite subsystem remains a component), and the same wiring
must support multiple semantic algebras (production, test, simulation, cost,
security, audit, deployment).

Data:
- **Colors:** interface / port / subsystem types.
- **Operations:** typed many-input → one-output assemblies
  (e.g. `buildUserService : (Database, Cache, Policy) → UserService`).
- **Unit & substitution:** identity wiring and plugging composite subsystems
  into matching typed input slots, associative and unital.
- **Symmetry discipline:** choose **planar / nonsymmetric** operads when input
  order is observable; allow input permutations only where proved symmetric.
- **Semantic algebras:** assign concrete objects to colors and concrete maps to
  operations, preserving units and substitution:
  ```text
  interpret(substitute(f, g₁, …, gₙ)) == compose(interpret(f), interpret(g₁), …, interpret(gₙ))
  ```

**Extensions when single-output trees are too narrow:**
- **PROP / properad:** when multiple distinct outputs are fundamental (do not
  artificially bundle outputs in ways that hide wiring dependencies).
- **Traced / coalgebraic wiring:** when explicit feedback loops exist (verify
  well-foundedness, termination, or [system dynamics](../system-dynamics.md)).

**Falsifiers:** illegal port wiring is admitted; a required composite cannot be
expressed; two semantic algebras disagree on a preserved observation; or
order-sensitive effects are placed in a symmetric grammar without proof.
