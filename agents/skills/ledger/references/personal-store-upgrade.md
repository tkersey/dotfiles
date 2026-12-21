# Upgrade existing Ledger installations

This upgrade retains existing identities and immutable evidence. It changes how
installed callers select custody. Use one coordinated cutover. Installing the
runtime alone does not import old history.

- [Release and writer cutover](#release-and-writer-cutover)
- [Adopt managed histories](#adopt-already-managed-histories-before-initializing-anything)
- [Import unmanaged history](#import-unmanaged-surviving-history-only-when-needed)
- [Preserve historical meaning](#preserve-historical-meaning-across-the-cutover)
- [Rollback](#rollback-without-abandoning-new-history)

| Existing state | Upgrade route | What is retained |
|---|---|---|
| Managed root with a Git `ledger-store.json` registration | First-use ensure automatically imports that registration into the personal catalog | Exact root, store ID, native custody, and old registration |
| Managed root whose Git registration is gone | Register its actual root and marker's existing ID | The same identity and native bytes; no replacement store |
| Unmanaged `.ledger` or recognized retired Learnings files in live worktrees | Explicit owner-aware migration of the Git family | Source copies, bounded archive, original supported records and IDs |
| Surviving unmanaged directory after Git metadata was removed | Explicit migration selecting that directory | The same preservation guarantees for that selected source; no claim about other lost copies |

## Release and writer cutover

Before activating the new definitions, install Ledger **1.8.0 or later within
major version 1** with `ledger-artifact-abi/v1`. Merging the native PR alone
does not update the installed executable or Homebrew formula. Verify the
selected executable with the updated Ledger skill.

```bash
"$ledger_skill_root/scripts/ensure-ledger" --min-version 1.8.0
```

Add `--install` when provisioning is authorized. The command must
recheck the installed version after upgrading. Run `ledger definition check`
with each selected owner definition before using the changed definitions; a
healthy `doctor` alone does not establish projection compatibility. Ledger 1.4
cannot compile the new Negative definition, including its older projections.

Finish or stop affected old sessions, background jobs, and legacy native
writers before any cold migration. Keep old unmanaged `--repo` writers stopped
afterward: they can still append to their retained local history, which would
diverge from managed custody. A catalog or migration lock cannot fence them.
Start fresh sessions with the updated skills and explicit personal selectors.
For registration-only adoption, native custody does not move, but every caller
still needs to select the preserved identity through the updated resolver.

Before moving evidence, take a coherent backup of the selected personal catalog
and every referenced full native root.
Include custom roots outside the default home and native binding, definition,
revision, and transaction resources. A JSONL export is not a custody backup.

## Adopt already-managed histories before initializing anything

Select the Ledger home using the [skill's location policy](../SKILL.md#storage-context-ownership):
nonempty absolute `LEDGER_HOME`, otherwise `$HOME/.agents/ledger`. Changing that
home selects another catalog; it does not move existing histories. To keep using
a catalog at the former default, set `LEDGER_HOME` to its exact existing absolute path.
`--list-stores` reports cataloged identities and retained pending registrations
separately. An empty result is not evidence that pre-upgrade histories are absent.
Keep a pending ID/root and the original preparation error. A materialized pending
owner may be readable with `cataloged: false`; that does not complete publication
or authorize capture. Follow [pending context](storage-context.md#normal-selection)
instead of deleting or reinitializing its target.

Inspect retained Git registrations and known roots first. Older default roots
remain under `<ledger-home>/repos/<store-id>/.ledger-root.json`; custom roots
remain wherever their registration points. Match the marker's original ID and
the actual `.ledger` directory. Do not automatically select `.migrating-*`,
`.initializing-*`, or an orphan from an interrupted publication. These require
inspection of their provenance and completion state.

When a registration survives, the ordinary ensure path adopts it automatically:

```bash
ledger context --catalog-root "$ledger_home" --workspace "<workspace-path>" --ensure
```

This performs registration-only adoption, not cold migration. It needs no writer
quiescence because native custody stays in place. An explicit user prohibition
on file/custody maintenance or enforced non-writable access uses
`ledger context` and cannot perform this catalog update. Ordinary analysis
still follows Ledger's read-first owner-access policy, including required
preparation or exact restoration. The explicit
`ledger context --import-registration ... --workspace ...` maintenance route remains
available for a specifically selected registration.

When only the managed root survives:

```bash
ledger context --catalog-root "$ledger_home" \
  --register-root "<exact-existing-root>" --store-id "<existing-marker-store-id>"
```

Register each independent root separately. Neither route needs sibling worktree
coverage, rewrites records, rebinds native custody, or requires a migration
receipt. Repeated identical adoption leaves catalog content unchanged. Do not
run `--initialize` or re-import source rows to replace an already-managed store.

After adoption, `--store-id` works with no checkout. An optional explicit
`--attach-workspace` associates a new workspace with the known store. Retain the
returned `native_args` for every owner operation. Read a known full record and
its owner projection to verify the selected identity and history.

## Import unmanaged surviving history only when needed

Inspect the supported source first:

```bash
ledger context --catalog-root "$ledger_home" \
  --migrate --workspace "<legacy-workspace-or-surviving-directory>" \
  --owner-manifest "<installed-owner>/migration.json"
```

For a verified Git worktree, migration inventories the complete known family.
Unavailable worktrees and divergent histories remain explicit blockers. If Git
metadata is entirely gone, the explicitly selected existing directory is one
source. Broken Git metadata does not silently reduce a family to one directory.
The plain source receives no migration lock or Git metadata; custody controls
are in the personal home. Source selection and bytes are rechecked before
catalog publication.
Native migration preserves the pending identity and revalidates catalog
associations before registration. A conflicting attachment is an explicit
reconciliation failure. Catalog coordination does not fence legacy writers.

After actual writer quiescence and authorized migration, repeat the command with
`--apply --confirm-no-writers`. Supported current Ledger histories and the
Learnings owner's two recognized retired paths use the same archive, native
validation, ID preservation, and retry procedure. Unknown artifacts are
preserved as evidence without being declared semantically imported. See
[historical migration](automatic-migration.md) for bounds, divergence, interrupted
publication, and native recovery. Do not create a new Git repository merely to
make an old directory eligible for recovery.

## Preserve historical meaning across the cutover

Old Learnings IDs, fingerprints, claims, applicability, and full-record exports
remain readable and searchable. The new capture fingerprint includes scope and
application, so deduplication is not automatic across the old and new fingerprint
domains. Before recapturing an old claim or retrying an uncertain old capture,
use recall and compare its complete claim, application, and scope. Preserve old
hashes and use a supported correction/supersession when the meaning changes.

New Negative capture requires a stable `capture_key`. An old unkeyed call fails
without appending under the new definition. A fresh key does not identify a
possibly successful pre-upgrade operation: inspect its prior receipt or known
canonical record before attempting it again. Within the new protocol, retries
retain the same key, packet, selector, and definition closure.

Verify stored IDs, bytes, and known source records from the selected root.
Bare IDs and similar text never join histories across stores.

## Rollback without abandoning new history

Prefer keeping the new custody resolver and native executable when reverting
policy. Continue using the same catalog, roots, and IDs.

A source-only rollback to the old Git-dependent resolver cannot discover roots
created only in the catalog. It can treat them as unregistered and create a
second identity if initialized. Existing imported Git registrations were
preserved, but that does not make every older caller catalog-aware. Do not use
old initialization as a rollback procedure.

The tested Ledger binary rollback pairs the previous **1.4 runtime and previous
definitions**. That pair reads old and new appended event shapes; the 1.4 runtime
with the new Negative definition fails. This does not qualify arbitrary older
versions or automatic cross-version deduplication. Keep the personal resolver
and stop newer writers if using that pair for an explicit fallback.

Never blindly remove locks or restore an old snapshot over post-upgrade
captures. Preserve and reconcile all later evidence first.
