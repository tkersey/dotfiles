# Counterexample Corpus

Normative when Review Fold recalls prior witnesses or persists an admitted
counterexample.

## Purpose and authority

Persist only durable, cross-session admitted counterexamples with their original
authority and provenance:

```text
exact owner-issued observation
+ accepted Goal authority
+ original witness subject
+ cross-session or recurrence retention value
-> admitted counterexample (CEX-*)
```

Executors, tests, verifiers, incidents, migrations, and providers own what was
observed. Review Fold owns the semantic admission decision and immutable witness
record (`review-fold/counterexample-corpus`). The requesting task owns families,
repairs, review credit, and closure; stored rows never establish current
applicability, family membership, or architecture.

`corpus_write_authorized: true` from the enclosing task is required for
`ledger transact --operation capture`. Omitted or false authority permits
bounded recall and adjudication, not capture, tool provisioning, or memory
writes. Ledger's read-first owner access handles required custody preparation
automatically without separate approval; honor explicit no-file/custody
constraints.

## Store and custody

```text
definition: <review_fold_skill_root>/definitions/ledger/counterexample-corpus.json
slot:       review-fold/counterexamples/events.jsonl (Ledger personal custody)
```

Before the first Ledger command in the enclosing workflow, load `$ledger` and
complete `$ledger ensure --min-version 1.11.0` once. Bind `ledger_path` to the
ready result's `path` and resolve personal custody through Ledger's read-first
owner route:

```bash
counterexample_owner="$(realpath "${review_fold_skill_root:?Bind review_fold_skill_root to the loaded Review Fold package}")"
counterexample_definition="$counterexample_owner/definitions/ledger/counterexample-corpus.json"
counterexample_manifest="$counterexample_owner/migration.json"

"$ledger_path" context --catalog-root "$ledger_home" --workspace "<workspace-root>" \
  --read-only --definition "$counterexample_definition" \
  --owner-manifest "$counterexample_manifest"
```

