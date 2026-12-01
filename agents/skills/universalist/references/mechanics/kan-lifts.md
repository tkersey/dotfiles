# Kan Lifts

Use Kan lifts when the unknown lives behind a fixed projection or
interpreter `P : B -> C0`. Given `F : A -> C0`, postcomposition
`P_* : [A,B] -> [A,C0]` sends `H` to `P o H`.

## Left and right universal properties

When the indicated lifts exist, the left lift has unit
`eta : F => P o Lft_P F` and the right lift has counit
`eps : P o Rft_P F => F`. For every admissible `H : A -> B`:

```text
Nat(Lft_P F, H) ~= Nat(F, P o H)
Nat(H, Rft_P F) ~= Nat(P o H, F)
```

The bijections are natural in H and are given by composition with the
unit or counit and whiskering with P. Each comparison factors uniquely
through the corresponding universal cell. When available for all F,
the lifts are adjoints `Lft_P ⊣ P_* ⊣ Rft_P`. A single lift need
not assemble into such an adjunction for all diagrams. If
`L ⊣ P ⊣ R` already exists, these lifts are pointwise
`L o F` and `R o F`.

Software applications: a left lift can freely supply forgotten
structure (e.g. free group on a set); a right lift can express the
greatest sound obligation in a suitable ordered model. Neither
direction alone promises exact projection, progress, or executable
realization. Compare against an ordinary builder, adapter, or
constraint calculation:

```text
project(realize(case)) == required(case)
```

This exactness law is useful when required, but does not by itself
establish a Kan universal property. A comparison cell may not be an
isomorphism. Specify the order or comparison direction, rather than
reading every arrow as equality or implementation refinement.

## Locate the actual failure

- Exact factorization: establish whether a permitted H can satisfy
  the required equality/equivalence `P o H ~= F`.
- Universal lifting: exhibit failure of existence, mediation, or
  uniqueness over the declared competitors, or prove nonrepresentability.
- Effective realization: identify the representation, computability,
  or resource premise that prevents realization within accepted constraints.
- Unresolved: missing authority, evidence, or an untried plausible
  alternative is not a nonexistence proof.

A forgetful projection can admit many lifts or a free one; loss of
information alone does not exclude an exact factorization. Unbounded
templates can obstruct a particular effective realization without
refuting abstract existence. The failure of one candidate or of exact
factorization does not refute a noninvertible universal comparison.
Use [claim-appropriate proof](../claim-appropriate-proof.md) for the
actual claim, and [residuated composition](residuated-composition.md)
when a known composite context determines a local obligation.
