# Model and execution protocol

Source: [Gamelan](https://github.com/thisisartium/gamelan), particularly
[model overview](https://github.com/thisisartium/gamelan/blob/main/docs/model/overview.md)
and [transducer language](https://github.com/thisisartium/gamelan/blob/main/docs/design/td-language.md).
The installed skill does not need a checkout or access to these links.

A session is a deterministic fold of observations. A transducer projects state
and emits requests as data. Multiple transducers share a fold in declared
order; each owns its declared writes. Results are observations, not imperative
control flow. A source realizes an effect outside the fold. Here CAT Cafe supplies empirical domain operations and the consuming
harness realizes intelligent work. The script does not interpret prompts
or run arbitrary commands. It never grants authority.

The Python binding exposes SessionRunner.fold_event, get_state, pending and
validate. A direct Machine publishes its continuation, revision and receipt
identity together after the successor view is valid. Public records, including late evidence and affirmations, are detached
copies. The run identity is fixed. A shallow Machine copy shares the same
runner, lock and continuation. Its runner exposes read-only SDK queries about
admitted revisions. An
input rejected before a native fold can be corrected and retried. If the native
fold advanced but result conversion or validation failed, reconstruct the
Machine from its journal or the accepted input trace. The skill uses the same fold path for every admitted event and all
replay, rather than the SDK's separate legacy resume path. It rejects a
transition if emitted request identities and kernel pending keys disagree.
It does not rely on the high-level Agent's persistence, native async
continuations, or fail-open check machinery.

## Commands

All output is JSON. Nonzero exit means the requested operation was not
established. If an established operation's result cannot be written (for
example a closed pipe, even with stderr closed too), the exit status still
reflects the operation.
observation_not_committed, the only copy of its evidence, is then written to
stderr in full as UTF-8 JSON. For durable commands, inspect the run.
For validate, simulate and verify, rerun the command with writable stdout.
If an offline command failed, stderr also gives its diagnostic. A mutation uses a compare-and-commit revision in an SQLite
transaction. An event or claim admits one journal transition. A receipt is committed
independently before its candidate successor is evaluated; the journal then
refers to that receipt and records its admitted or rejected disposition.
Inspection replays only admitted transitions and recorded dispositions and
checks successor digests. There is no cached
authoritative projection. Program and SDK version are fixed for a run. The
observation contract is bound per observation instead (journal digests omit
the view's contract field): a run without CAT Cafe observations replays under
a later contract.
Retain the database and its rollback journal if one is present; use SQLite's
backup facilities rather than copying a live file. Do not edit journal rows.
The database is not tamper-proof or a security sandbox.
Every admitted JSON document must be UTF-8 Unicode text (no lone surrogates), nested at most 128 levels, with
integer literals of at most 640 digits, so replay never depends on the
interpreter, its settings or the stack (see [CAT Cafe integration](cat-cafe.md)).

```sh
uv run --script scripts/gamelan_cli.py init run.sqlite program.json
uv run --script scripts/gamelan_cli.py apply run.sqlite --revision 0 start.json
uv run --script scripts/gamelan_cli.py inspect run.sqlite
```

Every run has a random `run` identity, fixed at init and shown in the view.
It distinguishes runs of the same program, e.g. in effect authorizations and
receipts. Initialization creates and closes a private database in the same
parent directory, then links it at the requested path only if the path is
available. The run store is format 2 (SQLite `user_version`); a store in any
other format is refused, never reinterpreted (format 1 came only from
pre-release builds of this skill). Never rewrite or discard a store to make it
readable.

The view summarizes CAT Cafe observations (status, scope, ids, digests,
error and capture metadata). It avoids reprinting their full retained bodies.
Program state, request arguments, ordinary reasoning results and uncommitted
receipts can still be large; replay still decodes and evaluates retained inputs. `show` returns the full
record of one occurrence or retained receipt; `--out PATH` writes it to a new
file with owner-only permissions and refuses to overwrite:

```sh
uv run --script scripts/gamelan_cli.py show run.sqlite --id 1.0
uv run --no-project python scripts/gamelan_cli.py show run.sqlite --receipt 3 --out receipt.json
uv run --no-project python scripts/gamelan_cli.py receipts run.sqlite
```

The raw custody commands (`receipts` and `show --receipt`) require only Python
3.11+ and SQLite, not the Gamelan package, an available program, or successful
replay. The list is index metadata; the selected receipt's body is checked
against its digest before return. Raw recovery reads historical format-2 JSON,
including fractional values an earlier writer could retain before VM admission.
If this Python host cannot materialize a historical integer, the raw result
provides the exact stored JSON in `operation_json`. CAT Cafe interpretation
(`cat-cafe.observation/v22`) is derived after receipt custody, then retained
with its contract identity and digests of the envelope and request arguments in the semantic journal. It
checks every status CAT Cafe derives from a response (coverage, job progress
and measurement) against that response, and canonicalizes measurements.
Replay consumes the recorded interpretation and checks the successor digest,
without importing CAT Cafe. An unavailable or incompatible interpreter leaves
the receipt pending; resume assimilation with a matching CAT Cafe
(`--cat-cafe-dir`, or the one installed beside Gamelan), or explicitly retain
without evaluation. This does not authenticate manual observations. Replay
reports both contract versions when a run contains an earlier interpretation.
Use the matching Gamelan version for semantic replay. The raw custody commands
read format-2 receipts recorded at v21 and earlier as well as v22.
`show --id` requires semantic replay. Replay and pending-receipt admission
also verify stored receipt body digests; the store is not tamper-proof.

Start operation:
```json
{"op":"event","tag":"Start","data":{}}
```

Each returned ready item has a run-local occurrence ID (revision.index),
the declared result tag, and the exact request. Claim one before handing reasoning work to the harness (CAT Cafe has its own
bound claim):
```json
{"op":"claim","id":"1.0"}
```

Run apply with the observed revision. Only the newly claimed occurrence
should be submitted to the authorized harness, with identity scoped to this
run. A lost command response is reconciled by inspecting the journal/view.
A claimed item is never automatically ready again. Retain native execution
handles; if a handle is lost, report uncertainty.
The program may emit a new request after a terminal result; that is a new
occurrence, requiring a fresh claim and authority.

Submit the observed terminal result:
```json
{"op":"resolve","run":"RUN_ID","id":"1.0","outcome":"succeeded","result":{"finding":"..."},"receipt":"native execution reference"}
```

Outcomes: succeeded, failed, cancelled, denied. The result may be any supported
Gamelan value; the receipt is a nonempty caller-attested native reference or
evidence of the disposition. Neither is verified by the script. Do not invent
a receipt. An unknown external outcome is not a terminal result; keep the
claim and reconcile. No retry, takeover, or automatic external effects.

If reconciliation cannot establish the outcome, abandon the occurrence:
```json
{"op":"abandon","run":"RUN_ID","id":"1.0","reason":"no durable record of the attempt","receipt":"evidence reference"}
```
The program receives outcome `unresolved` with result `{"reason", "observations"}`
(any retained ambiguous observations). It is a terminal computational disposition,
not a claim about the external effect.

Ready work that will never be realized is declined instead, without a claim:
```json
{"op":"decline","run":"RUN_ID","id":"1.0","reason":"request rejected by CAT Cafe planning","receipt":"dispatch error"}
```
Use it when the request itself is invalid (CAT Cafe dispatch says so: the
rejection recurs on every attempt), when work falls outside the authorized
scope, or when the caller refuses it. The program receives outcome `declined`
with result `{"reason"}`. Nothing ran, so a declined occurrence admits no
later evidence, and claimed work cannot be declined (abandon it instead).
Like other receipts it is committed before the program reacts. Decline is
a semantic decision: it requires an undisputed, non-faulted continuation.
Both decline and abandon are staged only when no receipt awaits assimilation,
within the same write transaction. This prevents two decisions from consuming
the same predecessor. Already-claimed observations may still arrive after a
decision is staged and are retained in receipt order.

Attributable evidence arriving after a disposition is retained in the original
occurrence's late_observations without folding it again. Exact duplicate
receipt bodies are rejected at admission. A new receipt is classified by
provenance as additional, inconclusive (effect_unknown), or after_abandonment.
Neither equal data digests nor unequal captures establish semantic equivalence
or contradiction. Even receipt identity is visible to a transducer.

Every distinct late receipt concerning a folded disposition requires review.
An effect_unknown status after abandonment does not imply that the evidence
adds nothing: a new job identity or partial capture may change what is known
without determining the ultimate outcome.
The view lists disputed journal revisions in disputes and reports disputed
even while work is outstanding. Ready work becomes blocked; no new claim,
stimulus, decline or scope admission can proceed. Previously claimed work can still
deliver evidence and be folded, but no resulting request becomes actionable.
The original state and historical dispositions are retained.

If independent adjudication establishes that the entire current continuation
(including outstanding obligations and newly folded results) remains justified,
record an affirmation at the current observed journal revision:

```json
{"op":"affirm","run":"RUN_ID","late_revisions":[7,9],"reason":"established justification","receipt":"adjudication evidence reference"}
```

It must name exactly the current disputes in order, and is a trusted caller's
attestation, not a proof or new authorization. It cannot rewrite a prior result,
clear a fault, or pre-approve new evidence. If a premise or successor must
change, leave the barrier in place and construct a successor using the retained
evidence. This implementation conservatively holds the whole continuation:
it has no established fine-grained premise dependencies.

The script binds the result tag and kernel key from the claimed request,
not from the supplied result, and delivers an event with exactly key, outcome,
result, receipt. External stimuli cannot use result tags or key. A stimulus
is admitted only when there is no outstanding work and the run is not complete.
After any successful apply, inspect the resulting view: ready, claimed, and
completed are distinct. Multiple claims may coexist, and their results may
arrive in either order. The run is complete only if the completion slot is true,
ready and claimed are empty, and no late evidence awaits adjudication.

## Receipt admission and assimilation

The existence of an attributable observation does not depend on the adequacy
of the program interpreting it. All result operations name the view's run and
the immutable occurrence. Simulation uses run:null. Receipts are append-only
facts in the same SQLite store; the semantic journal references them.

A receipt is validated for attribution and committed before evaluating the
candidate successor. The candidate must satisfy the full view invariants and
serialize before the transition is admitted. A rejected candidate publishes
neither its state nor its emitted requests. The original receipt is retained,
the last admissible domain state survives, and the run faults. The rejection
is recorded as a disposition rather than rerunning the rejected candidate on
replay. Completed entries have folded:false when their result was not folded;
previously ready work is blocked, not actionable.

If execution stops after receipt admission, inspect reports observation_pending
and the unassimilated receipts (CAT Cafe envelopes as digest references; use
`show --receipt ID` for the full receipt). A failure to finish the semantic journal update
may return observation_retained. Neither case authorizes reexecution.

```sh
uv run --script scripts/gamelan_cli.py assimilate run.sqlite
uv run --script scripts/gamelan_cli.py assimilate run.sqlite --receipt-id ID --retain-reason "established resource failure"
```

The first command resumes queued receipts without sending effects. A command
that stages a receipt (or retains one) assimilates the queue only through that
receipt, reported in the transaction that journals it, so a later receipt
staged concurrently by another caller, and its failure, remain that caller's.
An earlier receipt that cannot be interpreted is named in the error. The second
records the named first pending terminal disposition without evaluating its candidate
and faults the run if it would otherwise fold. When the receipt would not fold
(late evidence or an ambiguous observation), its record carries the reason as
`retained`. A CAT Cafe status that needed interpretation is then unverified:
the observation is recorded as failed (effect_unknown for an effect, which
keeps the claim open). Use it only when evaluating the
candidate is inadmissible or demonstrably unsafe. A faulted run still admits
receipts for previously claimed work, including late evidence; it does not
admit new claims or stimuli. New work is also blocked while receipts await
assimilation. Preserve the original run and its evidence when constructing a
successor. This does not provide automatic program migration.

CAT Cafe requests use a bound claim and cat-observe instead of ordinary
resolve. See [CAT Cafe integration](cat-cafe.md) for the exact contract.
An observed pending job is not a completed measurement.

For offline simulation, trace.json is an array of these same operations, with
synthetic receipts explicitly confined to simulation (run:null). verify checks the final
view against an independently authored expected JSON document: every object
field it names must be present with a conforming value, lists must match by
length and element, and scalars must be equal and of the same type. Name what
the trace is meant to establish (status, state, outcomes) rather than digests.
A mismatch fails. Do not derive the expected result from the actual result
and claim conformance.

## Assurance boundary

The kernel is a small interpreter, not a general theorem prover. The script
checks raw transducer shape through the SDK, declared ownership, event/slot
shadowing, declared routes, emitted request structure, and the correlation
invariant on observed transitions. It rejects macros and unsupported
configuration instead of pretending to expand or authorize them. Full static
typechecking, expression totality under machine arithmetic, bounded evaluation,
and full formal refinement are not provided by this version. Only run trusted
authored programs under appropriate host resource limits. A successful test
does not prove all traces. The skill's scope excludes arbitrary external effects and policy decisions.
CAT Cafe operations are explicitly dispatched with their native authorization
contract. The consuming agent and CAT Cafe must enforce their own permissions
and constraints.

For native CAT Cafe dispatch, the claim includes the loaded interpreter source digest and the receipt contains acquired transport evidence. The interpretation decision records the interpreting implementation's source digest (and the dispatching one's, whenever the claim pinned it) and the envelope digest before successor admission. The versioned observation contract decides compatibility: an implementation satisfying the same contract can interpret a pending receipt. The digests are provenance, not a gate; a different contract version leaves the receipt pending. The independent CAT Cafe conformance corpus specifies required observable semantics; a declaration of compatibility is an implementation obligation, not a proof. The contract's version history is kept with the contract, in CAT Cafe's `references/operations.md`.
