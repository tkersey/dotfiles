# Negative Ledger JSONL Store

## Canonical Operational Store

```text
<context.store_root>/.ledger/negative-ledger/events.jsonl
```

Use the `ledger` CLI. Do not hand-edit the store and do not treat `.ledger/learnings/events.jsonl` as the operational negative-ledger authority.

The sole structural definition is:

```text
<negative_ledger_skill_root>/definitions/ledger/negative-evidence-protocol.json
```

Resolve the intended personal store through `$ledger` first and retain
`context.store_root` and `context.store_id`. Every canonical command selects
this definition and passes the paired managed selector.
Explicit store selection needs no checkout; legacy migration is separate
maintenance. The logical JSONL path is relative to the selected personal store.

## Generic Operations and Projections

```bash
negative_ledger_definition="$(realpath "${negative_ledger_skill_root:?Bind negative_ledger_skill_root to the loaded Negative Ledger package}/definitions/ledger/negative-evidence-protocol.json")"

ledger doctor \
  --definition "$negative_ledger_definition" \
  --store-root "<context.store_root>" --store-id "<context.store_id>" \
  --format json

ledger transact \
  --definition "$negative_ledger_definition" \
  --operation bind-existing \
  --store-root "<context.store_root>" --store-id "<context.store_id>" \
  --format json

ledger transact \
  --definition "$negative_ledger_definition" \
  --operation rebind-existing \
  --store-root "<context.store_root>" --store-id "<context.store_id>" \
  --format json

ledger transact \
  --definition "$negative_ledger_definition" \
  --operation capture \
  --store-root "<context.store_root>" --store-id "<context.store_id>" \
  --param "capture_key=<stable-task-and-finding-token>" \
  --input capture=capture.json \
  --format json

ledger transact \
  --definition "$negative_ledger_definition" \
  --operation promote \
  --store-root "<context.store_root>" --store-id "<context.store_id>" \
  --input promotion=promotion.json \
  --format json

ledger transact \
  --definition "$negative_ledger_definition" \
  --operation transition \
  --store-root "<context.store_root>" --store-id "<context.store_id>" \
  --input transition=transition.json \
  --format json

ledger project \
  --definition "$negative_ledger_definition" \
  --projection current-records \
  --store-root "<context.store_root>" --store-id "<context.store_id>" \
  --format json

ledger project \
  --definition "$negative_ledger_definition" \
  --projection memory-note \
  --store-root "<context.store_root>" --store-id "<context.store_id>" \
  --param id=NEG-000001 \
  --format json
```

The doctor/bind/rebind commands above are explicit diagnostics or maintenance,
not a checklist around each operation. Preserve a capture's key and input across
transport retries; changed input under the same key must fail.

Before retrying a resembling route, discover `route-candidates` from mechanism
and component terms, assess current applicability, then use `route-gate` with the
immutable artifact identity and the established identity for the declared scope.
Exit `0` means no exact active match, `2` means an exact active/applicable
match, and `3` means the gate could not establish a valid result.

## Operational Versus Memory Authority

```text
<context.store_root>/.ledger/negative-ledger/events.jsonl
  decides current route state

extensions/negative-ledger/notes/*.md
  immutable exported snapshots admitted to Phase 2

MEMORY.md / memory_summary.md / skills/*
  compiled memory
```

A memory note must never become the blocking route gate. The ledger must remain available and applicable to the current artifact state.

## Lifecycle Events

Use append-only transitions:

```text
capture_candidate
need-evidence
unknown
active
accepted_risk
stale
reopened
superseded
```

Do not rewrite prior events.

## Proof Lines

```text
ledger-capture: neg_id=NEG-... status=active
ledger-status: neg_id=NEG-... status=stale
memory-note: id=MSN-... extension=negative-ledger kind=ledger-projection status=created
```
