# Syntax / Semantics Pivot

Separate inspectable descriptions from execution when opaque behavior prevents
validation, replay, multi-interpretation, or auditing—and eliminate intermediate
materialization when consumers only need a fixed fold. The pivot is
bidirectional; neither direction is a universal default.

```text
Syntax world   = plans, operations, policies, queries, patches, frames
Semantic world = effects, traces, public behavior, policy outcomes, observations
Interpreter    = handle / compile / lower / render / project
Law            = admitted syntax denotes valid observed semantics
```

| Smell | Syntax artifact | Semantic artifact | Law |
| --- | --- | --- | --- |
| raw `name + args` tool calls | `ToolOperation` | external effect + trace | allowed op yields allowed trace |
| prose plans needing replay | `Plan` IR | execution trace | trace discharges obligations |
| scattered prompt policies | `PolicyRule` | `PolicyDecision` | agrees with allowed observations |
| boundary-crossing callbacks | operation/frame IR | interpreter effect | `apply(encoded, x) == oldCallback(x)` |

## Reverse pivot: choose representation by required elimination

Start with the native datatype and its fold; multiple interpreters alone do not
favor Church encoding.

| Required capability | Baseline / comparison | Deciding check |
| --- | --- | --- |
| Whole-structure fold only | native fold vs. Church-style producer | representation laws + eliminated allocation/obligation |
| One layer or repeated head/tail inspection | native pattern matching vs. Scott elimination | demand, repeated destruction, sharing, total cost |
| Substructures alongside recursive results | native recursion / paramorphism | original structure survives without rebuilding |
| Inspection, persistence, identity, sharing, rewrites | explicit datatype, graph, or IR | required capability remains available at its boundary |

### Worked representation: expression as its fold (Boehm–Berarducci)

For finite immutable trees in a pure, total, parametric setting:

```text
Expr       = Literal(Int) | Add(Expr, Expr)
Algebra<R> = { literal: Int -> R, add: (R, R) -> R }
CExpr      = ∀ R. Algebra<R> -> R

encode(e)(a) = foldExpr(a, e)
decode(c)    = c({ literal: Literal, add: Add })
```

Evaluation yields `3`, rendering yields `"(1+2)"`, and the constructor algebra
reconstructs `Add(Literal(1), Literal(2))`. Lower to a native fold or fused
loop when materialization can disappear; retain ordinary data when it is
already simpler.

**Claim boundaries & falsifiers:**

- **Parametricity ≠ host polymorphism:** Unrestricted host callbacks can cast,
  throw, diverge, mutate state, or consume resources. A polymorphic-looking
  callback proves neither initiality nor uniqueness (see
  [property-test derivation](domain-algebra/property-test-derivation.md#worked-transformation-foldbuild-fusion)).
- **Reconstruction is not confidentiality:** `decode` via the constructor
  algebra proves an unrestricted fold hides nothing. Confidentiality or
  authorization requires restricting interpreters or separate access control.
- **Keep explicit data at inspection, persistence, replay, and audit boundaries.**
  Never replace a reviewed durable plan with a mutable closure, and measure
  whole-lifecycle cost (allocation, reification, repeated destruction, lost
  sharing) on the actual workload before claiming a speedup.

## Mutable presentations of retained state

When compacting, caching, summarizing, or checkpointing retained state, separate
authoritative state, recoverable observations, and realization-specific state:

- A pure presentation edit preserves authoritative state and keeps every
  distinction required by downstream consumers either in the view or reachable
  within budget.
- Retain original identity and records wherever provenance, authority,
  historical occurrence, or exact replay requires them—a fresh observation of
  mutable state never establishes an earlier state unless an established
  invariant implies it.
- Reuse cached judgments only while **every** deciding premise holds (matching
  visible bytes or unchanged subject ID alone is insufficient), and never treat
  a retained result as a fresh effect execution.

## From construction rules to interpretation

When syntactic admission is meant to guarantee behavioral soundness, bind the
judgment to actual inputs, context, effects, failures, and handlers—formation
checks and types alone do not establish behavioral meaning, and rejecting
everything never satisfies required-valid behavior.

For justified syntax `C`, erasure `E : C → S`, ordinary interpreter `J`, and
justified interpreter `Ĵ` with evidence-forgetting map `U`, require:

```text
U ∘ Ĵ = J ∘ E
```

where `Ĵ` actually supplies valid evidence of the judgment (an unchecked
`valid = true` flag satisfies erasure agreement without soundness). Connect
this model to real execution via
[claim-directed correspondence](claim-appropriate-proof.md#claim-directed-correspondence).

For finite well-founded syntax (initial `F`-algebra), a semantic algebra
`α : F(D) → D`, justified algebra `β : F(D_R) → D_R`, and forgetful map
`m : D_R → D` lift local proofs to global soundness:

```text
m ∘ β = α ∘ F(m)   ⇒   m ∘ fold(β) = fold(α)
```

For higher-order syntax, include admitted environments and application closure
([laws in admitted contexts](claim-appropriate-proof.md#laws-in-admitted-contexts)).
For reusable code supporting multiple lawful resource assignments, preserve
correlations across inputs, captures, and mutually exclusive branches (two
exclusive conditional branches are not sequential double consumption; inferring
a duplication need never grants permission to duplicate).

## Transformations and changed interpreters

Preserving a judgment need not preserve observable behavior: under *"starting at
0, return 1 or 2"*, replacing `Add(1)` with `Add(2)` preserves the judgment while
changing the output. Prove the exact relation required (equivalence or permitted
refinement) via [transport across interpretations](claim-appropriate-proof.md#transport-across-interpretations).
Unchanged syntax can change meaning whenever its handler or evaluator changes—
reclassify affected claims under
[execution-time reclassification](consequential-boundary.md#execution-time-reclassification).

## Independent changes after fusion

Inlining a policy into a specialized loop preserves every current output yet can
forfeit the operator's right to swap or revoke that policy without restarting
the job or repeating committed effects. When hot replacement or revocation is
promised, keep a stable indirection through the policy owner (preventing stale
cached copies) or rebuild remaining work from
[recoverable state](claim-appropriate-proof.md#recovery-across-layers). If the
policy is fixed for the job's lifetime, specialization can stay inlined.
