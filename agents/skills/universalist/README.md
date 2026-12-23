# Universalist 19.0.1

[Universalist](SKILL.md) uses algebra and category theory to derive software
architecture from relationships between computations. A fixed public
interface can still leave an algorithm or representation to discover.

## What changes in the code?

| Engineering question | What the relationship gives us | What would change the answer |
|---|---|---|
| [Can two services choose when to convert a row?](references/mechanics/yoneda-coyoneda.md#when-can-a-layout-be-data) | Run layout on column indices. Agreement under every conversion forces one index per output. Fuse layouts by indexing. | Bijective renaming alone allows routing based on equality. |
| [Can clients stop holding a lock?](references/mechanics/residuated-composition.md#what-operation-would-let-the-caller-stop-coordinating) | An exact revision check must express observed absence. Put the check and publication together at the store. | Uniqueness of a single key can call for a weaker operation. |
| [What must a mute switch remember?](references/mechanics/tambara-modules.md#which-edits-must-agree) | Replacement laws force a preferred level behind the displayed bit. [Every compatible reachable editor maps to the same product](references/mechanics/tambara-modules.md#what-must-any-compatible-editor-remember). | Deliberately resetting the level gives a different setter. |
| [Can an operator predict an override from logs?](references/system-dynamics.md#observing-a-setting-and-overriding-it) | Changing the setting rule distinguishes two mechanisms that agree on every ordinary run. | An independently established dependency can settle the prediction. |

Start with the caller's own problem. A useful result might be a native
operation, an algorithm, an eliminated obligation, a reason to keep an
existing design or a proof that a guarantee needs an additional fact.
The mathematical argument can disappear from the implementation.

The [recognition guide](references/latent-structure-recognition.md),
[domain algebra](references/domain-algebra/algebra-driven-design.md) and
[focused mechanics](advanced-mechanics.md) support that inquiry. All 56
construction cards and 12 architectural axes remain available. Unlisted
constructions have the same proof obligations. Expansion of the registry
remains frozen pending evidence of incremental benefit.

## Integration

A requesting workflow owns selection, execution and completion. It can
use `candidate`, `preserve-incumbent`, `unresolved` or `obstructed` results
inline. Architectonic's read-only nomination contract is unchanged.
[Consequential comparison](references/consequential-boundary.md) applies
before recommending or making a material choice. [Reclassification](reclassification.md)
can revise a decision without changing its route.

The [decision contract](references/decision-contract.json) keeps its five
triggers, four routes and eleven clause IDs. New decisions use the new
fingerprint. Keep historical attribution, the [standalone plan](templates/universalist-plan.md)
and [Ledger receipt rules](references/durable-decision.md). Only decisions
requiring independent durable addressing use those artifacts.

## Evidence

The [evaluation guide](references/efficacy-evaluation.md#can-another-engineer-use-the-design)
tests discovery through an independent engineer's extension. Keep task
requirements visible and the intended discovery private. Compare actual
implementations and their behavior under a changed premise.

The corpus retains 32 routing, 86 artifact (66 general and 20 representation)
and 11 workflow cases, including the six [edits and overrides cases](references/efficacy-evaluation.md#edits-and-overrides)
from 18.6.1. These are authored expectations. Bind any replay to its actual
source revision. Structural checks and worked proofs alone establish no
gain in unprompted architectural discovery.
