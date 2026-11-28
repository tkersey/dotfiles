# Native CAT Cafe composition

CAT Cafe is an empirical investigation source, not an agent launcher. Gamelan
owns the coordination, durable claims, correlation, replay and completion
predicate. CAT Cafe owns scope binding, operation discovery, argument validation,
HTTP, measurement interpretation, and calibration. Do not invoke its higher-order
Gamelan composition guidance from inside a Gamelan operation.

The sibling skill exposes `scripts/cat_cafe.py` with `describe(operation)`,
`validate(arguments, schema)`, `Client.from_env()`, and
`execute(operation, arguments, client, authorize)`. Gamelan calls those
actual functions. It does not duplicate the operation catalog or issue its
own HTTP requests. The CAT Cafe skill also supports native ToolSource
registration for other Gamelan SDK hosts; do not start another such host
inside this local step protocol.

## Worked local example

The [calibration program](../assets/calibration.json) invokes the actual
`calibrate.binary` operation on the [synthetic cases](../assets/calibration.start.json).
Initialize it, apply the supplied start operation at revision 0, then run
`cat-cafe` at revision 1 on occurrence `1.0`. Its completion predicate means
only that the calibration operation returned an `ok` observation. It does
not establish that the evaluator is good; inspect the returned disagreements
and independently established reference judgments. No network is needed.

## Request representation

A transducer emits an ordinary record with exactly these fields:

```json
{"type":"Evidence","key":"Evidence:case-a","operation":"traces.get","arguments_json":"{\"trace_id\":\"TRACE_ID\"}"}
```

Choose a declared result route for Evidence. arguments_json is a JSON object
encoded as text so fractional CAT Cafe numbers are preserved even though
Gamelan values have no fractional numeric type. Use native CAT Cafe describe
to establish the argument contract. The runtime resolves the selected skill
directory explicitly; a program cannot choose a script path, HTTP origin,
credentials, workspace or project.

```sh
uv run --script "$skill_dir/scripts/gamelan_cli.py" cat-cafe run.sqlite \
  --revision 1 --id 1.0 --cat-cafe-dir "$cat_cafe_dir"
```

Remote operations require the explicitly selected CAT Cafe environment.
Local calibration and fingerprint operations do not. The native client is
bound before claim; the journal retains effect class and origin/workspace/project,
never the bearer credential. For paid, persistent, or ongoing effects, add
`--authorization approved.json`, where the trusted caller independently
establishes the actual grant and supplies this shape:

```json
{"operation":"jobs.submit","scope":{"origin":"https://AUTHORIZED_ORIGIN","workspace":"WORKSPACE","project":"PROJECT"},"arguments":{"body":{"trace_id":"TRACE_ID","evaluator_template_id":"TEMPLATE_ID"}}}
```

The file is a caller assertion of authority, not an authentication mechanism.
The bridge checks exact operation, scope and effective arguments in CAT Cafe's
native callback. For rules.backfill the authorized body includes dry_run:false,
as required by the native normalization. Do not manufacture grants from
program output. No implicit approval, automatic resubmission or credential
persistence. Restrict the local run and authorization file to trusted callers.

## Observations and continuations

A zero exit status from Gamelan establishes that its journal transition was
committed, not that CAT Cafe measured a property successfully. Inspect the
recorded status and completion predicate. The CLI does not emit a new effect
on replay or inspection.

A successful native invocation can report ok, partial, pending,
unverified_measurement, inconclusive, measurement_failed, failed or rejected.
These are terminal **observations of this invocation**, not evidence that the
underlying job or investigation succeeded. The kernel receives the declared
result event with outcome "observed" and a result object containing status,
envelope_json, data_projected, and, when representable, data. String data.id
and data.next_cursor are also exposed at the result top level. If any part of
data cannot fit the VM's integer-only JSON domain, data_projected is false:
the entire serialized envelope remains available. Do not substitute a
rounded score, empty object or fabricated judgment.

Branch on the native status and coverage. For a pending job, emit a subsequent
jobs.get request using the recorded job ID when polling is authorized and
appropriate. Do not treat submission as completion. For partial pages retain
the cursor, coverage and prior data. For a measurement, independently establish
what its scores mean. The script does not poll autonomously.

effect_unknown leaves the occurrence claimed and retains the envelope in
its observations. The command never reissues claimed work. Reconcile
against CAT Cafe's durable records before any authorized new attempt.
A response with an unexpected operation, scope, or status is not a valid
observation. The bridge records uncertainty instead.

If recording an actual response fails, the script returns
observation_not_committed with the exact observation operation. Save it
privately and apply it with the latest revision after reconciling; never
repeat the external operation to obtain another response. A crash before
response recording can still leave an ambiguous claim; the skill does not
claim exactly-once execution.

For simulation or a separately established observation, use the ordinary
apply protocol with these operations (local example):

```json
{"op":"claim","id":"1.0","binding":{"effect":"local","scope":null}}
```

```json
{"op":"cat-observe","id":"1.0","receipt":"simulation-only","envelope_json":"{\"operation\":\"calibrate.binary\",\"status\":\"ok\",\"data\":{\"counts\":{\"false_pass\":0}}}"}
```

A remote claim binds the actual scope and effect class. A remote observation
must carry the matching workspace/project in its envelope. Reconciliation
may use a later read operation as evidence, but must submit an observation
about the original operation, with its disposition and provenance explicitly
established; do not relabel a later measurement as an original response.
Generic resolve cannot resolve a CAT Cafe claim. Receipts are caller-attested
evidence; the script does not authenticate server responses supplied manually.
