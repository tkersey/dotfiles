# Counterexample Corpus

Normative when Review Fold accepts a current witness as a counterexample to an
accepted law.

## Purpose

Persist admitted counterexamples with their original authority and provenance:

```text
exact owner-issued observation
+ accepted Goal authority
+ original witness subject
-> admitted counterexample
```

The corpus is not a bug tracker, current Review Fold, family registry,
architecture store, or workflow control plane.

## Authority split

```text
Codex / host runtime / test / verifier / incident / provider
  owns what was observed and the exact source evidence

Review Fold
  owns the decision that the witness was current, entailed, and accepted
  when captured

review-fold/counterexample-corpus
  preserves that immutable semantic admission and provenance

The requesting task
  consumes the current fold and owner facts to decide any family, owner, cut,
  carrier, route, and closure within its authority; stored rows do not supply
  those decisions
```

A stored row never proves that the witness remains applicable or belongs to the
current family. Persist counterexamples; recompile their meaning.

## Effect authority

New semantic capture requires `corpus_write_authorized: true` from the enclosing
task. Omitted or false authority permits projection and adjudication, not
`ledger transact --operation capture`, provisioning, or source-memory writes.
The caller supplies false when its route does not authorize semantic capture.
This flag does not gate corpus reads or Ledger's required custody preparation,
including native maintenance transactions. Follow Ledger's read-first owner access
without requesting separate approval for needed preparation or exact restoration.
Corpus ownership cannot grant new semantic captures or unrelated effects.

With no capture authority, retain accepted witnesses in context and return empty
`captured_ids`; report non-persistence only when material to the handoff. This is
not a failed adjudication or a new workflow mode. Current claims use the available
source evidence; historical absence still needs a complete relevant horizon.

## Store and definition

```text
definition
  <review_fold_skill_root>/definitions/ledger/counterexample-corpus.json

logical slot in Ledger personal custody
  review-fold/counterexamples/events.jsonl
```

Before the first Ledger command in the enclosing workflow, load `$ledger` and
complete `$ledger ensure` with `--min-version 1.11.0` once. Bind `ledger_path`
to the absolute executable from the ready result's `path`. Use it throughout
and repeat bootstrap if the executable or environment changes.

Resolve the personal context through Ledger's canonical-custody guidance and use
its `native_args` for every corpus operation. Preserve existing repository IDs
and witness provenance when projecting or retrying an earlier submission; moving
custody does not rename a semantic scope. New independent scopes may use the
context's stable `repository_id`.

Use the `ledger_home` selected by Ledger. Start a corpus read with its owner-read
route, including analysis with false or omitted `corpus_write_authorized`:

```bash
counterexample_owner="$(realpath "${review_fold_skill_root:?Bind review_fold_skill_root to the loaded Review Fold package}")"
counterexample_definition="$counterexample_owner/definitions/ledger/counterexample-corpus.json"
counterexample_manifest="$counterexample_owner/migration.json"

"$ledger_path" context --catalog-root "$ledger_home" --workspace "<workspace-root>" \
  --read-only --definition "$counterexample_definition" \
  --owner-manifest "$counterexample_manifest"
```

Use the known `--store-id` instead when no workspace is selected. The
returned `native_args` select present, healthy custody without legacy-source
discovery. Ledger's [owner access](../../ledger/references/canonical-custody.md#owner-access)
owns the route for every other returned condition. Perform only the prescribed
maintenance and retain its result. Explicit no-maintenance constraints prevent
those effects. Analysis or a false capture flag alone does not. Preserve other
blockers while they hold. Never switch to a local store, invent empty history
or guess another selector.

Keep one catalog, workspace or verified store ID, definition and manifest
through owner access. Use Ledger’s own result for that invocation. An
unresolved selection, a conflicting identity or a missing reply leaves
maintenance unconfirmed. Preserve the actual failure and any known effects.
Only a confirmed selection supplies the store root and ID for capture.

