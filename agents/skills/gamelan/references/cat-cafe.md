# Native CAT Cafe composition

CAT Cafe is an empirical investigation source, not an agent launcher. Gamelan
owns the coordination, durable claims, correlation, replay and completion
predicate. CAT Cafe owns scope binding, operation discovery, argument validation,
HTTP, measurement interpretation, and calibration. Do not invoke its higher-order
Gamelan composition guidance from inside a Gamelan operation.

The sibling skill exposes `scripts/cat_cafe.py` with `describe(operation)`,
`Client.from_env()`, and `execute(operation, arguments, client, authorize)`,
which is `plan` (local validation, including body encoding and byte budget),
`authorized` (returning an immutable admitted snapshot) and `send` (I/O).
Gamelan plans and authorizes before claiming, then sends that admitted
snapshot. Host, transport and remaining request-construction failures are
still possible after claim. It does not duplicate the operation catalog or issue its own HTTP
requests.

## Worked local example

The [calibration program](../assets/calibration.json) invokes the actual
`calibrate.binary` operation on the [synthetic cases](../assets/calibration.start.json).
Initialize it, apply the supplied start operation at revision 0, then run
`cat-cafe` at revision 1 on occurrence `1.0`. Its completion predicate means
only that the calibration operation returned an `ok` observation. It does
not establish that the evaluator is good; read the returned disagreements with
`show run.sqlite --id 1.0` and check them against independently established
reference judgments. No network is needed.

## Request representation

A transducer emits an ordinary record with type, key, operation and exactly
one argument form:

```json
{"type":"Evidence","key":"Evidence:case-a","operation":"traces.get","arguments":{"trace_id":"TRACE_ID"}}
```

Choose a declared result route for Evidence. Prefer the `arguments` record:
values computed from state or results (e.g. `MGet` of a returned job `id`)
compose without escaping. Use `arguments_json`, a JSON object encoded as text,
only when an argument needs a fractional number, which Gamelan values cannot
represent; never assemble it from untrusted strings with `StrCat`. Use native CAT Cafe describe
to establish the argument contract. The runtime resolves the selected skill
directory explicitly; a program cannot choose a script path, HTTP origin,
credentials, workspace or project.

```sh
uv run --script "$skill_dir/scripts/gamelan_cli.py" cat-cafe run.sqlite \
  --revision 1 --id 1.0 --cat-cafe-dir "$cat_cafe_dir"
```

