# Freyd/AFT Boundary Diagnostic

Use after a lift-shaped boundary appears.

Question:

```text
Is P : B -> C0 disciplined enough to support a canonical Free : C0 -> B?
```

Checklist (Freyd's General Adjoint Functor Theorem hypotheses):

1. `B` and `C0` are locally small, and `B` is small-complete (can form all small limits / combine constraints).
2. `P : B -> C0` is continuous (preserves all small limits / preserves constraints enough to test).
3. Solution-set condition: for each object `x` in `C0`, there is a small set of candidates `(b_i, f_i : x -> P(b_i))` through which every `f : x -> P(b)` factors along some `h : b_i -> b` in `B` (a bounded family of implementation templates).

When these hold, a canonical left adjoint `Free : C0 -> B` exists with unit `eta : Id -> P . Free` satisfying the universal projection/factoring law. GAFT is sufficient, not necessary: if a hypothesis fails (for example `Id : FinSet -> FinSet` has a left adjoint even though `FinSet` lacks all small products), GAFT does not supply the adjoint—either construct and verify the adjunction directly, or emit an obstruction report when an actual failure of existence (such as failing to preserve a required limit) is established.