Use `--store-id` instead when no workspace is selected. Pass the returned
`native_args` (`--store-root` and `--store-id`) to every projection and
transaction. For any non-ready context outcome (such as
`OwnerPreparationRequired`, `PreparationRequiresQuiescence`, or recovery),
follow Ledger's [owner access](../../ledger/references/canonical-custody.md#owner-access)
and [automatic owner upgrade](../../ledger/references/automatic-migration.md#automatic-owner-upgrade).
Never fall back to a repo-local store, invent empty history, or guess another
selector. Use `--reconcile-owner` only when a claim requires verified legacy
source coverage.

Before the first authorized `capture`, run `context --ensure-owner` with the
same selection, definition, and manifest (even after a successful read).

## Recall before folding

Use **bounded projections by default** so recall scales with the question rather
than dumping megabytes of unrelated PR history into context:

| Need | Projection | Parameters |
|---|---|---|
| Prior witnesses under the active Goal | `goal-history` | `--param goal_digest=<sha256:...>` (optional `limit`, default 20) |
| Cross-session similarity across renamed laws or repo labels | `recall` | `--param query="<component law boundary terms>"` (optional `limit`, default 20) |
| Latest captures across the store | `recent` | optional `--param limit=20` |
| Full detail of a recalled witness | `record` | `--param id=CEX-...` |
| Exact `law_ref` history (all labels or one scope) | `custody-law-history` / `law-history` | `--param law=...` (and `repository=...`) |
| Exhaustive store scan *(opt-in only)* | `custody-basis` / `basis` | none / `--param repository=...` |

```bash
"$ledger_path" project \
  --definition "$counterexample_definition" \
  --projection recall \
  --store-root "$store_root" --store-id "$store_id" \
  --param "query=<component invariant boundary terms>" \
  --param limit=20 --format json
```

- Pass bounded rows into `relevant_prior_owner_evidence` and fetch full traces
  for candidate hits via `--projection record --param id=<CEX-...>`.
- Bounded recall can establish positive `recurring` evidence across renamed laws
  and legacy `repository_id` labels. When `records_emitted < records_scanned`,
  the unsearched remainder leaves negative absence `unknown` rather than
  `first-observed`; run `custody-basis` only when an explicit exhaustive-horizon
  audit actually requires proving `first-observed` across the whole store.
- An absent slot or missing custody is not proof of zero history; record the
  actual failed operation or access constraint in `missing_or_blocked_sources`.
  Use `bind-existing` or `rebind-existing` only when `doctor` prescribes it.

## Decision before retention

Passing [Counterexample admission](../SKILL.md#counterexample-admission) makes a
witness eligible for capture; it does **not** mandate persisting every transient
PR review finding. New capture requires **all** eligibility conditions:

```text
corpus_write_authorized = true
current applicability = still-present | transformed-applicable
law authority = entailed
disposition = accepted
Counterexample admission established validity and current Goal relevance
owner-issued evidence and original subject are exact
```

**AND** at least one durable retention criterion:

1. **Recurrence or revocation:** The witness establishes a recurring defect
   class, sibling-family escape, or post-elimination falsifier.
2. **Cross-session contract/invariant value:** The witness exposes a non-obvious
   public-contract, protocol, trust-boundary, or persistent-invariant violation
   that a future session could plausibly reintroduce or misunderstand.
3. **Explicit retention request:** The user or enclosing workflow explicitly
   requests durable corpus capture for this witness.

**Otherwise skip durable capture** (`capture_status: skipped-ephemeral`): keep
transient single-PR review comments, typos, and branch-local diff polish in the
fold output or enclosing Working Set rather than bloating permanent custody.

For captured records: use `source_refs[].kind` matching the actual owner
(`codex`, `claude`, `subagent`, `review`, `test`, `verifier`, `incident`,
`migration`, `provider`; keep `cas` only for historical CAS receipts; use
`other` only when none apply). Keep allegations, attribution, and suggested
repairs out of `observed_fact`; store the shortest complete distinguishing trace
in `input_state_or_trace` and exact recoverable references in `evidence_refs`.

### Resolve identity before append

Run the read-only lookup helper before appending. It validates `$submission`,
runs native `exact-witness-match` across all 8 identity fields (matching both v2
and legacy v1 key-order records in $O(1)$ output bytes), checks `doctor` on the
same selector **only** when `stats.records_scanned == 0` (to distinguish a
missing slot from an empty 0-byte log), and verifies the result envelope via
[match-witness.jq](../scripts/match-witness.jq):

```bash
"$counterexample_owner/scripts/resolve-witness.sh" \
  --ledger "$ledger_path" \
  --definition "$counterexample_definition" \
  --store-root "$store_root" --store-id "$store_id" \
  --submission "$submission"
```

Keep the returned `expected_revision` bound to the exact submission bytes, store
selector, and definition digest; discard it if any binding changes.

- If `existing_ids` is non-empty (including legacy v1 duplicates), reuse all
  matching IDs without appending or counting extra independent witnesses.
- If `existing_ids` is empty, still check your bounded `recall` / `goal-history`
  hits for aliases or paraphrases of the same execution and reuse the original
  ID when established. Hold capture on unresolved identity or uncertain prior
  effect.

The v2 fingerprint hashes the 8 identity fields as canonical JSON strings in
fixed order, so field order, `artifact_state_label`, and added reviewer
attribution do not mint duplicate IDs.

### Conditional append

Submit an authorized, independent new witness once using the exact bytes,
selector, and `expected_revision` (`absent` for a missing slot, or the exact log
revision judged above):

```bash
"$ledger_path" transact --definition "$counterexample_definition" \
  --store-root "$store_root" --store-id "$store_id" --operation capture \
  --param "expected_revision=$expected_revision" \
  --input submission=- --format json <"$submission"
```

Never attach a fresh revision to an old judgment. On `RevisionMismatch`,
conflict, or an ambiguous/lost reply after launch, re-run owner access and
`resolve-witness.sh` (plus bounded recall if another writer appended) before
deciding whether to append. Count only confirmed new admissions in
`captured_ids`; an idempotent reply may omit generated outputs, so confirm the
ID from the native result or `exact-witness-match`. Exclude transcripts, raw
logs, credentials, secrets, and speculative architecture.

## Delayed capture

With enclosing capture authority, complete a missed or interrupted submission
only after re-establishing that its original evidence and accepted Goal
supported admission on its original subject and earned retention. Preserve the
original repository scope, law, observed fact, and provenance; resolve any
uncertain prior effect through `resolve-witness.sh` first, and append only
through [conditional append](#conditional-append). If the defect is now
`already-excluded`, retain that current applicability without relabeling it.

## Durable fields

Persist only: `repository_id`, `goal_digest`, `law_ref`, `law_provenance`,
`authority_basis_refs`, `source_refs`, `witness_subject`, `observed_fact`,
`detection_boundary`, `evidence_refs`, `independence_basis`, and Ledger-derived
`id`, `fingerprint`, and `captured_at`.

Never persist as authority: current applicability, observational class, causal
generator, family membership, recurrence status, owner, cut, carrier, mutation
route, review credit, closure status, or suggested repair.

## Handoff

Return the fold plus:

```yaml
counterexample_corpus:
  projected_ids: []
  captured_ids: []
  evidence_horizon_complete_for_claims: true | false
  missing_or_blocked_sources: []
```

Distinguish `disabled`, `skipped-ephemeral`, `existing`, `captured`, `blocked`,
`failed`, and `uncertain` per witness. Count only confirmed new writes in
`captured_ids`.

## Anti-ceremony falsifier

Narrow or delete the corpus if watched use shows that it merely copies review
prose, agents still reason only from the latest wave, persisted interpretation
becomes stale authority, capture bookkeeping dominates the review, or runs with
and without the corpus select materially equivalent constructions.

It earns permanence when later sessions recover prior independent witnesses,
recognize same-family recurrence, compile broader constructions sooner, and
safely retire wound-specific code while preserving why it once existed.