Ledger handles waiting, preparation, recovery and archive repair. Use its
[automatic owner upgrade](../../ledger/references/automatic-migration.md#automatic-owner-upgrade)
for the indicated operation. Supply an associated workspace when required.
A `PreparationRequiresQuiescence` refusal requires actual writer quiescence
before `--confirm-no-legacy-writers`. Use `--reconcile-owner` for claims
requiring checked source coverage. The check covers the observed family only.

## Project before folding

Project the repository basis before current classification. A selected store is
the custody of one repository, but its records keep the scope labels they were
captured under: older stores carry historical names or URL spellings next to the
context's stable `repository_id`. Read the whole corpus with `custody-basis`,
which needs no scope:

```bash
"$ledger_path" project \
  --definition "$counterexample_definition" \
  --projection custody-basis \
  --store-root "<context.store_root>" --store-id "<context.store_id>" \
  --format json
```

`basis` filters to one exact `repository_id`, so it returns only that label's
rows; use it only for a deliberately scoped question.

Retain the native result and selected context; pass its rows as
`relevant_prior_owner_evidence`. A supplied projection may be reused when its
selector, semantic repository scope, definition, and source state remain
applicable. Empty `basis` rows for one scope do not establish an empty corpus.
If projection cannot run, retain the actual failed operation or explicit access
constraint in the existing missing-source fields. Merely declaring history
incomplete does not substitute for this outcome. Re-check every row against the
current Goal, exact head, validity horizon, and source evidence.
Absence from an incomplete horizon never proves `first-observed`, disjointness,
or family elimination.

An absent slot in an otherwise valid selected store is not proof that no historical
counterexamples exist. An invalid store or unresolved binding blocks claims
that depend on complete historical evidence. Use `bind-existing` or
`rebind-existing` only when the definition-bound doctor prescribes that exact
operation after validating the complete store.

Use `custody-law-history` for a focused exact-law projection across every scope
label in the store, `law-history` for one exact scope, and `record` for one known
`CEX-*` identity. Follow references, obligations and distinguishing traces
across names in `custody-basis`. Exact-law filters alone can miss a renamed law.

## Capture after folding

Apply [Counterexample admission](../SKILL.md#counterexample-admission) before
capture. A structured finding or prior admission is not validation of its content.
Use `authority_basis_refs` for the accepted requirement and `source_refs` and
`evidence_refs` for recoverable evidence on the original subject. Keep attribution,
the allegation and proposed fix out of `observed_fact`. State only the established
consequence. In `input_state_or_trace` preserve the shortest complete distinguishing
trace, including necessary preconditions and ordering. For long evidence cite an
exact retrievable case or range. A clipped prefix or a temporary path alone loses
the distinction. Name the material difference or shared origin in
`independence_basis`. Another reviewer alone adds provenance.
Do not persist rejected or unresolved claims as counterexamples, or add current
adjudication state to the immutable schema.

For a new current witness, enclosing write authority permits one record for each
independent witness satisfying all of the following. Completing a missed original
submission follows [delayed capture](#delayed-capture) instead of changing its
current applicability to satisfy this list.

```text
corpus_write_authorized = true
current applicability = still-present | transformed-applicable
law authority = entailed
disposition = accepted
Counterexample admission established validity and current Goal relevance
owner-issued evidence and original subject are exact
```

Before the first authorized append use Ledger’s `context --ensure-owner`
with that selection, definition and owner manifest, even after a successful
read. Retain the resulting `native_args` and project the full corpus. A
healthy managed owner may report `source_coverage: not_checked`. This permits
an independently justified capture and establishes no first occurrence.

### Resolve identity before append

For each admitted law and observation use the original repository scope, Goal
digest, law reference, subject repository, artifact state ID, schema or
environment, input or trace, and observed fact. Keep the original wording for
the same fact and law. A material change in trace can distinguish witnesses
with identical outcomes. Several laws proved by one run keep separate judgments
and the shared source.

Validate the original submission and save the full successful `custody-basis`
result for that selector. Bind the decision to the exact input bytes, selected
store root and ID, definition digest and snapshot. Use immutable inputs or
verify their digests before use. Discard the decision if any binding changes.

```bash
"$ledger_path" validate --definition "$counterexample_definition" \
  --input "submission=$submission" --format json
```

Only an empty full projection needs a health check. The digest of empty
bytes alone cannot distinguish a missing slot from a present empty log.
Save the healthy result for the same selector and definition in `slot_health`.
For a nonempty projection, set `slot_health=/dev/null` and skip this command.

```bash
"$ledger_path" doctor --definition "$counterexample_definition" \
  --store-root "$store_root" --store-id "$store_id" --format json >"$slot_health"
```

Run the [read-only lookup](../scripts/match-witness.jq) after the checks succeed.

```bash
cat "$submission" "$custody_basis" "$slot_health" |
  jaq -es -f "$counterexample_owner/scripts/match-witness.jq"
```

Keep the returned `expected_revision` with the decision. It describes the
judged state and grants no write authority.

- Preserve all matching `existing_ids`, including legacy duplicates. Keep the
  references together without appending, rewriting, or counting additional
  independent witnesses. Verify any disputed match against the originals.
- Empty results still require comparison with linked and differently worded
  evidence. Reuse the original ID when the same witness is established across
  aliases or paraphrases. Hold the dependent capture on unresolved identity,
  lookup failure or uncertain prior effect. Only append an established new
  witness under the existing authority rules.

The v2 fingerprint frames each identity field as a canonical JSON string in
fixed order. The display label, field order and attribution cannot change it.
Older IDs depended on submitted object order, which stored rows need not
retain. Never recompute those IDs. Direct `transact` alone cannot recognize
old encodings or paraphrases.

### Conditional append

Submit an authorized, independent new witness once, using the exact bytes
and selector retained above. The expectation is `absent` for a missing slot
or the revision of the log you judged.

```bash
"$ledger_path" transact --definition "$counterexample_definition" \
  --store-root "$store_root" --store-id "$store_id" --operation capture \
  --param "expected_revision=$expected_revision" \
  --input submission=- --format json <"$submission"
```

Ledger checks the expectation after recovery and protects the slot and
binding through publication. An import through a second catalog selecting
the same store can invalidate the decision. Never attach a fresh revision
to the old judgment.

- On `RevisionMismatch`, the proposed append was refused. Recovery may still
  have published an earlier write. On conflict or contention, follow owner
  access and reconsider the witness against a fresh full projection. Reuse
  any matching IDs before considering a new append.
- A proven failure to launch means that command made no change. Keep any
  earlier maintenance result separate. A lost or ambiguous reply after launch
  leaves the effect uncertain. Resolve it through owner access and projection
  before another attempt. Never infer success or absence from silence.
- Confirm the ID from the native result or a fresh projection. An idempotent
  result may omit generated outputs. Count only confirmed new admissions in
  `captured_ids`. Keep the original source even when later reports clarify it.

Store bounded summaries and exact references. Exclude transcripts, logs,
credentials, secrets and speculative architecture.

## Delayed capture

With enclosing capture authority, complete a previously missed or interrupted submission
only after re-establishing that its original evidence and accepted Goal supported
admission against its original witness subject. Retain the original semantic
repository scope, law, observed fact, and provenance; inspect a known record or
prior result and refresh the full basis before any retry. Resolve the original
effect first. Never retry merely to discover whether it occurred. A retry
appends only through the [conditional append](#conditional-append). Native
`captured_at` records the actual append time.

A defect fixed since that admission may now be `already-excluded`; do not relabel
it as currently applicable or discard its admitted historical witness for that
reason. Current repair pressure still requires current applicability. This route
completes an evidenced original admission, not bulk import or acceptance of an
old report on its own authority. Missing or refuted original premises block capture.

## Durable fields

A record preserves only:

```text
repository identity
Goal digest under which the law was accepted
law and law provenance
authority basis references
source owner references
original witness subject
observed fact and detection boundary
evidence references
independence basis
capture identity and timestamp
```

Do not persist as authority:

```text
current applicability
observational class
causal generator
family membership
recurrence status
canonical owner
earliest enforceable cut
admitted carrier
mutation route
review credit
closure status
suggested repair
```

Those are current projections.

## Handoff

Return the current fold plus:

```yaml
counterexample_corpus:
  projected_ids: []
  captured_ids: []
  evidence_horizon_complete_for_claims: true | false
  missing_or_blocked_sources: []
```

Distinguish disabled capture, existing IDs, confirmed append, a blocked
submission, failure and uncertain outcome per witness. Only confirmed new captures belong
in `captured_ids`. Across interruptions preserve the exact evidence, original
admission and recoverable operation references in the caller's existing handoff
within its permissions. Report any recovery gap. Continue independent analysis.
Missing custody limits only historical claims that depend on it.

## Anti-ceremony falsifier

Narrow or delete the corpus if watched use shows that it merely copies CAS
prose, agents still reason only from the latest wave, persisted interpretation
becomes stale authority, capture bookkeeping dominates the review, or runs with
and without the corpus select materially equivalent constructions.

It earns permanence when later sessions recover prior independent witnesses,
recognize same-family recurrence, compile broader constructions sooner, and
safely retire wound-specific code while preserving why it once existed.
