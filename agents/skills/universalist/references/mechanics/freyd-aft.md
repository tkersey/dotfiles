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

When these hold, a canonical left adjoint `Free : C0 -> B` exists with unit `eta : Id -> P . Free` satisfying the universal projection/factoring law. If any hypothesis fails, produce an obstruction report rather than pretending a builder exists.
