# Double Categories, Equipments, and Virtual Cells

Use when a system has **two composable arrow families** (horizontal processes
or relations and vertical migrations, refinements, or interface maps) linked by
**typed compatibility squares** that paste in both directions.

A double category is a **`structure` claim**, not a universal construction (only
specific additions like companions, conjoints, or restrictions carry universal
properties). Mathematically, the two arrow families need not have distinct
underlying types—for example, commutative squares `Sq(C)` use arrows of `C` in
both directions. For a new engineering abstraction, require an evidenced
dividend from actually composing and pasting in both directions rather than a
single commuting square, ordinary 2-category, PROP, or DPO rewrite.

## Core data and laws

- **Objects:** interfaces, schemas, types, or boundary worlds.
- **Horizontal 1-cells (`A ↛ B`):** processes, services, relations, profunctors,
  spans/cospans, or queries, with horizontal identities and composition `⊙`
  (strict or pseudo up to coherent isomorphism).
- **Vertical 1-cells (`A → A'`):** strict maps, schema migrations, interface
  changes, or refinements, with vertical identities and composition `∘`.
- **2-cells (typed squares):** witness compatibility between a horizontal arrow
  `M : A ↛ B`, a transformed horizontal arrow `N : A' ↛ B'`, and vertical maps
  `f : A → A'`, `g : B → B'`:
  ```text
       M
    A -/-> B
  f |  α   | g
    v      v
   A' -/-> B'
       N
  ```
- **Laws:** both horizontal and vertical category laws (unit, associativity—with
  coherence isomorphisms in pseudo double categories), horizontal pasting of
  squares, vertical pasting of squares, **interchange** (pasting a 2×2 grid
  horizontally-then-vertically agrees with vertically-then-horizontally up to
  declared coherence), and double-functor interpretation preservation.

Interchange of squares **never** implies runtime effect commutativity or safe
parallelism—check [Freyd centrality](effects-and-wiring.md) separately.

## Equipments (framed bicategories)

In a **framed bicategory / equipment**, strict vertical maps `f : A → B` induce
horizontal counterparts:
- a **companion** `f_! : A ↛ B` (same direction) and/or
- a **conjoint** `f^* : B ↛ A` (opposite direction),

satisfying the unit/counit triangle laws and supporting **restriction** (base
change) of loose horizontal arrows along strict vertical maps (e.g. reindexing
a relational query or open system along a schema/interface map). Record which
strict maps admit companions/conjoints, verify their triangle/base-change laws,
and fail closed on unsupported maps rather than assuming a total equipment.

## Virtual cells

A **virtual double category** has objects, a category of vertical maps,
horizontal arrows, and cells with a finite (possibly empty) ordered path of
horizontal inputs `(M₁, …, Mₙ)`, one horizontal output `N`, and vertical end
maps. Cells compose by substituting into matching input slots (concatenating
input paths, matching adjacent boundaries, composing outer vertical maps) with
associativity and horizontal identity cells (Cruttwell & Shulman, Def. 2.1).

**Non-representability counterexample:** Take one object, only the identity
vertical map, four distinct horizontal arrows `A, B, R, S`, their identity
cells, and just two non-identity cells `(A, B) → R` and `(A, B) → S`. Only
identity substitutions are possible, so all virtual double-category laws hold.
Yet a representing horizontal composite `A ⊙ B` would require unary cells into
both `R` and `S`—no arrow has both, and adding a sentinel composite alters the
model. Virtual cell substitution alone does **not** establish horizontal
composition or two-dimensional pasting; discharge those separately when
required.

## Established engineering readings

- **Open systems (structured cospans):** `L(input) → system ← L(output)`.
  Horizontal composition glues output to input by [pushout](pullbacks-and-pushouts.md);
  vertical arrows change interfaces; squares map internal systems while
  respecting both interface legs. A side-by-side monoidal tensor is independent
  of horizontal interface gluing.
- **Functions and relations:** horizontal arrows are relations/queries, vertical
  arrows are functional data maps, and squares witness that a map preserves or
  transports a query—preventing relational queries from being mangled into
  partial functions.
- **Double categories vs. DPO rewriting:** a double category can organize
  rewrite rules as horizontal arrows and host maps as vertical arrows, while
  pushout-complement existence, dangling/identification checks, and adhesiveness
  remain independent obligations under [pullbacks & pushouts](pullbacks-and-pushouts.md#double-pushout-rewriting-and-adhesiveness).