Remote operations require the explicitly selected CAT Cafe environment.
Local calibration and fingerprint operations do not. The native client is
bound and the operation planned before claim. A rejected plan (invalid
arguments, missing backfill bounds, duplicate calibration cases) or grant
leaves the obligation ready; nothing is sent or claimed. A rejection of the
request itself (invalid arguments, unknown operation, a local operation that
names a remote scope) recurs on every attempt and says so: close it with
`decline`, which the program receives as outcome `declined`. For paid,
persistent, or ongoing effects, add `--authorization approved.json`, where the
trusted caller independently establishes the actual grant for this run (the
view's `run`) and occurrence and supplies this shape:

```json
{"run":"RUN_ID","occurrence":"1.0","operation":"jobs.submit","scope":{"origin":"https://AUTHORIZED_ORIGIN","workspace":"WORKSPACE","project":"PROJECT"},"arguments":{"body":{"trace_id":"TRACE_ID","evaluator_template_id":"TEMPLATE_ID"}}}
```

The file is a caller assertion of authority, not an authentication mechanism.
The bridge checks exact run, occurrence, operation, scope and effective
arguments, the last in CAT Cafe's native callback. Within one non-rolled-back journal lineage, an occurrence can be claimed
once; a restored or copied pre-claim journal cannot establish external
single-use authorization. Reconcile external state before restoring execution. The claim binding
journals effect class, origin/workspace/project and the grant's digest
(`authorization`, null for read/local), never the bearer credential. For
rules.backfill the authorized body includes dry_run:false, as required by the
native normalization. Do not manufacture grants from program output. No
implicit approval, automatic resubmission or credential persistence. Restrict
the local run and authorization file to trusted callers.

## Observations and continuations

A zero exit status from Gamelan establishes that its journal transition was
committed, not that CAT Cafe measured a property successfully. Inspect the
recorded status and completion predicate. The CLI does not emit a new effect
on replay or inspection.

A successful native invocation can report ok, partial, pending,
unverified_measurement, inconclusive, measurement_failed, measurement_mismatch,
failed or rejected.
These are terminal **observations of this invocation**, not evidence that the
underlying job or investigation succeeded. The kernel receives the declared
result event with outcome "observed" and a result object containing status,
envelope_json, data_projected, and, when representable, data. String data.id
and data.next_cursor are also exposed at the result top level. If any part of
data cannot fit the VM's integer-only JSON domain, data_projected is false:
the entire serialized envelope remains available. Do not substitute a
rounded score, empty object or fabricated judgment.

CAT Cafe supplies an operation-specific measurement_projection for
completed evaluator responses (jobs and unsaved evaluator tests). It has a
source (capture or normalized), metrics keyed by metric name, issues, and
available job/trace/template/revision identities. A numeric metric is a
record with status "numeric", score_type, and value {"kind":"decimal",
"text":"0.850"}; integral scores use exactly the same form ("1"). The
projection preserves JSON numeric kind, so string or Boolean scores are
invalid, not numbers. Missing, invalid and categorical metrics do not carry
a numeric value. Duplicate metric names are invalid. Numeric validity is
only a representational check, not adjudication of the property measured.
For compare.paired, use the numeric value's text only after establishing
measurement identity and coverage. A normalized source cannot claim the
original response's decimal lexemes.

Generic data that the VM cannot hold (any fraction, such as a span's
temperature attribute in a trace tree) is also delivered as `data_exact`,
so one fractional field does not hide the structure: `value` is the data with
each such number replaced by null, and `numbers` lists each one's `path`
(keys and indices) and exact `text`. Strings stay strings and original nulls
are not listed, so no type is erased: a null is a number exactly when its
path is listed. `source` is `capture` (the server's own digits, from a
verified complete capture) or `envelope`.

Capture integrity (base64, length, digest, completeness metadata and
agreement with normalized data when supplied) is checked before admitting a
positive observation. A mismatch retains the envelope but withholds data
and typed measurements; reads fail and effects remain unknown. A
measurement projection is admitted only when every value it supplies is
witnessed by the evidence it names (the verified capture, or the data for a
normalized source): its identifiers, and for each numeric or categorical
metric a single row with that metric name, the same score type, and the same
JSON number text (within the bounded decimal grammar, 0 or 1 for binary) or
label. CAT Cafe still decides which rows are invalid or missing, so a
projection can withhold a value but never supply one the evidence lacks. A
projection that is not admitted is recorded as `projection_rejected` with the
reason, never silently dropped. Manual observations remain caller-attested
rather than authenticated.

The program receives that full result. The view shows a summary instead:
status, data_projected, capture_verified (when present), measurement_projection
source/digest or projection_rejected, data_exact source and count, id, next_cursor, `envelope` (sha256 and bytes of
envelope_json), `data_sha256`, error and capture metadata (bytes, sha256,
complete, http_status). Use `show --id OCCURRENCE` for the full result,
with `--out` for confidential or large evidence.

Branch on the native status and coverage. For a pending job, emit a subsequent
jobs.get request using the recorded job ID when polling is authorized and
appropriate. Do not treat submission as completion. For partial pages retain
the cursor, coverage and prior data. For a measurement, independently establish
what its scores mean. For a fixed evaluator revision, pass the optional
expected_revision_id argument to jobs.submit/jobs.get; a measurement_mismatch
observation is not success and may describe an already-created job. This
checks the returned revision, not an atomic server-side selection. The script does not poll autonomously.

Only a paid, persistent or ongoing operation can yield effect_unknown: a
transport failure or an uninterpretable or inadmissible response after
dispatch. Established pre-send failure is a terminal rejected observation.
A remote non-2xx status by itself does not establish non-execution or rollback,
so effectful HTTP failures retain effect_unknown. Malformed credentials and
header values are rejected while planning, before the claim. A received response is retained in the envelope's data
even when its status cannot be interpreted, so a returned job `id` remains
available for reconciliation. A read or local failure is a terminal `failed`
observation. effect_unknown leaves the occurrence claimed and retains the
envelope in its observations. The command never reissues claimed work.
Reconcile against CAT Cafe's durable records before any authorized new
attempt. If reconciliation cannot establish what happened, `abandon` the
occurrence with the reason and evidence reference; the program receives
outcome `unresolved`, never a fabricated observation.

If recording an actual response fails, the script returns
observation_not_committed with the exact observation operation. Save it
privately and apply it with the latest revision after reconciling; never
repeat the external operation to obtain another response. Once admitted, the receipt is durable before the program reacts. A rejected
candidate leaves the last admissible state intact and faults the run. If the
command returns observation_retained or inspect shows observation_pending,
resume with assimilate; do not reissue the effect. A crash before receipt
admission can still leave an ambiguous claim (see [model](model.md)).

For simulation or a separately established observation, use the ordinary
apply protocol with these operations (local example):

```json
{"op":"claim","id":"1.0","binding":{"effect":"local","scope":null,"authorization":null}}
```

```json
{"op":"cat-observe","run":null,"id":"1.0","receipt":"simulation-only","envelope_json":"{\"operation\":\"calibrate.binary\",\"status\":\"ok\",\"data\":{\"counts\":{\"false_pass\":0}}}"}
```

In a single-scope run with no explicitly scoped work, the first remote claim
may admit its origin/workspace/project to the run's `cat_scopes`. In a
multi-scope construction, explicitly admit the intended default before remote
dispatch; an explicitly scoped request or a mixed outstanding batch cannot
choose the first scope by scheduling order. A remote claim in an unadmitted
scope is rejected.
A request without a `scope` record targets the run's first admitted scope,
whatever the environment says, so admitting another scope never strands work
emitted earlier. A request for another admitted scope includes its `scope`
record (origin, workspace, project); permission to use a scope never chooses
the target by itself. The configured client must match the target. To work in
another project deliberately, admit its scope first (revision-checked like a
claim):

```json
{"op":"admit-scope","scope":{"origin":"https://AUTHORIZED_ORIGIN","workspace":"WORKSPACE","project":"OTHER_PROJECT"}}
```

A remote result includes the original `scope` record even if the response
data cannot be projected. Propagate that scope together with a returned job
ID or cursor into subsequent requests. A program may choose an admitted
scope explicitly; this does not grant arbitrary network access. Local
operations must not name a remote scope. A remote claim binds the
effect class and, for an effect, the digest of the grant that authorized it. A remote observation
must carry the matching workspace/project in its envelope. Reconciliation
may use a later read operation as evidence, but must submit an observation
about the original operation, with its disposition and provenance explicitly
established; do not relabel a later measurement as an original response.
Generic resolve cannot resolve a CAT Cafe claim. Receipts are caller-attested
evidence; the script does not authenticate server responses supplied manually.

Native HTTP envelopes carry the bounded exact response capture (including
uninterpretable or malformed JSON); the projected data is not necessarily
numerically exact. A failed or mismatched poll is not a measurement of the
requested job. The operation response and its capture remain part of the
receipt; avoid storing confidential evidence outside the approved run.

For paired empirical comparisons use CAT Cafe's native local `compare.paired` operation with explicitly identified paired cases and measurement semantics. It computes exact deltas only for comparable observed pairs and reports missingness; it does not establish empirical adequacy or authorize a subsequent effect.
