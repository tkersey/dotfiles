# Synesthesia history

Synesthesia owns durable sensory semantics and canonical capture. `$ledger` owns
custody and the definition runtime. Ordinary sensory output is not persisted.

## Reuse

A request to use a phrase once can end with its application. Use the meaning
supplied for this task. When relying on an established mapping or boundary,
check its scope, engineering meaning, verification rule, and any applicable
correction, rejection, withdrawal or reopening. Verify the referent against
the current artifact separately. A familiar phrase cannot establish a fact.

Use sufficient evidence already in context. If canonical history is needed,
follow [custody and capture](#custody-and-capture) for the same selected root.
Use read-only Ledger projections. A `recall` hit locates candidates. Use
`reconciliation-index` and `record` to check relevant events and later
relationships, including changes that no longer contain the phrase. A
limited result may omit part of the chain. If identity, state or scope
remains uncertain, leave standing endorsement unresolved. An explicitly
stipulated local meaning can still be used as such. Reuse alone creates
no new event.

## Capture gate

Explicit durable authority needs no repetition. For an assertion or confirmation
based on use, require accepted operational use in at least two independent
contexts and evidence that it changed diagnosis or explanation. Assistant
novelty and a task-local compliment alone do not qualify.

To reopen a mapping or boundary, verify which rejection or withdrawal made
it inactive and require new explicit user evidence restoring it in that
scope. Repetition, a one-off request, and structural validation cannot reverse
that decision. Apply this before canonical capture. Preserve prior events.

Retain the narrowest reusable scope, source references, concrete engineering
meaning, activation/non-activation boundaries, and a verification rule. Endorsing
a correspondence does not verify its applicability to every future architecture.
Do not globalize repository vocabulary without broader authority.

Do not capture transient incidents, one-off poetry, ambient colors, ordinary
technical facts owned by `$learnings`, or failed-route exclusions owned by
`$negative-ledger`. Do not evaluate persistence merely at handoff or closeout.

When already active, an actionable non-durable mapping may be proposed with its
evidence, translation, boundaries, and missing endorsement. Such a proposal
creates no ledger row or future authority.

## Events and identities

| Event | Logical kind | Stored kind | Operation | Prior identity |
|---|---|---|---|---|
| Endorsement | `mapping-endorsement` | same | `assert` | None |
| Confirmation | `mapping-confirmation` | `mapping-endorsement` | `confirm` | Required in `related_ids` |
| Correction | `mapping-correction` | same | `supersede` | Required |
| Rejection | `mapping-rejection` | same | `reject` | Required |
| Boundary assertion/confirmation/correction/reopening | `activation-boundary` | same | `assert` / `confirm` / `supersede` / `reopen` | Required except for `assert` |
| Withdrawal | `boundary-retraction` | same | `retract` | Required |
| Mapping reopening | `mapping-endorsement` | same | `reopen` | Required |

The passive definition checks the input shape. Synesthesia decides eligibility.
Mapping assertions and confirmations accept explicit endorsement or qualifying
repeated use. Mapping corrections require explicit correction, rejections require
explicit rejection, and withdrawals require explicit correction or rejection.
Use explicit endorsement to reopen a mapping. A boundary can reopen by explicit
endorsement or correction. Never bypass an inactive history with a fresh assertion.

Use the exact `SYN-*` identity for a canonical event. Preserve any existing
`MSN-*` references as historical provenance. Never substitute one identity
for the other or invent missing relationships.

## Canonical submission

Resolve `<synesthesia-definition>` to this skill's
`definitions/ledger/synesthesia-protocol.json`. Its passive schema is authoritative;
do not duplicate validation in prose or hand-write a canonical row.

```json
{
  "logical_kind": "mapping-endorsement",
  "physical_kind": "mapping-endorsement",
  "record": {
    "operation": "assert",
    "authority": "explicit-user-endorsement",
    "summary": "Endorse long corridor as serialized-wait vocabulary.",
    "scope": {"kind": "task-family", "repo": null, "paths": []},
    "source_refs": [{
      "kind": "user-endorsement",
      "ref": "<actual source reference>",
      "summary": "User explicitly accepted the correspondence as reusable."
    }],
    "related_ids": [],
    "supersedes_id": null,
    "payload": {
      "sensory_phrase": "long corridor",
      "engineering_translation": "A chain of serialized waits.",
      "activation_boundary": "Explicit sensory explanation of evidenced serial waits.",
      "non_activation_boundary": "Do not infer measured latency from dependency depth alone.",
      "verification": "Name the waits and distinguish observed duration from topology."
    }
  }
}
```

Corrections and confirmations retain the mapping payload. Rejection uses
`sensory_phrase`, boundaries, `rejection_reason`, and `verification`; engineering
translation is optional. A pure boundary has both boundaries and `verification`.
Withdrawal has `retracted_boundary`, `reason`, and `verification`. Use real source
references in place of the example placeholder. Omit transport-only provenance
kinds `synesthesia-canonical-event` and `synesthesia-canonical-relationship`.

## Custody and capture

Load `$ledger` and complete `$ledger ensure` before the first native command.
Synesthesia uses explicitly selected **unmanaged custody**. In the commands
below, `<canonical-custody-root>` is that exact selected root. Never infer it
from the current working directory.

Use the same selection for capture, recall, doctor, and reconciliation.
Changing worktrees does not authorize a new parallel history, fallback, implicit
binding, or automatic migration. When the established custody cannot be selected,
report the continuity problem; do not initialize an empty replacement. A future
repository-family adoption must use Ledger-owned maintenance and update every
reader and writer together. This reference defines semantic scope, not physical
storage paths or a competing context resolver.

```bash
ledger doctor --definition "<synesthesia-definition>" \
  --repo "<canonical-custody-root>" --format json
ledger transact --definition "<synesthesia-definition>" \
  --operation capture --repo "<canonical-custody-root>" \
  --input submission="<file|->" --format json
```

Retain the canonical transaction result and exact returned `SYN-*` ID. Capture
once; reuse a successful identity instead of capturing again during handoff.
Existing stores require explicit, separately authorized `bind-existing` only
where appropriate under `$ledger`; normal operations never bind implicitly.
Existing immutable notes remain valid source evidence and are not imported into
or rewritten as canonical events.
