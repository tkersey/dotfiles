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
complete `$ledger ensure` with `--min-version 1.8.0` once.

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

ledger context --catalog-root "$ledger_home" --workspace "<workspace-root>" \
  --read-only --definition "$counterexample_definition" \
  --owner-manifest "$counterexample_manifest"
```

Use the known `--store-id` instead when no workspace is selected. The
returned `native_args` select present, healthy custody without legacy-source
discovery. Ledger's [owner access](../../ledger/references/canonical-custody.md#owner-access)
owns the route for every other returned condition. Where maintenance is allowed
that includes `--ensure-owner` with the same selection for preparation, native
recovery and writer waiting, and exact archive restoration for a bound store
without its slot. Perform only the route it prescribes for the returned
condition and retain its result. Explicit no-maintenance constraints prevent
those effects. Analysis or a false capture flag alone does not. A condition it
leaves blocked stays a blocker while it holds, never permission to use a local
store, invent empty history, or guess another selector.

## Project before folding

Project the repository basis before current classification. A selected store is
the custody of one repository, but its records keep the scope labels they were
captured under: older stores carry historical names or URL spellings next to the
context's stable `repository_id`. Read the whole corpus with `custody-basis`,
which needs no scope:

```bash
ledger project \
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

Before the first semantic capture, run Ledger's `--ensure-owner` with the
same selection, definition, and manifest. Healthy managed custody needs no
sibling scan. Its `source_coverage: not_checked` does not prove first occurrence,
complete recurrence history, or legacy writer cutover. An admitted independent
witness may still be captured under its original identity and authority; select
Ledger's reconciliation route when the intended historical claim needs it.
Use the returned managed selector and retain the capture outcome separately.

### Resolve identity before append

For each admitted law and observation use the original repository scope, Goal
digest, law reference, subject repository, artifact state ID, schema or
environment, input or trace, and observed fact. Keep the original wording for
the same fact and law. A material change in trace can distinguish witnesses
with identical outcomes. Several laws proved by one run keep separate judgments
and the shared source.

Before appending, validate the submission and compare it with the successful
full `custody-basis` result for that selector and definition. Use the current
revision after preparation or intervening writes. Feed both JSON values
on one stream to the [read-only lookup](../scripts/match-witness.jq). Keep
`judged`, the digest of that exact stream, with the decision. Write each file
once and never revise it afterwards.

```bash
ledger validate --definition "$counterexample_definition" \
  --input "submission=$submission" --format json &&
  judged=$(cat "$submission" "$custody_basis" | shasum -a 256 | cut -c 1-64) &&
  cat "$submission" "$custody_basis" |
  jaq -es -f "$counterexample_owner/scripts/match-witness.jq"
```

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

That comparison holds only at the projected revision. Another session can
append before this one transacts. An interrupted capture can also stay
invisible to projection until recovery completes it. Every Review Fold append
therefore uses the step below, including a first capture and any retry. It
takes an exclusive nonblocking lock on the managed store root that all
checkouts of the selection share and requires the judged stream. Under that
lock it settles custody first. It runs `--ensure-owner` with the same catalog
root, verified store ID, definition and manifest, plus the selected workspace.
Leave `workspace` empty when none is selected. It writes that result to
`settlement`, apart from the capture output, and requires success on the
judged store root and ID. Give each attempt its own `settlement` path. The
step then requires a fresh `custody-basis` with the same definition, revision
and rows. Only then does it give the judged submission bytes to the native
capture, which inherits the lock until the transaction exits. Bind
`store_root` and `store_id` from the selector that `--ensure-owner` returned.

```bash
uv run --no-project python -I - "$ledger_home" "${workspace-}" \
  "$counterexample_definition" "$counterexample_manifest" "$store_root" "$store_id" \
  "$submission" "$custody_basis" "$judged" "$settlement" <<'PY'
import fcntl, hashlib, json, os, subprocess, sys

(home, workspace, definition, manifest, root, store,
 submission, basis, judged, settlement) = sys.argv[1:]
ledger = os.environ.get("LEDGER_BIN") or "ledger"

def native(command, *args, **how):
    return subprocess.run([ledger, command,
        "--definition", definition, "--store-root", root, "--store-id", store,
        *args, "--format", "json"], **how)

def stop(status, reason):
    print("no capture started: " + reason, file=sys.stderr)
    sys.exit(status)

lock = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
try:
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
except BlockingIOError:
    stop(75, "another capture holds this store")
record, seen = (open(path, "rb").read() for path in (submission, basis))
if hashlib.sha256(record + seen).hexdigest() != judged:
    stop(75, "the submission or basis differs from the judged stream")
settled = subprocess.run([ledger, "context", "--ensure-owner",
    "--catalog-root", home, *(["--workspace", workspace] if workspace else []),
    "--store-id", store, "--definition", definition, "--owner-manifest", manifest],
    stdout=subprocess.PIPE)
with open(settlement, "wb") as outcome:
    outcome.write(settled.stdout)
try:
    owner = json.loads(settled.stdout) if settled.returncode == 0 else {}
except ValueError:
    owner = {}
if (owner.get("store_root"), owner.get("store_id")) != (root, store):
    stop(69, "settlement did not confirm the judged store, see " + settlement)
probe = native("project", "--projection", "custody-basis", capture_output=True)
if probe.returncode:
    stop(75, "fresh custody-basis failed " + probe.stdout.decode(errors="replace"))
fresh, reviewed = json.loads(probe.stdout), json.loads(seen)
if any(fresh.get(key) != reviewed.get(key)
       for key in ("projection", "definition", "store", "data")):
    stop(75, "custody or definition changed since the judged basis")
sys.exit(native("transact", "--operation", "capture", "--input", "submission=-",
                input=record, pass_fds=(lock,)).returncode)
PY
```

Exit status 75 means this step started no capture and the decision is stale.
The lock was held, or the judged files, definition or custody changed, and
stderr names which. Settlement may already have completed an interrupted
capture. That is custody maintenance recorded in `settlement`, not a capture
by this attempt. Start again from the owner read, project, and judge the
submission against the fresh basis before another attempt. A witness that is
still new then appends.

Exit status 69 means settlement did not succeed on the judged store. This step
started no capture and nothing appends. `settlement` keeps the typed failure.
Follow Ledger's
[owner access](../../ledger/references/canonical-custody.md#owner-access) for
that condition, which blocks the append while it holds. An explicit
no-maintenance constraint forbids this step and with it the append.

A native capture result settles that attempt. Never replay it. A typed capture
failure follows owner access and then a fresh projection. Any other exit
without a native capture result leaves the effect unknown. Resolve it through
owner access and a fresh projection before any retry.

The guarantee covers sessions that append only through this step on the same
physical store root. Direct `transact` still works and stays outside it. The
lock creates no file and grants no authority.

Confirm the resulting ID from native output or fresh projection. An idempotent
result can omit generated outputs. Retain the original source and record even
when later reports improve the explanation.

Store exact references and bounded summaries, not full transcripts, logs,
credentials, secrets, or speculative architecture.

## Delayed capture

With enclosing capture authority, complete a previously missed or interrupted submission
only after re-establishing that its original evidence and accepted Goal supported
admission against its original witness subject. Retain the original semantic
repository scope, law, observed fact, and provenance; inspect a known record or
prior result and refresh the full basis before any retry. Resolve the original
effect first. Never retry merely to discover whether it occurred. A retry
appends only through the [locked step](#resolve-identity-before-append). Native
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
