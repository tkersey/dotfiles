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
validate. The skill uses the same fold path for every admitted event and all
replay, rather than the SDK's separate legacy resume path. It rejects a
transition if emitted request identities and kernel pending keys disagree.
It does not rely on the high-level Agent's persistence, native async
continuations, or fail-open check machinery.

## Commands

All output is JSON. Nonzero exit means the requested operation was not
established. A mutation uses a compare-and-commit revision in an SQLite
transaction. A successful apply appends a journal record; inspection replays
all records and checks recorded successor digests. There is no cached
authoritative projection. Program and SDK version are fixed for a run.
Retain the database and its rollback journal if one is present; use SQLite's
backup facilities rather than copying a live file. Do not edit journal rows.
The database is not tamper-proof or a security sandbox.

```sh
uv run --script scripts/gamelan_cli.py init run.sqlite program.json
uv run --script scripts/gamelan_cli.py apply run.sqlite --revision 0 start.json
uv run --script scripts/gamelan_cli.py inspect run.sqlite
```

Every run has a random `run` identity, fixed at init and shown in the view.
It distinguishes runs of the same program, e.g. in effect authorizations.

Start operation:
```json
{"op":"event","tag":"Start","data":{}}
```

Each returned ready item has a run-local occurrence ID (revision.index),
the declared result tag, and the exact request. Claim one before contacting
Cat Cafe:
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
{"op":"resolve","id":"1.0","outcome":"succeeded","result":{"finding":"..."},"receipt":"native execution reference"}
```

Outcomes: succeeded, failed, cancelled, denied. The result may be any supported
Gamelan value; the receipt is a nonempty caller-attested native reference or
evidence of the disposition. Neither is verified by the script. Do not invent
a receipt. An unknown external outcome is not a terminal result; keep the
claim and reconcile. No retry, takeover, or automatic external effects.

If reconciliation cannot establish the outcome, abandon the occurrence:
```json
{"op":"abandon","id":"1.0","reason":"no durable record of the attempt","receipt":"evidence reference"}
```
The program receives outcome `unresolved` with result `{"reason", "observations"}`
(any retained ambiguous observations). It is a terminal disposition that
asserts nothing about the external effect; branch on it explicitly.

The script binds the result tag and kernel key from the claimed request,
not from the supplied result, and delivers an event with exactly key, outcome,
result, receipt. External stimuli cannot use result tags or key. A stimulus
is admitted only when there is no outstanding work and the run is not complete.
After any successful apply, inspect the resulting view: ready, claimed, and
completed are distinct. Multiple claims may coexist, and their results may
arrive in either order. The run is complete only if the completion slot is true
and ready and claimed are empty.

The requests emitted by one transition are admitted together or not at all.
If the program cannot react to a result (it emits an invalid request or fails
to evaluate), the result is still journaled and the run becomes `faulted`:
the view's `fault` names the revision, occurrence and error, and that
completed entry has `folded: false`. A faulted run rejects stimuli and claims,
but still records results and abandonment for work already claimed (also with
`folded: false`), so no external evidence is lost. Correct the program and
start a new run.

CAT Cafe requests use a bound claim and cat-observe instead of ordinary
resolve. See [CAT Cafe integration](cat-cafe.md) for the exact contract.
An observed pending job is not a completed measurement.

For offline simulation, trace.json is an array of these same operations, with
synthetic receipts explicitly confined to simulation. verify checks the final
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
