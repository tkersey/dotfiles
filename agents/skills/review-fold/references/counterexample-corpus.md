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
complete `$ledger ensure` with `--min-version 1.8.0` once. Bind `ledger_path`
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

Run every Review Fold operation that can publish history through
[review_fold_custody](#coordinated-custody), including preparation for a read.
Keep the same catalog, definition, manifest and selected `workspace` (empty
for ID access). Bind `workspace` to the workspace root itself. A reply
that names any other directory stays unconfirmed, so a subdirectory cannot
stand in for its root. Set `store_root` and `store_id` from the verified selector
even when the slot is absent. Leave unavailable fields empty on first
preparation. Keep any selected ID. Give each invocation a fresh `settlement`
path for the native context result.

Under the locks the helper confirms the selection with a
[plain catalog lookup](../../ledger/references/storage-context.md#normal-selection).
It uses the requested workspace even for a known store, or the requested ID
for direct access. This checks identity alone. A pending registration can
support a read before publication. It cannot confirm preparation for capture.

- Use `review_fold_custody --ensure-owner` for `OwnerPreparationRequired`,
  `TransactionRecoveryRequired`, `EventStoreBusy` or `LockBusy`.
  On confirmation project directly with the returned `native_args`.
  Skip a second owner check because the slot may still be absent.
  If Ledger requires the associated workspace, retain the ID and use that workspace.
- For `StoreBindingWithoutSlot` follow Ledger's registration rules and use
  `review_fold_custody --repair-archive` by verified ID. Only
  `ArchiveRepairRequiresArchiveEvidence` with a selected workspace permits the
  live-source fallback through `review_fold_custody --ensure-owner` with that
  workspace and ID. Retry the owner read after restoration.
- Use `review_fold_custody --reconcile-owner` with the verified ID and workspace
  when a claim requires Ledger's stronger source coverage. Reconciliation requires
  `source_coverage: checked` for the observed source family. That snapshot alone
  cannot establish complete history.

For existing history without qualified coordination, keep
`PreparationRequiresQuiescence` blocked until you establish
[actual writer quiescence](../../ledger/references/automatic-migration.md#automatic-owner-upgrade).
A missing sidecar, a failure or a process listing cannot establish it.
Only then use `review_fold_custody --ensure-owner --confirm-no-legacy-writers`
or `review_fold_custody --reconcile-owner --confirm-no-legacy-writers`.
This explicit assertion applies only to that context operation and grants
no capture authority.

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

Before judging the first append, run `review_fold_custody --ensure-owner`
with the same selection, definition and manifest. Healthy managed custody needs no
sibling scan. Its `source_coverage: not_checked` does not prove first occurrence,
complete recurrence history, or legacy writer cutover. An admitted independent
witness may still be captured under its original identity and authority. Use
`review_fold_custody --reconcile-owner` when a historical claim needs it.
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
"$ledger_path" validate --definition "$counterexample_definition" \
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

For every authorized append, including retries, bind `store_root` and
`store_id` from the prepared selector. With a fresh `settlement` path run
`review_fold_custody capture "$submission" "$custody_basis" "$judged"`.
It settles interrupted writes with `--ensure-owner` and checks the full
definition, revision and rows again before submitting the judged bytes.

### Coordinated custody

A read can import a matching history from another workspace between that
comparison and capture. Use one lock interval for each publishing operation.
Known stores take exclusive locks on their physical roots. First preparation
can discover or create its root during the native call. Two catalogs can
select the same store, so even an unresolved selection must exclude capture
through another catalog.

On one host, use the filesystem root directory (`/`) as a common advisory
lock. Take it shared for a known physical root and exclusive while the target
is unresolved. The lock applies only to the directory itself. Distinct known
roots can proceed together. Native writers inherit the locks through exit.
Never nest calls or choose a different lock when one is unavailable.

Custody preparation grants no provisioning. Both launches forbid interpreter
downloads. The first only checks that uv can start its interpreter. A failure
there proves that no helper code ran.

```bash
review_fold_custody() {
if ! uv run --no-project --no-python-downloads python -I -c pass; then
  echo "no capture started. maintenance did not start. uv or its interpreter is unavailable" >&2
  return 66
fi
uv run --no-project --no-python-downloads python -I - "$ledger_path" "$PATH" "$ledger_home" "${workspace-}" \
  "$counterexample_definition" "$counterexample_manifest" "${store_root-}" "${store_id-}" \
  "$settlement" "$@" <<'PY'
import fcntl, hashlib, json, os, subprocess, sys

(ledger, path, home, workspace, definition, manifest, root, store,
 settlement, *args) = sys.argv[1:]
os.environ["PATH"] = path

def stop(status, reason):
    print("no capture started. " + reason, file=sys.stderr)
    sys.exit(status)

if not args or (args[0] == "capture" and len(args) != 4):
    stop(64, "check the operation and arguments")
action = args.pop(0)
capture = action == "capture"
if capture:
    submission, basis, judged = args
    action, args = "--ensure-owner", []
if (not os.path.isabs(ledger)
        or action not in ("--ensure-owner", "--repair-archive", "--reconcile-owner")
        or (args and (action not in ("--ensure-owner", "--reconcile-owner")
                      or args != ["--confirm-no-legacy-writers"]))
        or not (workspace or store) or (root and not store)
        or ((capture or action != "--ensure-owner") and not root)):
    stop(64, "check the Ledger path, operation and managed selector")
if action == "--repair-archive":
    workspace = ""
selection = ["--workspace", workspace] if workspace else ["--store-id", store]
pin = ["--store-id", store] if workspace and store else []

def lock(path, mode):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, mode | fcntl.LOCK_NB)
    except BlockingIOError:
        stop(75, "custody busy at " + path)
    return fd

gate = "/"
try:
    if root and (capture or os.path.isdir(root)) and not os.path.samefile(root, gate):
        locks = (lock(gate, fcntl.LOCK_SH), lock(root, fcntl.LOCK_EX))
    else:
        locks = (lock(gate, fcntl.LOCK_EX),)
    if capture:
        record, seen = (open(path, "rb").read() for path in (submission, basis))
        if hashlib.sha256(record + seen).hexdigest() != judged:
            stop(75, "the submission or basis differs from the judged stream")
    outcome = open(settlement, "w+b")
    maintenance = subprocess.Popen([ledger, "context", action,
        "--catalog-root", home, *selection, *pin,
        "--definition", definition, "--owner-manifest", manifest, *args],
        stdout=outcome, pass_fds=locks)
except OSError as error:
    stop(66, "maintenance did not start. " + str(error))

def unique_members(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate member in maintenance reply")
    return obj

def invalid_constant(token):
    raise ValueError("invalid JSON constant " + token)

with outcome:
    maintenance.wait()
    outcome.seek(0)
    try:
        owner = json.load(outcome, object_pairs_hook=unique_members, parse_constant=invalid_constant)
    except (ValueError, RecursionError):
        owner = None
unknown = "resolve unknown maintenance effects through owner access before retrying. See " + settlement

def matches_workspace(reply):
    bound = reply.get("workspace_root")
    if not workspace:
        return bound is None and reply.get("git_common_dir") is None
    if bound is None:
        return True
    try:
        return (isinstance(bound, str) and os.path.isabs(bound)
                and os.path.samefile(bound, workspace))
    except (OSError, ValueError):
        return False

# Evidence can be omitted or null. A supplied fact needs its type before a
# comparison, negative test, truth test or fallback reads it. Check here,
# once, each fact that this step consumes. Other members are ignored.
def text(value):
    return isinstance(value, str)

def flag(value):
    return isinstance(value, bool)

def ident(value):
    return text(value) and value.strip() != "" and "\0" not in value

def place(value):
    return ident(value) and os.path.isabs(value)

def supplied(**shape):
    return lambda value: isinstance(value, dict) and all(
        value.get(key) is None or holds(value[key]) for key, holds in shape.items())

def each(check):
    return lambda value: isinstance(value, list) and all(map(check, value))

# A nonempty argument list gives the full native selector. The context scope
# is ledger-repository:<store_id>.
def native_selector(value):
    return value == [] or (isinstance(value, list) and len(value) == 4
        and value[::2] == ["--store-root", "--store-id"]
        and place(value[1]) and ident(value[3]))

qualifier = "ledger-repository:"
def qualified(value):
    return text(value) and value.startswith(qualifier) and ident(value[len(qualifier):])

well_typed = supplied(
    schema=text, status=text, error_code=text, source_coverage=text,
    cataloged=flag, authority_granted=flag, workspace_root=text, git_common_dir=text,
    store_root=place, store_id=ident, native_args=native_selector, repository_id=qualified,
    preparation=supplied(owner=text, error_code=text, outcome=text,
                         store_root=place, store_id=ident),
    owner_health=supplied(definition_id=text, definition_digest=text, healthy=flag,
                          slots=each(supplied(name=text, logical_ref=text, revision=text))),
    source_failure=supplied(owner=text, error_code=text))

if not well_typed(owner) or not matches_workspace(owner):
    stop(70, unknown)
preparation, health, source = (owner.get(part) or {}
                               for part in ("preparation", "owner_health", "source_failure"))
for report, key in ((preparation, "owner"), (health, "definition_id"), (source, "owner")):
    if report.get(key) not in (None, "review-fold/counterexample-corpus"):
        stop(70, unknown)
target, identity = owner.get("store_root"), owner.get("store_id")
selector = ["--store-root", target, "--store-id", identity]
coverage, scope = owner.get("source_coverage"), owner.get("repository_id")

# A refusal can omit either top-level field even when it supplies a full
# native selector. A reported scope supplies its ID for comparison alone and
# never selects a store. Compare every supplied fact before routing either result.
native = owner.get("native_args")
arguments = {"store_root": native[1], "store_id": native[3]} if native else {}
scoped = {"store_id": scope[len(qualifier):]} if scope else {}
located = {}
for key, requested in (("store_root", root), ("store_id", store)):
    copies = [part[key] for part in (owner, preparation, arguments, scoped)
              if part.get(key) is not None]
    if any(copy != (requested or copies[0]) for copy in copies):
        stop(70, unknown)
    if copies:
        located[key] = copies[0]
if coverage == "checked" and not workspace:
    stop(70, unknown)

def lookup(*query):
    try:
        result = json.loads(subprocess.check_output([
            ledger, "context", "--catalog-root", home, *query]))
    except subprocess.CalledProcessError:
        return None
    except (OSError, ValueError):
        stop(70, unknown)
    if not isinstance(result, dict):
        stop(70, unknown)
    return result

def check_checkout_family(common):
    env = os.environ.copy()
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE"):
        env.pop(key, None)
    try:
        path = subprocess.check_output([
            "git", "-C", workspace, "rev-parse", "--path-format=absolute", "--git-common-dir"],
            env=env, stderr=subprocess.DEVNULL)
    except (OSError, subprocess.CalledProcessError):
        return
    actual = os.fsdecode(path.rstrip(b"\n"))
    if os.path.isabs(actual) and os.path.isdir(actual) and os.path.realpath(actual) != common:
        stop(70, unknown)

# An unregistered workspace can still name a registered store. On refusal
# alone, check that binding by ID without attributing workspace facts to it.
facts = ("repository_id", "git_common_dir")
reported = {**located, **{key: owner[key] for key in facts if owner.get(key) is not None}}
selected = lookup(*selection) if not maintenance.returncode or reported else None
if selected is not None and not matches_workspace(selected):
    stop(70, unknown)
known_id = store or located.get("store_id")
if maintenance.returncode and workspace and selected is None:
    if "git_common_dir" in reported:
        check_checkout_family(reported.pop("git_common_dir"))
    if known_id and ("store_root" in reported or "repository_id" in reported):
        selected = lookup("--store-id", known_id)
if selected is not None and any(selected.get(key) != value for key, value in reported.items()):
    stop(70, unknown)

if maintenance.returncode:
    if (maintenance.returncode > 0 and owner.get("schema") == "ledger-workspace-context-error/v1"
            and owner.get("status") == "blocked" and (owner.get("error_code") or "").strip()):
        # Before publication neither lookup resolves, yet the catalog can
        # retain the registration. List stores only to compare a reported
        # root with every entry for that exact ID. Anything missing leaves
        # the refusal as reported.
        if selected is None and known_id and "store_root" in reported:
            listing = lookup("--list-stores") or {}
            stores, pending = (listing.get(kind) if isinstance(listing.get(kind), list) else []
                               for kind in ("stores", "pending"))
            held = stores + [entry.get("registration") for entry in pending if isinstance(entry, dict)]
            if any(isinstance(entry, dict) and entry.get("store_id") == known_id
                   and entry.get("store_root") != reported["store_root"] for entry in held):
                stop(70, unknown)
        stop(69, "Ledger reported " + owner["error_code"] + ". See " + settlement)
    stop(70, unknown)

# Typed arguments equal the selector only when the reply supplies both
# top-level fields.
if (selected is None or selected.get("schema") != "ledger-workspace-context/v1"
        or selected.get("cataloged") is False or owner.get("cataloged") is not True
        or scope is None or native != selector or selected.get("native_args") != selector):
    stop(70, unknown)

# Identity alone cannot show that Ledger completed the preparation. Success
# needs one native case for the effective selection.
healthy = health.get("healthy")
cases = (
    # Checked coverage describes the selected source family. A plain
    # directory has a workspace and no Git identity.
    workspace and coverage == "checked" and owner.get("workspace_root") is not None
    and owner.get("git_common_dir") == selected.get("git_common_dir"),
    # A present healthy owner needs no source scan.
    workspace and action == "--ensure-owner" and coverage == "not_checked" and healthy is True,
    # Direct access has no source family and claims no coverage.
    not workspace and action != "--reconcile-owner" and coverage == "not_checked",
)

if (owner.get("schema") != selected["schema"]
        or any(report.get("error_code") for report in (owner, preparation, source))
        or owner.get("authority_granted") is not False or owner.get("status") == "blocked"
        or healthy is False or not any(cases)
        or preparation.get("outcome") not in (None, "covered", "prepared", "empty")):
    stop(70, unknown)

needs_presence_or_isolation = not workspace and action == "--ensure-owner" and healthy is not True
if not capture and not needs_presence_or_isolation:
    sys.exit(0)

def command(operation, *args):
    return [ledger, operation, "--definition", definition, *selector, *args, "--format", "json"]

# A row proves that the slot exists. Reuse this same projection for capture.
# An empty or unavailable projection leaves only catalog isolation as proof.
failure = None
try:
    fresh = json.loads(subprocess.check_output(command("project", "--projection", "custody-basis")))
except (OSError, ValueError, subprocess.CalledProcessError) as error:
    fresh, failure = None, error

rows = fresh.get("data") if isinstance(fresh, dict) else None
if needs_presence_or_isolation and not (isinstance(rows, list) and rows):
    catalog = lookup("--list-stores")
    entries = catalog.get("stores") if catalog else None
    if not isinstance(entries, list):
        stop(70, unknown)
    matches = [s for s in entries if isinstance(s, dict) and s.get("store_id") == identity]
    if len(matches) != 1 or matches[0].get("store_root") != target:
        stop(70, unknown)
    aliases = matches[0].get("aliases")
    if not isinstance(aliases, list) or any(
            not isinstance(a, str) or a.startswith(("workspace:", "git-common-dir:")) for a in aliases):
        stop(70, unknown)

if not capture:
    sys.exit(0)
if isinstance(failure, subprocess.CalledProcessError):
    stop(75, "fresh custody-basis failed " + failure.output.decode(errors="replace"))
if failure:
    stop(66, "maintenance succeeded. " + str(failure))

def agrees(report, **facts):
    return all(report.get(key) in (None, value) for key, value in facts.items())

try:
    reviewed = json.loads(seen)
    fields = ("projection", "definition", "store", "data")
    if (not isinstance(fresh, dict) or not isinstance(reviewed, dict)
            or any(key not in fresh for key in fields)):
        stop(75, "invalid custody basis")
    # Check the receipt against the live projection before judging staleness.
    spec, slot = fresh["definition"], fresh["store"]
    if not agrees(health, definition_id=spec.get("id"), definition_digest=spec.get("digest")):
        stop(70, unknown)
    if not all(agrees(entry, name="events", logical_ref=slot.get("logical_ref"),
                      revision=slot.get("revision")) for entry in health.get("slots") or []):
        stop(70, unknown)
    if any(fresh[key] != reviewed.get(key) for key in fields):
        stop(75, "custody or definition changed since the judged basis")
    writer = subprocess.Popen(command("transact", "--operation", "capture", "--input", "submission=-"),
                              stdin=subprocess.PIPE, pass_fds=locks)
except (OSError, ValueError) as error:
    stop(66, "maintenance succeeded. " + str(error))
writer.communicate(record)
sys.exit(writer.returncode)
PY
}
```

Keep the context reply in `settlement` apart from capture output. Even a failed
context operation may have published evidence or completed an interrupted write.
The following statuses accompanied by `no capture started` apply before capture.

- 64 indicates invalid arguments. Correct the invocation.
- 66 indicates a setup failure before maintenance or a failure after confirmed
  maintenance but before launching capture. A failed launcher check is a
  setup failure. Retain the reported stage and any settlement. Correct the
  cause within existing authority and start from owner access with fresh evidence.
- 75 indicates contention, changed inputs or stale evidence. Start again from
  the owner read and judge against a fresh projection before appending.
- 69 preserves the reported blocker for this operation alone. A refusal may
  omit identity details or precede registration. Any store it names agrees
  with the request, its own scope and any catalog binding or retained
  pending registration. It authorizes no retry or capture. Follow owner
  access for that condition and retain any partial or uncertain effects.
- 70 leaves maintenance unconfirmed. A missing, malformed or conflicting reply
  cannot authorize a retry. Neither can an unconfirmed publication, a success
  without its native success case below or a reported preparation that failed.
  Resolve the original effect through Ledger owner access and a fresh
  projection before any dependent retry. Keep it blocked while uncertain.

The helper trusts the native invocation and Ledger's identity lookup and
store listing. Success requires a published selector and its matching
`repository_id`. Identity alone cannot show that Ledger completed the
preparation. A confirmed operation also carries one native success case for
its effective selection.

- A workspace operation can report `checked` coverage of the selected source
  family. That reply names the workspace and the same Git common directory as
  the lookup. A plain directory has none. Its `checked` reply cannot confirm
  the same path once it belongs to a Git family.
- Workspace `--ensure-owner`, including the one inside capture, can instead
  report `not_checked` for a present owner whose `owner_health.healthy` is
  true. This case can omit workspace provenance. Reconciliation always needs
  the `checked` case.
- Direct ID access reports `not_checked` with no workspace or Git provenance.
  For direct `--ensure-owner`, including capture, a healthy owner suffices.
  Without positive health, a fresh `custody-basis` row proves slot presence
  without proving source coverage. Otherwise `context --list-stores` in the
  selected catalog must show the same ID and root with no `workspace:` or
  `git-common-dir:` aliases. A failed lookup or missing entry cannot establish
  isolation. Archive repair needs neither check. Capture reuses the projection.
  A failed projection leaves maintenance unconfirmed at 70 if it was needed
  to prove presence. After confirmation, projection and launch failures keep
  their own statuses.

If Ledger exits successfully but reports a nonempty `error_code`,
`preparation.error_code` or `source_failure.error_code`, keep the exact reply
and return 70 before capture. A matching `source_failure.owner` alone reports
no error. A typed refusal retains its error details and status 69. Require
valid JSON with unique member names throughout the reply. Malformed evidence
leaves either result unconfirmed at 70.

Every fact that the helper reads is optional evidence. It can be absent or
null. A supplied fact needs its type before any comparison, negative test or
fallback reads it. One check after decoding covers exactly those facts.
`source_failure`, `owner_health` and `preparation` are objects. `cataloged`,
`authority_granted` and `owner_health.healthy` are JSON booleans. A store ID
is a nonblank string without NUL, wherever the reply supplies one, and a
store root is such a string naming an absolute path. `native_args` is an
empty list or the full selector. `owner_health.slots` is a list of objects.
Every other fact read is a string. Members that the helper does not read are
ignored. A value of another type is malformed evidence, whether it would
test false or true.

An explicitly unhealthy owner confirms nothing. A reply can omit `preparation`
and any of its fields. A reported one must show an outcome that Ledger accepts
on success, namely `covered`, `prepared` or `empty`, with no error. Any
reported workspace and Git common directory must agree with the selection,
even when a new Git family uses the same checkout path and store.

Compare the store root and ID across the request, top-level reply,
`preparation`, `native_args` and catalog. A nonempty argument list must give
the full native selector. A refusal may omit either top-level field. Success
requires both fields and the matching arguments.

The context scope is `ledger-repository:<store_id>`. A reported
`repository_id` therefore supplies one more ID for the same comparison, even
when every other source omits it. Any other form of scope conflicts. An
absent scope does not. The scope never becomes a selector. Scopes inside
stored records are source provenance and take no part.

If a refused workspace has no resolved association, check any reported root
or repository scope against a known ID in the same catalog. This direct
lookup can expose conflicting custody. It cannot establish workspace
provenance or confirm success. If the refusal names a Git common directory,
compare it independently with the selected checkout's canonical common
directory. Linked worktrees share that directory. An omitted value or
unavailable Git result establishes no disagreement.

A typed refusal before publication resolves through neither lookup. The
catalog can still retain its registration. Only then, and only when the
refusal reports a root for a known ID, read `context --list-stores` in the
selected catalog. Every cataloged or pending entry for that exact ID must
hold the reported root, whether the pending state is `allocated` or
`materialized`. Entries for other IDs decide nothing. A missing listing,
catalog, entry, ID or root leaves the refusal as reported. The listing
selects nothing and shows no publication, health or coverage.

A contradiction returns 70 with the exact reply. A consistent typed refusal
keeps 69 even before registration or after a partial write. Neither status
authorizes a retry or capture. Only 69 attributes the blocker to the request.

A reply can name its owner in `preparation.owner`,
`owner_health.definition_id` or `source_failure.owner`. Each one present must
be `review-fold/counterexample-corpus`, the ID of the selected definition.
Ledger can omit all three, so their absence is no conflict. These checks
reject contradictory evidence. A substitute reply that reports nothing
different cannot be told apart.

Before capture, compare any reported definition ID and digest with the fresh
projection under the lock. Check any supplied name, logical reference and
revision for the sole `events` slot. A contradiction leaves maintenance
unconfirmed at 70. If the receipt agrees but the judged basis is stale,
return 75.

A native capture result settles that attempt. Never replay it. A typed capture
failure follows owner access and then a fresh projection. Any other exit
without a native capture result leaves the effect unknown. That includes a
launcher failure after its check. A bare status, an empty settlement or
silence cannot show that nothing ran. Resolve it through owner access and a
fresh projection before any retry.

The guarantee covers cooperating Review Fold sessions in personal custody
that share a readable, lockable filesystem root and use this step for all
maintenance and capture. An unresolved preparation can temporarily block
unrelated stores on that host. Separate filesystem namespaces and direct
Ledger operations are outside this guarantee. The locks create no files and
grant no authority. An explicit no-maintenance constraint forbids this step
and with it the append.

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
appends only through the [locked step](#coordinated-custody). Native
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
