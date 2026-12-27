# Sources and Claim Boundaries

Use mathematical sources only to support mathematical or programming claims;
software-architecture mappings are engineering interpretations unless the code
explicitly realizes the declared category, maps, laws, and hypotheses. Label
nontrivial claims honestly as **mathematical**, **programming**, **architecture
inference**, or **repository observation**.

## Primary references

- **Foundations & universal properties:** Mac Lane, *Categories for the Working
  Mathematician*; Riehl, [*Category Theory in Context*](https://emilyriehl.github.io/files/context.pdf);
  Cheng, [*The Joy of Abstraction*](https://doi.org/10.1017/9781108769389)
  (abstraction disputes pp. 28–30, 42–43; congruence pp. 93–94; derived axioms
  pp. 118, 121–122, 150–152, 383–384; cancellation & split witnesses §§15.3–15.6,
  20.5, 22.6; structure-respecting uniqueness §§16.4, 16.6, 18.3–18.4; full &
  faithful functors §21.5).
- **Transport and higher uniqueness.** Akasaka, [*Higher Dagger Category
  Theory I*](https://arxiv.org/html/2612.39976v1) (Prop. 3.4.2, Thm. 3.4.3,
  Cor. 3.5.3) proves compatibility for specific adjoints. The
  [stage argument](claim-appropriate-proof.md#which-stages-can-callers-combine)
  is a separate ordinary derivation. See [Kerodon §4.7.3](https://kerodon.net/tag/02H6)
  for contractibility and [Mathlib, DenseIff](https://leanprover-community.github.io/mathlib4_docs/Mathlib/CategoryTheory/Functor/KanExtension/DenseIff.html)
  for the restricted Yoneda characterization of density.
- **Domain algebra & folds:** Maguire, *Algebra-Driven Design*; Gibbons,
  [*Unifying Theories of Programming with Monads*](https://www.cs.ox.ac.uk/people/jeremy.gibbons/publications/utp-monads.pdf);
  Gibbons, Kidney, Schrijvers & Wu, [*Phases in Software Architecture*](https://www.cs.ox.ac.uk/people/jeremy.gibbons/publications/phases.pdf);
  Kiselyov, [*Boehm–Berarducci derivation*](https://okmij.org/ftp/tagless-final/course/Boehm-Berarducci.html);
  Wadler, [*Recursive Types for Free*](https://homepages.inf.ed.ac.uk/wadler/papers/free-rectypes/free-rectypes.txt);
  Reynolds, *Definitional Interpreters*; Danvy & Nielsen, *Defunctionalization at Work*;
  Singh, [*Computing Without Processors*](https://doi.org/10.1145/1978542.1978558) (pp. 49–52).
- **Residuated composition, Kan lifts & multivariable adjunctions:** Fujii,
  [*Enriched Categories and Tropical Mathematics*](https://arxiv.org/abs/1909.07620);
  Stubbe, [*Categorical Structures Enriched in a Quantaloid*](https://doi.org/10.70930/tac/3d34lf7w);
  Cheng, Gurski & Riehl, [*Multivariable Adjunctions and Mates*](https://arxiv.org/abs/1208.4520);
  Cruttwell & Shulman, [*A Unified Framework for Generalized Multicategories*](https://doi.org/10.70930/tac/mxocppsl).
- **Day & promonoidal convolution:** Day (1970, 1977); Kelly & Schmitt
  ([arXiv:math/0501383](https://arxiv.org/abs/math/0501383), §§2–3);
  McBride & Paterson, *Applicative Programming with Effects*; Capriotti &
  Kaposi, *Free Applicative Functors*; Robinson & Wrigley, *Day algebras*
  ([arXiv:2504.06200](https://arxiv.org/abs/2504.06200)); Dongol, Hayes & Struth,
  *Convolution, Separation and Concurrency* ([arXiv:1410.4235](https://arxiv.org/abs/1410.4235)).
- **Optics & Tambara modules:** Pastro & Street, *Doubles for monoidal categories*
  ([arXiv:0711.1859](https://arxiv.org/abs/0711.1859)); Riley, *Categories of Optics*
  ([arXiv:1809.00738](https://arxiv.org/abs/1809.00738)); Clarke et al.,
  *Profunctor Optics: a Categorical Update* ([arXiv:2001.07488](https://arxiv.org/abs/2001.07488));
  Capucci, *Seeing double through dependent optics* ([arXiv:2204.10708](https://arxiv.org/abs/2204.10708));
  Stroiński, *Module categories, internal bimodules and Tambara modules*
  ([arXiv:2210.13443](https://arxiv.org/abs/2210.13443)). *(Note: profunctor
  Tambara modules are distinct from equivariant Tambara functors and
  Tambara–Yamagami categories.)*
- **Double categories, equipments & open systems:** Ehresmann; Grandis & Paré
  (1999); Shulman, *Framed Bicategories and Monoidal Fibrations*
  ([arXiv:0706.1286](https://arxiv.org/abs/0706.1286)); Courser
  ([arXiv:2008.02394](https://arxiv.org/abs/2008.02394)); Patterson
  ([arXiv:2304.00447](https://arxiv.org/abs/2304.00447)); Lambert & Patterson
  ([arXiv:2403.19884](https://arxiv.org/abs/2403.19884)); Myers
  ([arXiv:2005.05956](https://arxiv.org/abs/2005.05956)); Libkind & Myers
  ([arXiv:2505.18329](https://arxiv.org/abs/2505.18329)).
- **Pullbacks, pushouts & DPO rewriting:** Lack & Sobociński, *Adhesive Categories*;
  Ehrig et al., *Fundamentals of Algebraic Graph Transformation*; Fong & Spivak,
  *Seven Sketches in Compositionality*.
- **Effects, coalgebras, directed containers, Freyd & operads:** Rutten,
  [*Universal coalgebra*](https://ir.cwi.nl/pub/4802); Atkey,
  [*Parameterised Notions of Computation*](https://bentnib.org/paramnotions-jfp.pdf);
  Uustalu & Vene, [*Comonadic Notions of Computation*](https://doi.org/10.1016/j.entcs.2008.05.029);
  Ahman & Uustalu, [*Directed Containers as Categories*](https://arxiv.org/html/1604.01187);
  Niu & Spivak, [*Polynomial Functors*](https://toposinstitute.github.io/poly/poly-book.pdf)
  (July 17, 2024 draft: §§3.10, 6.1, Def. 4.18, Ex. 6.67, Def. 7.55); Power &
  Robinson (premonoidal); Power & Thielecke (Freyd); Spivak, *The Operad of
  Wiring Diagrams*.
- **Resource separation, causal dynamics & recent work:** Li, Doenges & Azevedo
  de Amorim, [*Fibered Separation Logic*](https://arxiv.org/html/2611.08685v1)
  (§§5.2–5.3, §6.1); Meadows, *Thinking in Systems* (2009); *Algebraic World
  Model* ([arXiv:2610.40503v1](https://arxiv.org/html/2610.40503v1)); Szilvasy,
  [*Univalent Non-Associative Categorical Structures*](https://arxiv.org/abs/2611.00068);
  Rideau, [*Creators, Turtles and Puppeteers*](https://arxiv.org/html/2612.24412v1);
  Eremondi, [*Expanding Universes à la Tarski*](https://arxiv.org/html/2612.24828v1#S2.SS3);
  Blanchi et al. ([arXiv:2612.28457v1](https://arxiv.org/html/2612.28457v1#A2));
  Fairbanks, Carlson & Spivak, *Comonads as Spaces* (arXiv:2607.15091v1 — July
  2026 preprint; treat software mappings as architecture inference).
