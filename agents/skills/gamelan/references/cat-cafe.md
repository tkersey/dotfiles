# Native CAT Cafe composition

CAT Cafe is an empirical investigation source, not an agent launcher. Gamelan
owns the coordination, durable claims, correlation, replay and completion
predicate. CAT Cafe owns scope binding, operation discovery, argument validation,
HTTP, measurement interpretation, and calibration. Do not invoke its higher-order
Gamelan composition guidance from inside a Gamelan operation.

The sibling skill exposes `scripts/cat_cafe.py` with `describe(operation)`,
`Client.from_env()`, and `execute(operation, arguments, client, authorize)`,
which is `plan` (local validation, including target/body encoding and request byte budget),
`authorized` (returning an immutable admitted snapshot) and `send` (I/O).
Gamelan plans and authorizes before claiming, then sends that admitted
snapshot. Host, transport and remaining request-construction failures are
still possible after claim. It keeps only each operation's effect class (a test keeps it equal to CAT
Cafe's catalog), not the operation catalog, and issues no HTTP requests.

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

Remote operations require the explicitly selected CAT Cafe environment: an
authorized server, or a local one started by the cat-cafe skill's
`scripts/server.py` (its `env` command prints the bindings; a fresh server's
scope is the `default` workspace and project on 127.0.0.1).
Local calibration and fingerprint operations do not. The native client is
bound and the operation planned before claim. Preparation binds the client,
request arguments, claim, acquisition callable and observation interpreter.
An unbound request can be retried under a different authorized scope when the
selected backend or project-specific byte budget prevents planning. A rejected plan (invalid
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
journals effect class, scope (including managed store_id when present), interpreter identity and the grant's digest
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
These are terminal **observations of this invocation**, not proof that the
underlying investigation succeeded. The result contains status, scope and the
retained envelope_json. String data.id, data.next_cursor and revision_id from
an admissible response are also exposed directly. An attested failure or failed
measurement can provide a textual error. Positive observations discard stale error
text. A partial trace search, rule preview or backfill can include
`coverage_limitation` explaining the population restriction the backend could
not establish. The returned rows, cursor and native coverage flags remain in
the response.

Every admitted data value uses one structural representation, data_exact:
value contains the VM-representable tree; numbers maps each unrepresentable
number's path (keys/indices) to its original literal text; source is capture
or envelope. When every number fits the VM’s signed 64-bit integer domain, numbers is
empty and data_projected is true. Fractions and out-of-range integers appear
as null in the tree, with their exact digits recorded at the matching path.
Original nulls and strings have no such entry. There is no duplicate result.data
view; use result.data_exact.value. Preserve the side table when claiming full
fidelity. For a supported bare collection, the canonical value is a list;
collection_encoding (array or null) distinguishes the source representation.
A nil slice denotes an empty list only when the operation catalog permits it.
Wrapped collections retain their object structure. Capture bytes remain
authoritative for all original lexemes and representation distinctions.
Every JSON document Gamelan admits (programs, operations, receipts, envelopes,
captures, request arguments, authorization files) must be UTF-8 Unicode text (no
lone surrogates), nested at most 128 levels (an effect authorization envelope
permits one outer wrapper level so an admitted 128-level `arguments` value
remains authorizable) and carry integer literals of at most
640 digits. The rule is checked
without recursion and independently of Python's int_max_str_digits setting, so
admission and replay agree on every interpreter, setting and stack depth. A
native capture outside it becomes a failed observation (effect_unknown for an
effect) with the capture retained for inspection.

CAT Cafe defines the versioned cat-cafe.observation/v22 interpretation. For
every observation it checks that a status CAT Cafe derives from a response
(ok or partial coverage, pending job progress, measurement_failed,
unverified_measurement, inconclusive) is the status that response
establishes; a claimed status without supporting data, such as `ok` for a page
with `has_more`, or `pending` for a failed job, fails (reads) or stays
unknown (effects) with the reason in `error`. For
completed evaluator responses it also derives the measurement, including available job/trace/template/revision
identities and all distinct metric identities with coverage and issues.
Numeric, categorical, missing, invalid and explicitly withheld are distinct
variants. Numeric values contain kind:decimal and the exact number text;
a string or Boolean score is not a number. A categorical record has no numeric
value. Capture sources bind a verified capture digest; normalized sources
cannot claim original digits. Measurement validity is representational, not
adjudication of property adequacy.

An optional measurement_projection in an envelope is a proposed assertion,
not executable truth. CAT Cafe derives the canonical interpretation from
eligible operation, status and response evidence, then checks the whole
proposed object, including classifications, identifiers, coverage and fields.
Omitting a proposal allows canonical derivation. Selective withholding requires
a separate measurement_withhold object mapping observed metric names to
nonblank reasons, and produces explicit withheld records with original
disposition, identity and counts. It cannot fabricate missingness or suppress
coverage. A rejected proposal is recorded as projection_rejected.

Attributable receipts are committed before interpretation. The semantic journal
retains the canonical decision, its contract, and digests of the envelope and
the evaluated request arguments. Replay checks both digests without loading CAT Cafe. The interpreter is the
CAT Cafe that executed the call, the directory named by `--cat-cafe-dir`
(apply, assimilate, simulate, verify), or otherwise the cat-cafe skill
installed beside Gamelan. If it is unavailable or its contract differs, the
receipt remains pending; assimilate with a matching CAT Cafe rather than
repeat the effect.
Manual envelopes remain caller-attested; this is consistency, not authenticity.

Capture integrity (base64, length, digest, completeness and normalized-data
correspondence) is checked before admitting positive data. A mismatch preserves
the original receipt but reads fail and effects remain unknown. The native
HTTP decoder still bounds ordinary data to finite binary64 values for
fractional numbers. A valid JSON number outside that decoding contract can
be retained as raw bytes with a failed/unknown disposition; no exact projection
or measurement success is claimed for it.

The view summarizes the envelope, interpretation and data_exact digests,
number count, status, identifiers, capture metadata and projection disposition.
Use show --id OCCURRENCE for the semantic record, show --receipt ID for the
raw evidence, and --out for private materialization.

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
observation. Admission enforces this partition for every envelope, dispatched
or manual, and for the status any interpreter records for an acquired
response: effect_unknown and rejected only for an effectful binding, failed
never for one, and never rejected once the request was sent. A violating
envelope is refused; a violating interpreted status is recorded as a failed
observation. A claim's effect class is the operation's (CAT Cafe's catalog
under this observation contract), never the caller's choice. effect_unknown leaves the occurrence claimed and retains the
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

### Realization identity and recovery

Native dispatch uses CAT Cafe's acquire ability. The retained envelope may have status acquired and contain only the bounded raw capture, not decoded data or a positive domain disposition. The bound observation/v22 interpreter derives the actual status from that evidence after custody. It checks capture success/completeness, trace/node/job identity where applicable and response shape; generic ok is not proof of exhaustive coverage. The semantic journal stores the interpretation decision, not a duplicate captured response. Historical replay uses that decision and the retained bytes without loading CAT Cafe. The observation contract version decides which implementation may interpret a receipt; the native claim's interpreter source digest and the interpreting implementation's digest are recorded as provenance, not compared as a gate. A managed source's scope includes store_id. Use the full scope from the returned result or server manager for follow-up work and grants. The client checks its managed storage/process witness at construction and again under a shared realization lease before sending. The lease covers the HTTP acquisition, not subsequent interpretation or replay. Other requests can hold shared leases concurrently; cooperating lifecycle mutations require exclusive access, and once a mutation holds the gate later requests cannot replenish the leases it is draining. Admission is bounded separately from HTTP acquisition and shutdown. A failed pre-send identity check establishes non-execution. A launch also holds all four endpoint reservations within the common local state root and network domain; managed source checks require those reservations. This is a cooperative local guarantee, not server authentication, rollback protection, or protection from noncooperating endpoint replacement. Foreign or unavailable process-domain observations fail closed.

A lost lifecycle record does not release a managed launch's endpoint reservations. Use CAT Cafe status/reservations to identify an exact retirement target and establish termination externally where necessary. Reconcile only that record or orphan reservation with a reason; the manager preserves the attestation before release and never signals from reconciliation. Unrecorded is not evidence of termination.
