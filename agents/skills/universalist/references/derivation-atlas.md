# Derivation Atlas

Use the rows as hypotheses. If the question itself is open, work out
what a caller could still demand of an arbitrary part. Apply the same
reasoning to whatever that calculation leaves unknown. Changing the
order of two decisions can turn a
[representation question into a strategy question](semantic-compression.md#what-could-the-reader-ask-instead).
Investigate unlisted constructions freely. Check hypotheses, laws,
interpretation and native alternatives before retaining one.

## Where does the unknown live?

| Question / unknown location | Mathematical structure | Claim default | Native realization | Deep guide |
| --- | --- | --- | --- | --- |
| Independent fields must coexist | Product | `structure` / `universal` | record / struct | [Algebra-driven design](domain-algebra/algebra-driven-design.md) |
| Mutually exclusive cases | Coproduct | `structure` / `universal` | tagged union / enum | [Algebra-driven design](domain-algebra/algebra-driven-design.md) |
| Stable validity predicate | Refined type / equalizer | `structure` (equalizer: `universal`) | checked constructor (no forced normalizer) | [Algebra-driven design](domain-algebra/algebra-driven-design.md) |
| Two views must agree on a shared target | Pullback (`A ×_C B`) | `structure` or `universal` | checked pair or shared-coordinate product `T × X × Y` | [Pullbacks & pushouts](mechanics/pullbacks-and-pushouts.md) |
| Can summaries join without confirming witnesses? | Fiber-union exactness / `∃_q ⊣ q* ⊣ ∀_q` | `structure` (communication bound if arbitrary) | candidate filter + witness check or refined key | [Summary joins](mechanics/pullbacks-and-pushouts.md#can-we-join-the-summaries) |
| Two sources glue along explicit overlap | Pushout (`A +_O B`) | `structure` or `universal` | congruence-closed merge with provenance | [Pullbacks & pushouts](mechanics/pullbacks-and-pushouts.md) |
| Delete–preserve–add graph/model rewrite | Pushout complement + DPO | `structure` | rewrite rule `L ← K → R`, gluing/dangling checks | [Pullbacks & pushouts](mechanics/pullbacks-and-pushouts.md#double-pushout-rewriting-and-adhesiveness) |
| Uniformly natural layout / observation | Yoneda / Coyoneda | `universal` (if claiming bijection) | index route table / deferred payload + path | [Yoneda & Coyoneda](mechanics/yoneda-coyoneda.md) |
| Callbacks or closures cross a boundary | Defunctionalization | `structure` | tagged IR + `apply` interpreter | [Yoneda & Coyoneda](mechanics/yoneda-coyoneda.md#defunctionalization) |
| Missing component in a fixed composite | Right residuals (`h/f`, `g\h`) / Kan lifts | `universal` (ordered/bicategorical) | intersection, anti-join, exact revision check, or lift | [Residuated composition](mechanics/residuated-composition.md) |
| Can a projection support a free builder? | Freyd GAFT | `universal` (sufficient, not necessary) | bounded template family or scoped obstruction | [Residuated composition](mechanics/residuated-composition.md#kan-lifts-and-freyds-adjoint-functor-theorem) |
| Operations and laws from required uses | Initial algebra / domain algebra | `structure` (initiality: `universal`) | native types, summary monoid, or IR + interpreters | [Algebra-driven design](domain-algebra/algebra-driven-design.md) |
| What must a part or summary retain? | Syntactic congruence / generated questions | `structure` (coarsest exact on saved data) | closed observation set or partition refinement | [Generated questions](domain-algebra/algebra-driven-design.md#generate-the-questions-a-part-must-answer) |
| Which stages or menus can combine freely? | Pass-through interface / Galois polarity | `structure` (largest family or maximal pairs) | `J_X → J_Y` stages or maximal compatible menus | [Stage composition](claim-appropriate-proof.md#which-stages-can-callers-combine) / [Coexisting freedoms](mechanics/residuated-composition.md#can-the-freedoms-coexist) |
| Inspectable syntax vs. direct fold/elimination | Syntax–semantics / Boehm–Berarducci | `structure` (initiality: `universal`) | explicit IR, native fold, or fused loop | [Syntax–semantics pivot](syntax-semantics-pivot.md) |
| Ongoing behavior, continuations, or strategies | Behavioral coalgebra / polynomial `State → p(State)` | `structure` (no automatic finality) | state transition + observation / partition minimization | [Effects & coalgebras](effects-and-coalgebras.md) |
| Pure values vs. order-sensitive effects | Freyd / premonoidal category | `structure` | pure/effect boundary + centrality discipline | [Effects & wiring](mechanics/effects-and-wiring.md) |
| Typed hierarchical component assembly | Colored operad / PROP / traced | `structure` | typed port grammar + substitution + semantic algebras | [Effects & wiring](mechanics/effects-and-wiring.md#colored-operads-props-and-traced-wiring) |
| Resource framing and specification refinement | Fibered separation logic / coreflection | `structure` (core: `universal`) | scoped ownership handle + frame-preserving ops | [Resource-sensitive effects](resource-sensitive-effects.md) |
| Indexed descriptions over a tensor or kernel | Day / promonoidal convolution | `universal` (Kan/coend) or `structure` | indexed family, decomposition sum, or pair reduction | [Day convolution](mechanics/day-convolution.md) |
| Edits, constant complements, or context framing | Lenses / optics / Tambara modules | `structure` (terminal editor: `universal`) | `V × R` state completion, optic, or framed profunctor | [Optics & Tambara](mechanics/tambara-modules.md) |
| Two composable arrow families + typed squares | Double category / equipment / virtual double | `structure` (companions/restrictions: `universal`) | horizontal + vertical ops + pasting/substitution API | [Double categories](mechanics/double-categories.md) |
| Explicit positions + composable refocusing | Directed containers / retrofunctors | `structure` | zipper / cursor / shape + position composition | [Directed containers](mechanics/directed-containers.md) |
| Smaller probe set settling a larger question | Separation, reconstruction or compactness | `structure` (prove the requested scope) | distinguishing queries or a decoder on reachable inputs | [Semantic compression](semantic-compression.md) |
| Can a later read replace saved state? | Strategy cover / decision-timing shift | `structure` (minimum cover, not unique) | covering groups by reply slice or early-read split | [Reader queries](semantic-compression.md#what-could-the-reader-ask-instead) |
| Accumulation, delays, feedback, or overrides | Causal / system dynamics | `structure` (empirical/causal) | admission budget, explicit pending state, or `do`-test | [System dynamics](system-dynamics.md) |

## Structure versus universal claims

Never conflate a **lawful structure** (`structure`) with a **universal construction** (`universal`):

- **Structure claim** (monoid, coalgebra, Freyd category, operad, Tambara module, double category, directed container, checked constructor): prove the defining data, equations, preservation under permitted operations, effectivity, and falsifier. Do **not** fabricate mediation or uniqueness.
- **Universal claim** (pullback, pushout, initial algebra, Yoneda bijection, terminal editor, right residual, Kan extension/lift, specification core): additionally discharge the [universal witness contract](claim-appropriate-proof.md#universal-witness-contract)—explicit diagram, competitor universe, direction, factorization, and structure-respecting uniqueness.
- **Native lowering:** An advanced derivation frequently lowers to a plain native record, map, loop, or enum (`UNI-ORDINARY`). Prefer the smallest adequate realization, not the most sophisticated name.

## Three orthogonal design choices

Keep these axes separate so one problem does not borrow the wrong formalism:

1. **Presentation (how an artifact is generated or observed):**
   - *Algebraic* (generators + equations → AST/IR, initial algebra);
   - *Probes* (which differences can we detect and which operations can we [recover](semantic-compression.md)?)
   - *Positional / situated* (shapes + composable positions → [directed containers](mechanics/directed-containers.md)).
2. **Description composition (how indexed artifacts combine):**
   - *Same index* → pointwise/Hadamard product `F(c) × G(c)` (no decomposition sum);
   - *All legal tensor decompositions* → [Day convolution](mechanics/day-convolution.md) (check whether a coproduct base reduces it to a pair);
   - *Partial / relation-valued / provenance-bearing splits* → promonoidal convolution;
   - *Recursive insertion into typed slots* → [operadic substitution](mechanics/effects-and-wiring.md#colored-operads-props-and-traced-wiring);
   - *Value-dependent next step* → monadic composition (not static applicative/Day).
3. **Context action (how a generalized capability survives surrounding context):**
   - *Endpoint framing under an ambient monoidal world* → [Tambara modules & optics](mechanics/tambara-modules.md);
   - *Order-sensitive execution* → [Freyd categories](mechanics/effects-and-wiring.md) (static Day, Tambara framing, and double-category interchange **never** imply effect commutativity or safe parallelism).

## Native language encoding matrix

| Construction | Rust / Haskell / ML | TypeScript / Kotlin / Java | Go / Python / dynamic |
| --- | --- | --- | --- |
| Product | struct / record | interface / class / record | struct / dataclass |
| Coproduct | enum with payload / ADT | discriminated union / sealed class | tagged union + exhaustive tests |
| Refined type | newtype + smart constructor | branded wrapper / value class | checked constructor + validator |
| Pullback | shared-coordinate struct or checked pair | checked compatibility class | validated pair constructor |
| Free syntax / IR | ADT / GADT + `match` | sealed hierarchy + visitor | tagged union + interpreter |
| Observation vocabulary | enum + `observe` fn | discriminated union + dispatcher | enum / dataclass + dispatcher |

When the host language cannot enforce an invariant statically, name the trusted admission boundary, guard every bypass/deserialization path, and attach property tests.

For full bibliography and mathematical-vs-engineering claim boundaries, see [sources.md](sources.md).
