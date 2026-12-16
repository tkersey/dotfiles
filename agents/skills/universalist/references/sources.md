# Sources and claim boundaries

Use sources only to support mathematical/programming claims. Architecture recommendations are engineering interpretations unless the repo explicitly models the relevant category, maps, universal property, and law.

Stable references:

- Mac Lane, *Categories for the Working Mathematician*: adjunctions, products/coproducts, limits/colimits, pullbacks, pushouts, density, Yoneda, Kan extensions, monads, and comonads.
- Riehl, *Category Theory in Context*: modern presentation of universal properties, limits/colimits, pullbacks/pushouts, adjunctions, density, and Kan extensions.
- Eugenia Cheng, [*The Joy of Abstraction*](https://doi.org/10.1017/9781108769389): abstraction disputes (pp. 28–30, 42–43), equivalence and operation compatibility (pp. 93–94), conditional axioms and coherence (pp. 118, 121–122, 150–152, 383–384), cancellation and split witnesses (§§15.3–15.6, 20.5, 22.6), structure-respecting universal comparison (§§16.4, 16.6, 18.3–18.4), and endpoint-specific full/faithful functors (§21.5). Printed page numbers; the boundary-design uses in latent recognition, domain algebra, and claim-appropriate proof are engineering applications under their stated hypotheses.
- Charles Ehresmann's work on categories internal to categories: foundational source of double categories.
- Marco Grandis and Robert Paré, “Limits in Double Categories,” *Cahiers de Topologie et Géométrie Différentielle Catégoriques* 40 (1999): double limits, tabulators/cotabulators, and two-dimensional universal properties.
- Michael Shulman, “Framed Bicategories and Monoidal Fibrations,” *Theory and Applications of Categories* 20 (2008); arXiv:0706.1286: pseudo double categories, framed bicategories/equipments, companions, conjoints, restrictions, and base change.
- Thomas Fiore, Nicola Gambino, and Joachim Kock, “Monads in Double Categories,” *Journal of Pure and Applied Algebra* 215 (2011); arXiv:1006.0797, and “Double Adjunctions and Free Monads,” arXiv:1105.6206: formal category theory, double adjunctions, universal squares, and free monads.
- Kenny Courser, “Open Systems: A Double Categorical Perspective,” arXiv:2008.02394: symmetric monoidal double categories of structured/decorated cospans and applications to open circuits, Markov processes, and Petri nets.
- Evan Patterson, “Structured and Decorated Cospans from the Viewpoint of Double Category Theory,” arXiv:2304.00447: equipments and compositional open systems.
- Michael Lambert and Evan Patterson, “Representing Knowledge and Querying Data using Double-Functorial Semantics,” arXiv:2403.19884: functions, relations, double functors, and relational-query semantics.
- David Jaz Myers, “Double Categories of Open Dynamical Systems,” arXiv:2005.05956: indexed double categories and compositional dynamical systems.
- Sophie Libkind and David Jaz Myers, “Towards a Double Operadic Theory of Systems,” arXiv:2505.18329: systems as modules over symmetric monoidal double categories of interfaces and interactions.
- Brian Day, “On closed categories of functors,” *Reports of the Midwest Category Seminar IV*, LNM 137 (1970): original Day convolution.
- Brian Day, “Promonoidal functor categories” (1977): convolution over promonoidal kernels.
- Edmund Robinson and Joshua Wrigley, “Day algebras,” *Mathematical Structures in Computer Science* 36 (2026), e6; arXiv:2504.06200.
- McBride and Paterson, “Applicative Programming with Effects.”
- Capriotti and Kaposi, “Free Applicative Functors.”
- Rivas and Jaskelioff, “Notions of Computation as Monoids.”
- Dongol, Hayes, and Struth, “Convolution, Separation and Concurrency,” arXiv:1410.4235.
- Lack and Sobociński, “Adhesive Categories.”
- Ehrig et al., *Fundamentals of Algebraic Graph Transformation*.
- Spivak/Wisnesky functorial data migration work and Schultz/Wisnesky, “Algebraic Data Integration.”
- Fong and Spivak, *An Invitation to Applied Category Theory* / *Seven Sketches in Compositionality*.
- Nelson Niu and David I. Spivak, [*Polynomial Functors: A Mathematical Theory of Interaction*](https://toposinstitute.github.io/poly/poly-book.pdf), July 17, 2024 draft: interaction products §§3.10 and 6.1; state machines Definition 4.18 and Example 6.67; retrofunctors Definition 7.55, pp. 256–258. Page and theorem references here name that draft, not a later edition. Software ownership and continuation examples are engineering applications. The routing evaluation corpus independently tests the final tensor/op-cartesian clause of Theorem 5.73 on pp. 165–166; its counterexample does not invalidate the preceding adjoint triple.
- Reynolds, “Definitional Interpreters for Higher-Order Programming Languages.”
- Danvy and Nielsen, “Defunctionalization at Work.”
- Power and Robinson, “Premonoidal Categories and Notions of Computation.”
- Power and Thielecke, “Closed Freyd- and kappa-categories.”
- Spivak, “The Operad of Wiring Diagrams.”
- Garner, “Ionads.”
- Ahman and Uustalu on categories as polynomial comonads on `Set`.
- Fairbanks, Carlson, and Spivak, “Comonads as Spaces,” arXiv:2607.15091v1 (2026).
- Ross Street and Craig Pastro, “Doubles for monoidal categories,” *Theory and Applications of Categories* 21 (2008); arXiv:0711.1859.
- Clarke et al., “Profunctor Optics: a Categorical Update,” *Compositionality* 6 (2024); arXiv:2001.07488.
- Matteo Capucci, “Seeing double through dependent optics,” arXiv:2204.10708.
- Mateusz Stroiński, “Module categories, internal bimodules and Tambara modules,” *Proceedings of the London Mathematical Society* 128 (2024); arXiv:2210.13443.
- Mitchell Riley, “Categories of Optics,” arXiv:1809.00738.

## Current-preprint boundary

“Comonads as Spaces” is a July 2026 v1 preprint. Treat its stated theorems as mathematical research claims from that version. Treat mappings to codebase locality, dependency neighborhoods, Exact Context germs, impact analysis, and Universalist certificates as research-informed architecture inference.

“Day algebras” was published in 2026 and generalizes Day extension to algebraic and partial operations. Treat Universalist mappings to software architecture selectors, context residuals, and agent workflows as engineering interpretation unless the code explicitly realizes the relevant functor category, kernel, and laws.

Tambara-module results are established categorical/programming-language results under their stated hypotheses. Treat mappings to middleware, tenant/evidence/capability framing, Exact Context, comonadic halos, repository architecture, and coding-agent workflows as engineering interpretations unless the code models the ambient action, profunctor, framing laws, and representation assumptions.

Treat mappings to repository refactors, migrations and query transport as
engineering interpretations until the actual variant's laws and effective
interpretation are established.

Mark every nontrivial claim as one of:

- mathematical;
- programming;
- architecture inference;
- repo observation.

For pullback/pushout claims distinguish formal universal property, software approximation, and analogy. Do not call a join a pullback or merge a pushout without their actual maps and factorization obligations.

For double-category claims distinguish:

```text
literal strict/pseudo/virtual double category or equipment
effective repository-native realization of arrow/square/pasting laws
two-dimensional diagram analogy only
```

For [virtual structures](mechanics/double-categories.md#virtual-cells), follow
[Cruttwell and Shulman, Definition 2.1](https://arxiv.org/pdf/0907.2460#page=10).
For a new strict or pseudo realization require two semantically distinct arrow families, identities and composition in both directions, typed squares, both pastings, interchange/coherence, double-functor preservation, and effective normalization/resources/invalidation. Do not call two categories, a commuting square, a PROP diagram, or DPO rewriting a double category. Do not infer effect commutativity from interchange. Do not claim equipment without companions, conjoints, or restrictions and their laws.

For comonadic spatiality claims distinguish literal structure, effective approximation, and metaphor. Require center/coherence, basis/halo evidence, restriction, continuity, and resources.

For Day/promonoidal convolution distinguish literal Kan/coend construction, effective realization, and convolution-inspired aggregation. Require tensor/kernel, unit, decompositions, quotient, representable and interpretation laws, and resources.

For Tambara/contextual-morphism claims distinguish literal Tambara structure, effective software encoding, and framing analogy. Require ambient and endpoint actions, profunctor, frame operation, unit/associativity/naturality/coherence, interpretation, representability status, and effective context representation.

The term **Tambara** is overloaded. Distinguish profunctor/module-category Tambara modules from equivariant Tambara functors and Tambara-Yamagami categories.

For [residuated composition](mechanics/residuated-composition.md), see
Soichiro Fujii, [*Enriched Categories and Tropical Mathematics*](https://arxiv.org/abs/1909.07620)
(matrix composition, right extension, right lifting, Isbell hull);
Isar Stubbe, [*Categorical Structures Enriched in a Quantaloid: Categories, Distributors and Functors*](https://doi.org/10.70930/tac/3d34lf7w);
Cheng, Gurski and Riehl, [*Multivariable Adjunctions and Mates*](https://arxiv.org/abs/1208.4520);
and Cruttwell and Shulman, [*A Unified Framework for Generalized Multicategories*](https://doi.org/10.70930/tac/mxocppsl).
Distinguish right adjoints to composition, exact factorization, and
effective realization. Local-contract derivation, native lowering, and
continuation obligations are engineering applications under the stated
hypotheses. A relational model does not establish totality, progress,
or resource guarantees.

In [*Creators, Turtles and Puppeteers*](https://arxiv.org/html/2612.24412v1),
§§4 and 7.3–7.4, François-René Rideau distinguishes preparation,
implementation and control. He explains why observability alone need
not compose and poses the problem of independent replacement after inlining.
The [strategy test](effects-and-coalgebras.md#who-can-choose-an-outcome)
and [finite recovery examples](claim-appropriate-proof.md#recovery-across-layers)
are engineering deductions. The paper proposes a migration experiment in §8.

Joseph Eremondi, [*Expanding Universes à la Tarski*](https://arxiv.org/html/2612.24828v1#S2.SS3),
uses a rule for an entire constructor layer to build structure over sizes.
The [mixed cases](domain-algebra/algebra-driven-design.md#when-rules-meet)
and [restriction argument](claim-appropriate-proof.md#restricting-a-recursive-solution)
are independent applications. The latter assumes the needed uniqueness
and compatibility explicitly.

## Codex workflow sources

- OpenAI Codex Subagents: https://developers.openai.com/codex/subagents
- OpenAI Codex Subagent concepts: https://developers.openai.com/codex/concepts/subagents
- OpenAI Codex Skills: https://developers.openai.com/codex/skills
