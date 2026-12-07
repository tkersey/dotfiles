# Canonical Store

## Canonical Store

Before the first native command, load `$ledger` and complete `$ledger ensure`
with `--min-version 1.8.0` for canonical owner access and `ledger-artifact-abi/v1`.
The Ledger skill owns physical location, the personal catalog, initialization,
and legacy import. Do not derive a store from the current checkout or duplicate
its lookup/migration policy here.

Set the definition independently of the target workspace, binding
`learnings_skill_root` to the loaded Learnings package directory supplied by
the executing harness (do not infer it from `CODEX_HOME` or a fixed `.codex` or
`.agents` directory):

```bash
learnings_definition="$(realpath "${learnings_skill_root:?Bind learnings_skill_root to the loaded Learnings package}/definitions/ledger/learnings-protocol.json")"
```

Follow `$ledger`'s [owner access](../ledger/references/canonical-custody.md#owner-access):
read healthy present custody first, select preparation or restoration only for
its exact typed condition, and use `--ensure-owner` before the first semantic
write. Healthy managed history needs no sibling scan. Reuse the returned context
and its coverage qualification; an independent new lesson needs its own evidence,
while a supersession or absence claim needing unknown history requires Ledger's
explicit reconciliation route. Explicit
file/custody restrictions prevent maintenance, not healthy reads; preparation
grants no new learning capture or memory admission authority.

Select the intended store through `$ledger`: `--store-id` works without Git;
`--workspace` may resolve a cataloged workspace alias. Retain `store_root`, `store_id`,
and `repository_id`; `workspace_root` is optional provenance. All canonical operations
use `--store-root "<context.store_root>" --store-id "<context.store_id>"`.
Never use legacy `--repo` as a fallback after context failure.

Use `ledger transact --operation capture` for writes; use definition-bound
`record`, `recent`, `recall`, `search`, `reconciliation-index`, and `memory-note`
projections for reads. The definition's `events` logical slot is canonical;
`lrn-*` returned by Ledger is the canonical record identity.

Retired-source recovery uses the explicit [historical import](retired-import.md)
maintenance route. It preserves original identities and record fields through
`import-record`; ordinary new writes continue to use `capture`.

Historical recovery completeness does not gate access to an existing valid
store. Leave custody failures and repairs to `$ledger`; do not change selectors,
bind each new worktree, or hand-edit source records.

Rows preserve `id`, `captured_at`, `status`, `learning`, `evidence`, `application`,
`source`, `fingerprint`, `context`, `tags`, `related_ids`, and `supersedes_id`.
For new captures, `context.repo` uses the resolved stable `repository_id`;
`context.branch`, paths, and evidence describe the actual workspace/artifact.
Old provenance is historical evidence and is not rewritten during adoption.

Standalone recall, browse, and source-local capture remain Learnings operations.
No aggregate coordinator or sibling fan-out is required. When evidence changes a
reusable decision, evaluate the capture gate and retain the source-owned
disposition. A no-op does not require initialization.
